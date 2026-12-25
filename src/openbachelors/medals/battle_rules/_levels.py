from ...const.filepath import RETRO_TABLE, STAGE_TABLE
from ...util.const_json_loader import const_json_loader
from ...retro.unlock import opened_retro_level_id
from ._log import warn_once


# Per rule kind, what was checked against level data; sources in data/provenance/.
EVIDENCE = "data/medal_battle_evidence.json"


def attempt_level_id(attempt):
    """The level of the attempt's battle: an opened retro saved it, an event plays its stage's own."""
    if "openedRetro" in attempt:
        return opened_retro_level_id(attempt)
    return const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]["levelId"]


def level_unchanged(medal_id, stage_id, level_id):
    """Whether the stage still uses the level its rule was checked against."""
    stages = const_json_loader[RETRO_TABLE]["stageList"]
    if stage_id not in stages:
        stages = const_json_loader[STAGE_TABLE]["stages"]
    current = stages[stage_id]["levelId"]
    if current != level_id:
        warn_once(f"Rule {medal_id}: stage {stage_id} now uses level {current}, not {level_id}, so it never awards")
    return current == level_id
