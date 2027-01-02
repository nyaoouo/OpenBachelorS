"""The medal templates of 卫戍协议 (auto_chess_perm), read from what the account's games left behind."""
from ..modes.auto_chess_perm import settle
from ..modes.auto_chess_perm.missions import claimed_missions
from ..modes.auto_chess_perm.shops import SPENT
from ..modes.auto_chess_perm.state import (
    SEASON, activity_rewards, bind, current_version, edition_id, rules, saved, season_state, season_table,
)
from ..quest.stage import has_cleared_opening_stage
from ..user.skin_reward import player_owns_skin
from .award import award_opening_medal, has_earned_medal, medal_counter_progress, set_opening_medal_progress
from .base import Counter, group_medals
from .counters import has_write


def _written(pending):
    # A settled game, a purchase and a claimed mission all change the synced season.
    return has_write(pending.get("autochessPerm", {}))


def _counter(template, count, target=-1):
    """A counter of the season its first parameter names; `count` is (player_data, params) -> int and `target` the
    place of the number to reach."""
    def value(data, params):
        if params[0] != (edition_id(data.player_data) or SEASON) or "autochessPerm" not in data.player_data:
            return None
        if current_version() is None:
            return None
        if edition_id(data.player_data) and not _entered(data.player_data):
            return None
        return count(data.player_data, params), int(params[target])

    return Counter(id=template, value=value, written=_written)


def _entered(player_data):
    perm = player_data["autochessPerm"]
    return (
        SEASON in perm["seasons"] and season_state(player_data)["versionId"] == current_version()
        and has_cleared_opening_stage(player_data, rules()["entryStageId"])
    )


def _wins(player_data, params):
    modes = params[2].split(";")
    if edition_id(player_data):
        mapping = rules()["modeMap"]
        modes = [mapping[key] for key in modes if key in mapping]
    return settle.clears(player_data, modes)


def _best_layers(player_data, params):
    """The layers that as many of the named bonds reached as the medal asks for."""
    layers = settle.totals(player_data)["maxLayers"]
    return sorted((layers.get(bond, 0) for bond in params[1].split(",")), reverse=True)[int(params[2]) - 1]


def _badges(player_data, params):
    """Strategies with as many clears as their first badge takes."""
    bands = season_table()["bandDataListDict"]
    return sum(
        row["passCnt"] >= bands[band_id]["victorCount"]
        for band_id, row in season_state(player_data)["band"] if band_id in bands
    )


def _edition_progress(player_data, rule, timestamp):
    template, params = rule["template"], rule["unlockParam"].copy()
    if template == "MissionCompleteSome":
        return claimed_missions(player_data), int(params[1])
    if template == "GotItemBeforeTime":
        # Ownership while the edition is open replaces the original acquisition deadline.
        return int(player_owns_skin(player_data, params[1])), int(params[0])
    return medal_counter_progress(player_data, template, params, None, timestamp)


def judge_edition_medals(player_data, timestamp):
    """Judge only the active account's edition, including the plating after its base medal."""
    if not edition_id(player_data) or "autochessPerm" not in player_data:
        return
    bind(player_data)
    track = activity_rewards()
    if not track or not _entered(player_data):
        return
    ids = track["ungroupedMedalIds"]
    definitions = {row["medalId"]: row for _, row in track["medalList"]}
    for rule in group_medals({"medalId": ids}, definitions):
        medal_id = rule["medalId"]
        if has_earned_medal(player_data["medal"]["medals"], medal_id):
            continue
        progress = _edition_progress(player_data, rule, timestamp)
        if progress is None:
            continue
        if progress[0] >= progress[1]:
            award_opening_medal(player_data, rule, timestamp, allow_outside_window=True)
        else:
            set_opening_medal_progress(player_data, medal_id, *progress)


ENTRIES = (
    _counter("ActivityCoinCost", lambda player_data, params: saved(player_data).get(SPENT, 0)),
    _counter("ActivityAutoChessPassGame", _wins, target=1),
    _counter("ActivityAutoChessCharChessUpgrade", lambda player_data, params: settle.totals(player_data)["merges"]),
    _counter(
        "ActivityAutoChessPassWithBandAccumulative",
        lambda player_data, params: sum(row["passCnt"] > 0 for _, row in season_state(player_data)["band"]),
    ),
    _counter("AutoChessMissionsSome", lambda player_data, params: claimed_missions(player_data)),
    _counter("AutoChessBondAtLeastLayer", _best_layers),
    _counter(
        "ActivityAutoChessPassWithBondAccumulative",
        lambda player_data, params: len(settle.totals(player_data)["wonBonds"]),
    ),
    _counter("ActivityAutoChessBandBadgeCount", _badges),
)
