from datetime import datetime, timedelta, timezone

from ..const.filepath import CLIMB_TOWER_TABLE, VERSION_JSON
from ..modes.season_choice import season_choice, season_chosen_at
from ..util.const_json_loader import ConstJson, const_json_loader
from ..util.faketime import faketime
from .game import TOWER_SEASON_DISPATCH, opening_tower_run, refresh_opening_tower_period
from .missions import tower_mission_target
from ..util.schedule_inertia import EveryMonths, anchor, occurrence_id, repeat
from ..resource.stock_base import log_off, log_unsupported


TOWER_LAYER_REWARDS = "opening_tower_layer_rewards"
TOWER_SEASON_MISSIONS = "opening_tower_season_missions"
# The choice of the admin page this account plays: {"season": id or None, "chosenAt": time}.
TOWER_CHOICE = "opening_tower_choice"


def _inertia_season(table, seasons, timestamp, after):
    rotation = []
    for season_id, season in seasons:
        if season_id not in table["missionGroup"]:
            log_unsupported("inertia-sss", f"保全派驻赛季 {season_id} 缺少任务组，不参与续期。")
        elif any(tower_id not in table["towers"] for _, tower_id in season["towers"]):
            log_unsupported("inertia-sss", f"保全派驻赛季 {season_id} 含未知的塔，不参与续期。")
        else:
            rotation.append(season)
    rotation.sort(key=lambda season: (season["startTs"], season["id"]))
    if len(rotation) < 2:
        log_unsupported("inertia-sss", "可用的保全派驻赛季少于两个，到期后无法续期。")
        return None

    china_time = timezone(timedelta(hours=8))
    starts = [datetime.fromtimestamp(season["startTs"], china_time) for season in rotation[-2:]]
    months = [start.year * 12 + start.month for start in starts]
    cadence = months[1] - months[0]
    if cadence <= 0:
        log_unsupported("inertia-sss", "保全派驻赛季推不出月份周期，到期后无法续期。")
        return None

    last = rotation[-1]
    occurrence = repeat([(last["startTs"], last["endTs"])], EveryMonths(cadence), timestamp, after=after)
    if occurrence is None:
        return None
    season = rotation[(occurrence.cycle - 1) % len(rotation)].copy()
    season.update(
        startTs=occurrence.start, endTs=occurrence.end,
        dispatchId=occurrence_id(season["id"], occurrence),
        replicatedTowers=season["towers"].copy(),
    )
    return ConstJson(season)


def _season_gap(table, season_id, season, timestamp):
    """Why a season cannot be chosen, or None."""
    if season["startTs"] > timestamp:
        return "尚未开放。"
    if season_id not in table["missionGroup"]:
        return "数据表缺少本期任务组。"
    if any(tower_id not in table["towers"] for _, tower_id in season["towers"]):
        return "数据表缺少本期地点。"
    return None


def season_choices() -> list[dict]:
    """Every season of the table for the admin page, newest first."""
    table = const_json_loader[CLIMB_TOWER_TABLE]
    timestamp = int(faketime())
    choices = []
    for season_id, season in sorted(table["seasonInfos"], key=lambda row: row[1]["startTs"], reverse=True):
        reason = _season_gap(table, season_id, season, timestamp)
        choices.append({
            "id": season_id, "name": f"第 {season['seasonNum']} 期 {season['name']}",
            "available": reason is None, "reason": reason,
        })
    return choices


def _chosen_season(table, season_id, chosen_at, timestamp):
    seasons = table["seasonInfos"]
    reason = "数据表没有这个赛季。"
    if season_id in seasons:
        reason = _season_gap(table, season_id, seasons[season_id], timestamp)
    if reason is not None:
        log_off(f"tower-season:{season_id}", f"{reason}改为跟随官方赛季。")
        return None
    current = _official_season(table, timestamp)
    # Each new choice and each official window after it is a dispatch of its own.
    start = max(current["startTs"], chosen_at)
    season = seasons[season_id].copy()
    season.update(
        startTs=start, endTs=current["endTs"], dispatchId=f"{season_id}@{start}",
        replicatedTowers=season["towers"].copy(),
    )
    return ConstJson(season)


def adopt_tower_choice(player_data, timestamp):
    """At login: play the season chosen in the admin page, but finish a run under way in its own season first."""
    if not player_data.is_opening or player_data["tower"]["current"]["status"]["state"] != "NONE":
        return
    choice = {"season": season_choice("tower"), "chosenAt": season_chosen_at("tower")}
    extra = player_data.extra_save.save_obj
    if extra.get(TOWER_CHOICE, {"season": None, "chosenAt": 0}) == choice:
        return
    extra[TOWER_CHOICE] = choice
    if player_data["tower"]["outer"]["hasTowerPass"]:
        refresh_opening_tower_season(player_data, timestamp)


def opening_tower_season(player_data, timestamp):
    """The season the account plays."""
    table = const_json_loader[CLIMB_TOWER_TABLE]
    choice = player_data.extra_save.save_obj.get(TOWER_CHOICE)
    if choice and choice["season"] is not None:
        season = _chosen_season(table, choice["season"], choice["chosenAt"], timestamp)
        if season is not None:
            return season

    seasons = table["seasonInfos"]
    configured = const_json_loader[VERSION_JSON]["tower_season"]
    if configured in seasons:
        season = seasons[configured].copy()
        return ConstJson({**season, "dispatchId": season["id"]})
    return _official_season(table, timestamp)


def _official_season(table, timestamp):
    seasons = table["seasonInfos"]
    for _, season in seasons:
        if season["startTs"] <= timestamp <= season["endTs"]:
            return ConstJson({**season.copy(), "dispatchId": season["id"]})

    after = anchor((season["startTs"], season["endTs"]) for _, season in seasons)
    if after is None or timestamp > after:
        season = _inertia_season(table, seasons, timestamp, after)
        if season is not None:
            return season

    season = max((season for _, season in seasons), key=lambda season: season["startTs"])
    return ConstJson({**season.copy(), "dispatchId": season["id"]})


def opening_tower_layer_ledger(player_data, table):
    extra = player_data.extra_save.save_obj
    if TOWER_LAYER_REWARDS in extra:
        return extra[TOWER_LAYER_REWARDS]

    tower = player_data["tower"]
    prior_id = tower["season"]["id"]
    prior_dispatch = extra.get(TOWER_SEASON_DISPATCH, prior_id)
    seasons = table["seasonInfos"]
    prior_maps = seasons[prior_id]["towers"].copy() if prior_id in seasons else []
    ledger = {"dispatches": {}, "unassignedClaims": {}}
    for tower_id, record in tower["outer"]["towers"]:
        claimed = record["reward"].copy()
        if not claimed:
            continue
        if tower_id in prior_maps:
            ledger["dispatches"].setdefault(prior_dispatch, {})[tower_id] = {"claimed": claimed}
        else:
            ledger["unassignedClaims"][tower_id] = claimed
    extra[TOWER_LAYER_REWARDS] = ledger
    return ledger


def record_opening_tower_layers(player_data, table, dispatch_id, tower_id, cleared):
    ledger = opening_tower_layer_ledger(player_data, table)
    record = ledger["dispatches"].setdefault(dispatch_id, {}).setdefault(tower_id, {})
    if cleared > record.get("cleared", 0):
        record["cleared"] = cleared


def restore_opening_tower_layer_rewards(player_data, ledger, info):
    records = player_data["tower"]["outer"]["towers"]
    dispatches = ledger["dispatches"]
    dispatch_id = info["dispatchId"]
    for _, tower_id in info["towers"]:
        if dispatch_id == info["id"] and tower_id in ledger["unassignedClaims"]:
            record = dispatches.setdefault(dispatch_id, {}).setdefault(tower_id, {})
            record["claimed"] = ledger["unassignedClaims"].pop(tower_id)
        if tower_id in records:
            claimed = dispatches.get(dispatch_id, {}).get(tower_id, {}).get("claimed", [])
            if records[tower_id]["reward"].copy() != claimed:
                records[tower_id]["reward"] = claimed


def _swap_dispatch_missions(table, extra, missions, previous_dispatch, dispatch_id):
    groups, data = table["missionGroup"], table["missionData"]
    base = previous_dispatch.partition("@")[0]
    own = {mission_id for _, mission_id in groups[base]["missionIds"]} if base in groups else set()
    for mission_id, state in missions.copy().items():
        if not state["value"] and not state["hasRecv"]:
            continue
        owner = previous_dispatch
        if mission_id not in own and mission_id in data:
            # 8dc3035 kept every visited season's entries in one dict.
            owner = data[mission_id]["missionGroup"]
        extra.setdefault(TOWER_SEASON_MISSIONS, {}).setdefault(owner, {})[mission_id] = state
    for mission_id in missions.copy():
        del missions[mission_id]
    for mission_id, state in extra.get(TOWER_SEASON_MISSIONS, {}).pop(dispatch_id, {}).items():
        missions[mission_id] = state


def _archive_unassigned_god_card_passes(table, ledger, passes, season_id):
    from .records import opening_tower_god_card_available

    seasons = table["seasonInfos"]
    if season_id not in seasons:
        return
    active_towers = set(seasons[season_id]["towers"].copy())
    other_towers = {tower_id for _, season in seasons for _, tower_id in season["towers"]} - active_towers
    # Legacy clears lack a dispatch ID. Archive combinations ruled out by the saved season.
    for card_id, towers in passes.copy().items():
        unavailable = other_towers
        if card_id in table["mainCards"]:
            unavailable = other_towers | {
                tower_id for tower_id in towers
                if tower_id in active_towers and tower_id in table["towers"]
                and not opening_tower_god_card_available(table, tower_id, season_id, card_id)
            }
        unassigned = [tower_id for tower_id in towers if tower_id in unavailable]
        if not unassigned:
            continue
        ledger.setdefault("unassignedGodCardPasses", {})[card_id] = unassigned
        retained = [tower_id for tower_id in towers if tower_id not in unavailable]
        if retained:
            passes[card_id] = retained
        else:
            del passes[card_id]


def _refresh_dispatch_god_card_passes(table, ledger, season, previous_dispatch, dispatch_id):
    passes = season["passWithGodCard"]
    if "godCardPasses" not in ledger:
        if not passes:
            return
        _archive_unassigned_god_card_passes(table, ledger, passes, season["id"])
        ledger["godCardPasses"] = {}
    if previous_dispatch == dispatch_id:
        return

    history = ledger["godCardPasses"]
    previous = passes.copy()
    if previous:
        history[previous_dispatch] = previous
    active = history.pop(dispatch_id, {})
    # OverlayJson merges dictionary assignments, so old keys need explicit deletion.
    for card_id in previous:
        if card_id not in active:
            del passes[card_id]
    for card_id, towers in active.items():
        passes[card_id] = towers


def refresh_opening_tower_season(player_data, timestamp):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    info = opening_tower_season(player_data, timestamp)
    ledger = opening_tower_layer_ledger(player_data, table)
    season = player_data["tower"]["season"]
    extra = player_data.extra_save.save_obj
    previous_dispatch = extra.get(TOWER_SEASON_DISPATCH, season["id"])
    if player_data["tower"]["current"]["status"]["state"] != "NONE":
        opening_tower_run(player_data, info)
    _refresh_dispatch_god_card_passes(table, ledger, season, previous_dispatch, info["dispatchId"])
    if season["id"] != info["id"]:
        season["id"] = info["id"]
    if season["finishTs"] != info["endTs"]:
        season["finishTs"] = info["endTs"]

    missions = season["missions"]
    active_ids = table["missionGroup"][info["id"]]["missionIds"].copy()
    if previous_dispatch != info["dispatchId"] or any(
        mid not in active_ids and mid in table["missionData"] for mid, _ in missions
    ):
        _swap_dispatch_missions(table, extra, missions, previous_dispatch, info["dispatchId"])
    for mission_id in active_ids:
        if mission_id not in missions:
            missions[mission_id] = {
                "value": 0,
                "target": tower_mission_target(table["missionData"][mission_id]),
                "hasRecv": False,
            }
    extra[TOWER_SEASON_DISPATCH] = info["dispatchId"]
    restore_opening_tower_layer_rewards(player_data, ledger, info)
    refresh_opening_tower_period(player_data, timestamp)
    if previous_dispatch != info["dispatchId"]:
        from .sweep import refresh_opening_tower_sweep_flags

        refresh_opening_tower_sweep_flags(player_data, timestamp)
    return info
