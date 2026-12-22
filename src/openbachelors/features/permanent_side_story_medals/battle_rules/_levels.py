from ....const.filepath import RETRO_TABLE
from ....util.const_json_loader import const_json_loader
from ._log import warn_once


def level_unchanged(medal_id, stage_id, level_id):
    """Whether the stage still uses the level its rule was checked against."""
    current = const_json_loader[RETRO_TABLE]["stageList"][stage_id]["levelId"]
    if current != level_id:
        warn_once(f"Rule {medal_id}: stage {stage_id} now uses level {current}, not {level_id}, so it never awards")
    return current == level_id
