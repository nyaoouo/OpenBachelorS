"""What a settled Integrated Strategies run gives: task progress, experience and the weekly counters."""
from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from ..util.const_json_loader import const_json_loader
from . import NODE_MISSIONS, table
from .base import Run
from .experience import add_experience, score_experience
from .missions import (
    add_node_progress,
    node_rows,
    owned_special_operators,
    record_weekly,
)


def _theme_operator(player_data, theme_id):
    """The owned, taken over special operator who grows by this theme."""
    troop = player_data["troop"]
    basics = table()["operatorBasicData"]
    for inst_id, char in owned_special_operators(player_data):
        char_id = char["charId"]
        if basics[char_id]["targetId"] == theme_id and "spOperator" in troop and char_id in troop["spOperator"]:
            return inst_id, char
    return None


def _count_tasks(player_data, run):
    """Count the node tasks, whose texts all ask for 常规行动."""
    brief = run.brief
    if brief["mode"] != "NORMAL" or brief["predefined"]:
        return
    for mission_id, row in node_rows(run.char_id):
        entry = NODE_MISSIONS.get(row["template"])
        if entry is None:
            continue
        params = row["param"].copy()
        if entry.grade is not None and brief["modeGrade"] < entry.grade(params):
            continue
        add_node_progress(player_data, mission_id, entry.settled(run, params))


def run_settled(player_data, brief, record, progress, score, *, started):
    """Count a settled run; returns the spOperatorInfo rows of the reply."""
    if not started:
        return []
    theme_id, rows = brief["theme"], []
    if found := _theme_operator(player_data, theme_id):
        inst_id, char = found
        bands = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]["bandRef"]
        _count_tasks(player_data, Run(
            brief=brief, record=record, progress=progress, char_id=char["charId"], bands=bands,
        ))
        if brief["mode"] == "NORMAL":
            level, exp = char["level"], char["exp"]
            add_experience(char, score_experience(score))
            rows = [{
                "instId": str(inst_id), "lvlBefore": level, "lvlAfter": char["level"],
                "expBefore": exp, "expAfter": char["exp"],
            }]
    record_weekly(player_data, {f"Rlv2SettleGame:{theme_id}": 1, "Rlv2SettleGameTimes": 1})
    return rows
