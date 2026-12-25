"""特勤培训 (special_operator_table): the node training of operators who grow by one theme of a special mode."""
from collections import defaultdict

from ..gacha.professions import SPECIAL_OPERATOR_TABLE, special_operator_ids
from ..registry import Registry
from ..resource.stock_base import unsupported_rows
from ..util.const_json_loader import const_json_loader
from .base import NodeMission


TRAINING_ONLY = "特勤干员的等级、精英阶段、技能与模组只能通过「特勤培训」提升。"


def _node_missions():
    from .conditions import ENTRIES

    return ENTRIES


NODE_MISSIONS: Registry[NodeMission] = Registry("special-operator-missions", _node_missions)


def is_special_operator(char_id):
    return char_id in special_operator_ids()


def table():
    return const_json_loader[SPECIAL_OPERATOR_TABLE]


def _mission_rows():
    return table()["nodeUnlockMissionData"] if SPECIAL_OPERATOR_TABLE in const_json_loader else ()


def watched_events(stage_id):
    """The named events of a stage's battle report which a node mission reads."""
    events = set()
    for _, row in _mission_rows():
        entry = NODE_MISSIONS.get(row["template"])
        if entry is not None and entry.watched is not None:
            stage, event = entry.watched(row["param"].copy())
            if stage == stage_id:
                events.add(event)
    return sorted(events)


def overview_items():
    """Overview rows for node mission templates nothing counts."""
    missing = defaultdict(list)
    for mission_id, row in _mission_rows():
        if NODE_MISSIONS.get(row["template"]) is None:
            missing[row["template"]].append(mission_id)
    return unsupported_rows(
        "special-operator-mission", missing, "{count} 个特勤任务用模板 {key}（如 {first}），本地不会计数。",
    )
