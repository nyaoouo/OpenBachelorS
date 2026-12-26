"""特勤任务: the node tasks and the weekly tasks in mission.missions."""
from ..const.filepath import RES_EXCEL_DIRPATH
from ..gacha.professions import special_operator_ids
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import get_char_num_id
from ..mission.missions import MISSION_TABLE, OPENING_COUNTERS, mission_day, mission_progress
from ..user.guide import mapping_items
from . import NODE_MISSIONS, table
from .experience import add_experience, is_full, pinned_operator


NODE_BUCKET = "SPECIAL_OPERATOR"
WEEKLY_BUCKET = "SPECIAL_OPERATOR_WEEKLY"
EXTRA = "specialOperator"


def owned_special_operators(player_data):
    """(instance id, operator) of each special operator in the troop."""
    chars = player_data["troop"]["chars"]
    for char_id in sorted(special_operator_ids()):
        inst_id = str(get_char_num_id(char_id))
        if inst_id in chars:
            yield inst_id, chars[inst_id]


def node_rows(char_id):
    """(mission id, row) of the node tasks of an operator."""
    rows = table()["nodeUnlockMissionData"]
    for _, mission_id in table()["nodeUnlockMissionGroup"][char_id]["missionIds"]:
        yield mission_id, rows[mission_id]


def _bucket(missions, name):
    if name not in missions:
        missions[name] = {}
    return missions[name]


def write_node_missions(player_data, char_id):
    bucket = _bucket(player_data["mission"]["missions"], NODE_BUCKET)
    for mission_id, row in node_rows(char_id):
        entry = NODE_MISSIONS.get(row["template"])
        if entry is not None and mission_id not in bucket:
            bucket[mission_id] = mission_progress(2, entry.target(row["param"].copy()), 0)


def node_mission(player_data, mission_id):
    """(state, value, target) of a node task, or None while it is not written."""
    missions = player_data["mission"]["missions"]
    if NODE_BUCKET not in missions or mission_id not in missions[NODE_BUCKET]:
        return None
    node = missions[NODE_BUCKET][mission_id]
    progress = node["progress"][0]
    return node["state"], progress["value"], progress["target"]


def add_node_progress(player_data, mission_id, gain):
    """Add an amount, or the squads not counted yet, to a task which is not finished."""
    current = node_mission(player_data, mission_id)
    if current is None or current[0] == 3 or not gain:
        return
    _, value, target = current
    if isinstance(gain, set):
        squads = player_data.extra_save.save_obj.setdefault(EXTRA, {}).setdefault("squads", {})
        squads[mission_id] = sorted(gain.union(squads.get(mission_id, ())))
        value = len(squads[mission_id])
    else:
        value += gain
    player_data["mission"]["missions"][NODE_BUCKET][mission_id] = mission_progress(2, target, value)


def finish_node_mission(player_data, mission_id):
    current = node_mission(player_data, mission_id)
    if current is not None and current[0] != 3:
        target = current[2]
        player_data["mission"]["missions"][NODE_BUCKET][mission_id] = mission_progress(3, target, target)


def forget_node_missions(missions, extra, char_id):
    """Drop the node tasks of a removed operator and the squads they counted."""
    bucket = missions[NODE_BUCKET] if NODE_BUCKET in missions else {}
    squads = extra[EXTRA].get("squads", {}) if EXTRA in extra else {}
    for mission_id, _ in node_rows(char_id):
        if mission_id in bucket:
            del bucket[mission_id]
        squads.pop(mission_id, None)


def _weekly_open(player_data):
    from ..quest.stage import has_cleared_opening_stage

    owned = [char for _, char in owned_special_operators(player_data)]
    return (
        bool(owned)
        and has_cleared_opening_stage(player_data, table()["constData"]["weeklyTaskBoardUnlock"])
        and not all(is_full(char) for char in owned)
    )


def _weekly_rules(timestamp):
    mission_table = const_json_loader[MISSION_TABLE]
    for _, group in mission_table["soCharMissionGroupInfo"]:
        if group["startTs"] <= timestamp <= group["endTs"]:
            return [mission_table["missions"][mission_id] for _, mission_id in group["missionIds"]]
    return []


def _clear(missions):
    if WEEKLY_BUCKET in missions:
        bucket = missions[WEEKLY_BUCKET]
        for mission_id in [key for key, _ in mapping_items(bucket)]:
            del bucket[mission_id]


def refresh_weekly(player_data, missions, timestamp, events=None):
    """Open, renew or empty the weekly bucket of `missions`, counting `events` while it is open."""
    if not _weekly_open(player_data):
        if WEEKLY_BUCKET in missions and missions[WEEKLY_BUCKET]:
            claimed = [key for key, node in mapping_items(missions[WEEKLY_BUCKET]) if node["state"] == 3]
            player_data.extra_save.save_obj[EXTRA]["week"]["claimed"] = claimed
            _clear(missions)
        return
    day = mission_day(timestamp)
    start = day - (day + 3) % 7
    extra = player_data.extra_save.save_obj.setdefault(EXTRA, {})
    if "week" not in extra or extra["week"]["day"] != start:
        extra["week"] = {"day": start, "values": {}}
        _clear(missions)
    values = extra["week"]["values"]
    for event, amount in (events or {}).items():
        values[event] = values.get(event, 0) + amount
    rules = _weekly_rules(timestamp)
    bucket = _bucket(missions, WEEKLY_BUCKET)
    ids = {rule["id"] for rule in rules}
    for mission_id in [key for key, _ in mapping_items(bucket) if key not in ids]:
        del bucket[mission_id]
    for rule in rules:
        mission_id, params = rule["id"], rule["param"].copy()
        if mission_id in bucket and bucket[mission_id]["state"] == 3:
            continue
        target = int(params[1])
        if mission_id in extra["week"].get("claimed", ()):
            bucket[mission_id] = mission_progress(3, target, target)
            continue
        event = ":".join([rule["template"], *params[2:]])
        bucket[mission_id] = mission_progress(2, target, values.get(event, 0))


def record_weekly(player_data, events):
    # Reading a key of the save records it in the reply delta, so accounts without the operators are not touched.
    if any(owned_special_operators(player_data)):
        refresh_weekly(player_data, player_data["mission"]["missions"], int(faketime()), events)


def record_sanity(player_data, amount):
    """Count sanity a settled battle, a sweep or drone charging kept."""
    if amount > 0:
        total = player_data.extra_save.save_obj.setdefault(OPENING_COUNTERS, {}).setdefault("total", {})
        total["CostAp"] = total.get("CostAp", 0) + amount
        record_weekly(player_data, {"CostAp": amount})


def can_claim_weekly(player_data):
    char = pinned_operator(player_data)
    return char is not None and not is_full(char)


def gain_pinned_experience(player_data, amount):
    char = pinned_operator(player_data)
    if char is not None:
        add_experience(char, amount)
