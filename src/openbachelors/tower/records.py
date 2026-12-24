from ..const.filepath import CLIMB_TOWER_TABLE, MEDAL_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..medals.award import award_opening_medal
from .game import TOWER_RUN, TOWER_SEASON_DISPATCH, opening_tower_run_dispatch
from .seasons import record_opening_tower_layers


TOWER_NO_ASSIST_RECORDS = "opening_tower_no_assist_records"
TOWER_PERFECT_RECORDS = "opening_tower_perfect_records"
TOWER_MEDAL = "PassTower"
MEDAL_TEMPLATES = frozenset({TOWER_MEDAL})


def tower_record(player_data, tower_id):
    records = player_data["tower"]["outer"]["towers"]
    if tower_id not in records:
        records[tower_id] = {
            "best": 0, "reward": [], "unlockHard": False, "hardBest": 0,
        }
    return records[tower_id]


def opening_tower_entry_error(player_data, tower_info, is_hard, towers):
    outer = player_data["tower"]["outer"]
    training = outer["training"]
    if tower_info["towerType"] == "TRAINING":
        if is_hard:
            return "Tower difficulty is locked"
        previous = tower_info["preTowerId"]
        if previous and (previous not in training or not training[previous]):
            return "Previous Tower training is incomplete"
        return None

    records = outer["towers"]
    if not all(
        tower_id in training and training[tower_id]
        for tower_id, row in towers
        if row["towerType"] == "TRAINING"
    ):
        # Existing opening profiles could clear a regular layer before training was enforced.
        has_regular_record = any(
            tower_id in towers and towers[tower_id]["towerType"] == "NORMAL"
            and (row["best"] > 0 or row["hardBest"] > 0)
            for tower_id, row in records
        )
        if not has_regular_record:
            return "Complete Tower training first"

    if is_hard:
        tower_id = tower_info["id"]
        if tower_id not in records or not (
            records[tower_id]["unlockHard"]
            or records[tower_id]["best"] >= len(tower_info["levels"])
        ):
            return "Tower difficulty is locked"
    return None


def opening_tower_god_card_available(table, tower_id, season_id, card_id):
    if card_id not in table["mainCards"] or tower_id not in table["towers"]:
        return False
    if table["towers"][tower_id]["cardId"] == card_id:
        return True
    seasons = table["seasonInfos"]
    return (
        season_id in seasons and card_id in seasons[season_id]["seasonCards"].copy()
    )


def record_opening_tower_card(player_data, card_id, subcard_id=None):
    picked = player_data["tower"]["outer"]["pickedGodCard"]
    cards = picked[card_id].copy() if card_id in picked else []
    if subcard_id and subcard_id not in cards:
        picked[card_id] = cards + [subcard_id]
    elif card_id not in picked:
        picked[card_id] = cards


def opening_tower_cleared_layers(layers, stage_ids):
    if not stage_ids:
        return 0
    cleared = 0
    for layer, expected_id in zip(layers.copy(), stage_ids.copy()):
        if layer["id"] != expected_id or not layer["pass"]:
            break
        cleared += 1
    return cleared


def _refresh_opening_tower_medals(player_data, definitions, timestamp):
    records = player_data["tower"]["outer"]["towers"]
    if not records:
        return
    perfect_times = player_data.extra_save.save_obj.get(TOWER_PERFECT_RECORDS, {})
    for _, medal in const_json_loader[MEDAL_TABLE]["medalList"]:
        if medal["template"] != TOWER_MEDAL:
            continue
        tower_id, perfect, hard = medal["unlockParam"].copy()
        if tower_id not in definitions or tower_id not in records:
            continue
        info = definitions[tower_id]
        if info["towerType"] != "NORMAL":
            continue
        if perfect == "1":
            # A perfect record is a completed run of either supply mode, so it proves no required mode.
            earned_at = perfect_times.get(tower_id) if hard == "0" else None
        else:
            layers = info["hardLevels" if hard == "1" else "levels"]
            best_key = "hardBest" if hard == "1" else "best"
            record = records[tower_id]
            if not layers or best_key not in record or record[best_key] < len(layers):
                continue
            earned_at = timestamp
        if earned_at is not None:
            award_opening_medal(player_data, medal, earned_at)


def refresh_opening_tower_records(player_data):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    timestamp = int(faketime())
    new_record = _record_opening_tower_clear(player_data, table, timestamp)
    _refresh_opening_tower_medals(player_data, table["towers"], timestamp)
    return new_record


def _record_opening_tower_clear(player_data, table, timestamp):
    tower = player_data["tower"]
    current = tower["current"]
    status = current["status"]
    tower_id = status["tower"]
    definitions = table["towers"]
    if status["state"] == "NONE" or tower_id not in definitions:
        return False

    info = definitions[tower_id]
    hard = status["isHard"]
    stage_ids = info["hardLevels" if hard else "levels"]
    cleared = opening_tower_cleared_layers(current["layer"], stage_ids)
    if not cleared:
        return False

    best_key = "hardBest" if hard else "best"
    record = tower_record(player_data, tower_id)
    new_record = cleared > record[best_key]
    if new_record:
        record[best_key] = cleared
    completed = cleared == len(stage_ids)

    if info["towerType"] == "TRAINING":
        training = tower["outer"]["training"]
        already_completed = tower_id in training and bool(training[tower_id])
        if completed and not already_completed:
            training[tower_id] = 1
        return new_record and not already_completed

    if completed and not hard and info["hardLevels"] and not record["unlockHard"]:
        record["unlockHard"] = True

    extra = player_data.extra_save.save_obj
    run = extra.get(TOWER_RUN, {})
    # 〔本地近似〕 "perfect" is read as no lost battle: every layer passed on its first attempt, leaks included.
    if completed and run and all("try" in layer and layer["try"] == 1 for _, layer in current["layer"]):
        extra.setdefault(TOWER_PERFECT_RECORDS, {}).setdefault(tower_id, timestamp)
    season_id = run.get("seasonId")
    if season_id not in table["seasonInfos"] or tower_id not in table["seasonInfos"][season_id]["towers"].copy():
        return new_record

    dispatch_id = opening_tower_run_dispatch(run)
    season = tower["season"]
    active = dispatch_id == extra.get(TOWER_SEASON_DISPATCH, season["id"])
    if active:
        # Restore proven progress even if old profiles lack per-layer payment details.
        record_opening_tower_layers(player_data, table, dispatch_id, tower_id, cleared)
    if run.get("usedAssist") is False:
        seasons = extra.setdefault(TOWER_NO_ASSIST_RECORDS, {})
        history = seasons.setdefault(dispatch_id, {}).setdefault(tower_id, {})
        if cleared > history.get(best_key, 0):
            history[best_key] = cleared

    selected = current["godCard"]
    god_card = selected["id"]
    if not opening_tower_god_card_available(table, tower_id, season_id, god_card):
        return new_record

    subcard = selected["subGodCardId"]
    known_subcards = table["mainCards"][god_card]["subCardIds"].copy()
    if cleared + 1 >= table["detailConst"]["subcardStageSort"] and subcard in known_subcards:
        record_opening_tower_card(player_data, god_card, subcard)
    else:
        record_opening_tower_card(player_data, god_card)

    if completed and active:
        passes = season["passWithGodCard"]
        maps = passes[god_card].copy() if god_card in passes else []
        if tower_id not in maps:
            passes[god_card] = maps + [tower_id]
    return new_record
