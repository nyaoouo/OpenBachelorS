import logging
from time import time

from ..const.filepath import ITEM_TABLE, RETRO_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..quest.drop_refresh import drop_refresh_status
from ..quest.drops import expected_battle_drops, load_stage_drop_multiplier
from ..quest.stage import get_opening_stage
from ..retro.unlock import MAINLINE_RETRO_TYPE, _retro_zone_stages
from ..side_story.events import is_side_story_stage, side_story_stage_is_open


MATRIX_TIMES = 100000
PERMANENT_STAGE_TYPES = {"MAIN", "SUB", "DAILY"}
MATRIX_ITEM_TYPES = {"MATERIAL", "CARD_EXP"}
RETRO_SUFFIX = "_perm"
CPP_FIXED_STAGE_IDS = (
    "wk_melee_1", "wk_melee_2", "wk_melee_3", "wk_melee_4", "wk_melee_5", "wk_melee_6", "wk_toxic_5",
)
logger = logging.getLogger(__name__)


def _event_is_open(stage_id, config, windows, now):
    if is_side_story_stage(stage_id):
        return side_story_stage_is_open(config, now)
    if stage_id not in windows:
        return False
    window = windows[stage_id]
    start, end = window["startTs"], window["endTs"]
    return (start < 0 or start <= now) and (end < 0 or now <= end)


def _candidate_stages(now):
    stage_table = const_json_loader[STAGE_TABLE]
    windows = stage_table["stageValidInfo"]
    candidates = {}
    open_events = set()
    for stage_id, config in stage_table["stages"]:
        stage_type = config["stageType"]
        if stage_type in PERMANENT_STAGE_TYPES:
            candidates[stage_id] = config
        elif stage_type == "ACTIVITY" and _event_is_open(stage_id, config, windows, now):
            candidates[stage_id] = config
            open_events.add(stage_id)

    retro = const_json_loader[RETRO_TABLE]
    acts = retro["retroActList"]
    zones = {
        zone_id for zone_id, retro_id in retro["zoneToRetro"]
        if acts[retro_id]["startTime"] <= now and acts[retro_id]["customActType"] != MAINLINE_RETRO_TYPE
    }
    for stage_id, config in _retro_zone_stages(zones).items():
        if stage_id not in open_events:
            candidates[stage_id + RETRO_SUFFIX] = config
    return candidates


def _evaluated_stage_set(now):
    """(matrix id, config, valuable expectation, error) per stage; a stage whose expectation raises is kept."""
    items = const_json_loader[ITEM_TABLE]["items"]
    evaluated = []
    for matrix_id, config in sorted(_candidate_stages(now).items()):
        if config["apCost"] <= 0:
            continue
        try:
            expected = expected_battle_drops(config)
        except Exception as error:
            evaluated.append((matrix_id, config, None, error))
            continue
        valuable = {
            item_id: count for item_id, count in expected.items()
            if count > 0 and item_id in items and items[item_id]["itemType"] in MATRIX_ITEM_TYPES
        }
        if valuable:
            evaluated.append((matrix_id, config, valuable, None))
    return evaluated


def cpp_stage_set(now):
    return [(matrix_id, config) for matrix_id, config, _, _ in _evaluated_stage_set(now)]


def build_effective_matrix(now=None):
    now = int(faketime()) if now is None else now
    rows = []
    skipped = []
    for matrix_id, _, valuable, error in _evaluated_stage_set(now):
        if error is not None:
            logger.error("Drop expectation failed for stage %s", matrix_id, exc_info=error)
            skipped.append({"stageId": matrix_id, "error": f"{type(error).__name__}: {error}"})
            continue
        for item_id in sorted(valuable):
            rows.append({
                "stageId": matrix_id,
                "itemId": item_id,
                "times": MATRIX_TIMES,
                "quantity": float(valuable[item_id] * MATRIX_TIMES),
                "stdDev": 0,
                "start": 0,
                "end": None,
            })
    return {
        "matrix": rows,
        "multiplier": float(load_stage_drop_multiplier()),
        "obs": {
            "generatedAt": int(time() * 1000),
            "faketime": now,
            "stages": len({row["stageId"] for row in rows}),
            "skipped": skipped,
            "calibration": drop_refresh_status(),
        },
    }


def cpp_stage_universe(now):
    stages = const_json_loader[STAGE_TABLE]["stages"]
    fixed = {stage_id for stage_id in CPP_FIXED_STAGE_IDS if stage_id in stages}
    return sorted({matrix_id for matrix_id, _ in cpp_stage_set(now)} | fixed)


def split_stage_ids(player_data, now=None):
    now = int(faketime()) if now is None else now
    playable, unplayable = [], []
    for matrix_id in cpp_stage_universe(now):
        admitted = get_opening_stage(player_data, matrix_id.removesuffix(RETRO_SUFFIX), now) is not None
        (playable if admitted else unplayable).append(matrix_id)
    return playable, unplayable


def playable_stage_ids(player_data, now=None):
    return split_stage_ids(player_data, now)[0]
