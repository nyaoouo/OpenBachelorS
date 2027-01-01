from ...const.filepath import SANDBOX_PERM_TABLE
from . import TOPICS
from ...util.const_json_loader import const_json_loader
from ...quest.stage import has_cleared_opening_stage


RECLAMATION_UNLOCK_STAGE = "main_03-08"


def reclamation_available(player_data):
    return has_cleared_opening_stage(player_data, RECLAMATION_UNLOCK_STAGE)


def reclamation_topics():
    closed = {topic.id for topic in TOPICS if topic.available is not None and not topic.available()}
    table = const_json_loader[SANDBOX_PERM_TABLE]
    basic = table["basicInfo"]
    details = table["detail"]
    return {
        topic.id: topic.template
        for topic in TOPICS
        if topic.id not in closed and topic.id in basic and basic[topic.id]["topicTemplate"] == topic.template
        and topic.template in details and topic.id in details[topic.template]
    }


def topic_overlay_items():
    """Overview rows for topics of the table that no version package runs."""
    # A topic of our own that is switched off is no gap.
    served = reclamation_topics().keys() | {topic.id for topic in TOPICS if topic.available is not None}
    return [
        {"id": f"sandbox-topic:{topic_id}", "state": "off", "reason": "生息演算的这个版本没有本地实现，不会开放。"}
        for topic_id, _ in const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"] if topic_id not in served
    ]


def _fill_missing(target, defaults):
    for key, value in defaults.items():
        if key not in target or (isinstance(value, dict) and target[key] is None):
            target[key] = value
        elif isinstance(value, dict) and value:
            _fill_missing(target[key], value)


def add_missing(rows, key, values):
    """Extend a saved list by the values it lacks."""
    own = rows[key].copy() if key in rows else []
    missing = [value for value in values if value not in own]
    if missing:
        rows[key] = own + missing


def raise_amounts(balance, floors):
    """Raise saved amounts to their floors."""
    for key, floor in floors.items():
        if key not in balance or balance[key] < floor:
            balance[key] = floor


def refresh_opening_reclamation(player_data, timestamp):
    if "sandboxPerm" not in player_data:
        player_data["sandboxPerm"] = {}
    sandbox = player_data["sandboxPerm"]
    topics = reclamation_topics() if reclamation_available(player_data) else {}
    is_closed = not topics
    if "isClose" not in sandbox or sandbox["isClose"] != is_closed:
        sandbox["isClose"] = is_closed
    if is_closed:
        return

    table = const_json_loader[SANDBOX_PERM_TABLE]
    basic = table["basicInfo"]
    _fill_missing(sandbox, {"template": {}, "summary": {}, "loadTs": timestamp})
    if "topic" not in sandbox or sandbox["topic"] not in topics:
        sandbox["topic"] = max(topics, key=lambda topic_id: basic[topic_id]["sortId"])
    if "pin" not in sandbox or (sandbox["pin"] != "" and sandbox["pin"] not in topics):
        sandbox["pin"] = ""

    for topic_id, template in topics.items():
        _fill_missing(sandbox["template"], {template: {topic_id: {}}})
        summary = TOPICS.get(topic_id).refresh(player_data, topic_id, timestamp)
        _fill_missing(sandbox["summary"], {template: {topic_id: summary}})
