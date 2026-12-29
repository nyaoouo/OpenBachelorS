from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from .assistant_report import observe_assistants
from .rooms import building_error, building_available
from ..mission.missions import record_opening_mission_progress
from ..char_build.favor import FAVOR_TABLE, _alter_group, add_opening_trust, load_opening_trust_multiplier
from ..push_message import message, push


TRUST_CLOCK = "building_trust_clock"
TRUST_INTERVALS = {"normal": 86400, "assist": 43200, "private": 43200}
NO_TRUST = {"add": -1, "ts": 0}


def built_trust_rooms(building, room_type):
    rooms = building["rooms"]
    slots = building["roomSlots"]
    if room_type in rooms:
        for slot_id, room in rooms[room_type]:
            if slot_id in slots and slots[slot_id]["state"] == 2:
                yield slot_id, room, slots[slot_id]["level"]


def trust_from_comfort(comfort, units, cap):
    # Permit the first trust interaction in an undecorated opening base.
    return max(1, min(cap, comfort // units))


def current_trust_awards(building, due):
    data = const_json_loader[BUILDING_DATA]
    slots = building["roomSlots"]
    awards = {kind: {} for kind in due}
    if "normal" in due or "assist" in due:
        layout = data["layouts"]["v0"]["slots"]
        phases = data["dormData"]["phases"]
        dorms = {
            layout[slot_id]["storeyId"]: min(room["comfort"], phases[level - 1]["decorationLimit"])
            for slot_id, room, level in built_trust_rooms(building, "DORMITORY")
        }
        total_comfort = sum(dorms.values())
    if "normal" in due:
        amount = trust_from_comfort(total_comfort, 200, 100)
        awards["normal"] = {
            str(inst_id): amount
            for _, slot in slots
            if "state" in slot and slot["state"] == 2 and slot["roomId"] != "PRIVATE"
            for inst_id in slot["charInstIds"].copy() if inst_id != -1
        }
    if "assist" in due:
        control_level = slots[data["controlSlotId"]]["level"]
        for index, inst_id in enumerate(building["assist"].copy()):
            if inst_id == -1 or control_level < data["assistantUnlock"][index]:
                continue
            if index == 0:
                amount = trust_from_comfort(total_comfort, 40, 500)
            else:
                amount = trust_from_comfort(dorms.get(f"B{index}", 0), 40, 125)
            awards["assist"][str(inst_id)] = amount
    if "private" in due:
        phases = data["privateRoomData"]["phases"]
        for _, room, level in built_trust_rooms(building, "PRIVATE"):
            comfort = min(room["comfort"], phases[level - 1]["decorationLimit"])
            amount = trust_from_comfort(comfort, 40, 125)
            for inst_id in room["owners"].copy():
                if inst_id != -1:
                    previous = awards["private"].get(str(inst_id), 0)
                    awards["private"][str(inst_id)] = max(previous, amount)
    return awards


def sync_opening_trust(player_data, timestamp):
    observe_assistants(player_data, timestamp)
    extra = player_data.extra_save.save_obj
    if TRUST_CLOCK not in extra:
        # Old saves have no record of who was present at an earlier reset.
        extra[TRUST_CLOCK] = timestamp
        return
    due = {}
    for kind, interval in TRUST_INTERVALS.items():
        # CN/Taipei 04:00 and 16:00 correspond to 20:00 and 08:00 UTC.
        reset = (timestamp + 14400) // interval * interval - 14400
        if reset > extra[TRUST_CLOCK]:
            due[kind] = reset
    if not due:
        return

    building = player_data["building"]
    awards = current_trust_awards(building, due)
    owned = player_data["troop"]["chars"]
    cap = const_json_loader[FAVOR_TABLE]["maxFavor"]
    for inst_id, char in building["chars"]:
        available = inst_id in owned and owned[inst_id]["favorPoint"] < cap
        saved = char["bubble"] if "bubble" in char else None
        bubbles = saved.copy() if saved is not None else {}
        updated = False
        for kind, boundary in due.items():
            pending = bubbles.get(kind) or NO_TRUST
            amount = awards[kind].get(inst_id, -1) if available else -1
            if amount > 0 or pending["add"] > 0:
                bubbles[kind] = {"add": amount, "ts": boundary}
                updated = True
        if updated:
            for kind in TRUST_INTERVALS:
                if not bubbles.get(kind):
                    bubbles[kind] = NO_TRUST
            char["bubble"] = bubbles
    extra[TRUST_CLOCK] = max(due.values())


def claim_opening_trust(player_data, timestamp, inst_id=None, kind=None):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    sync_opening_trust(player_data, timestamp)
    troop = player_data["troop"]
    owned = troop["chars"]
    staff = player_data["building"]["chars"]
    inst_ids = [str(inst_id)] if inst_id is not None else [key for key, _ in staff]
    kinds = (kind,) if kind is not None else ("assist", "private", "normal")
    multiplier = load_opening_trust_multiplier()
    counts = dict.fromkeys(TRUST_INTERVALS, 0)
    for category in kinds:
        for key in inst_ids:
            if key not in owned or key not in staff or "bubble" not in staff[key]:
                continue
            bubbles = staff[key]["bubble"]
            if bubbles is None or category not in bubbles:
                continue
            pending = bubbles[category]
            if pending is None or pending["add"] <= 0 or ("ts" in pending and pending["ts"] > timestamp):
                continue
            amount = pending["add"]
            pending["add"] = -1
            if add_opening_trust(troop, key, amount, multiplier=multiplier):
                counts[category] += 1
    total = sum(counts.values())
    response = {} if kind is not None else counts
    if total:
        observe_assistants(player_data, timestamp)
        record_opening_mission_progress(player_data, "GainIntimacy", total)
        emit_assist_full_favor(player_data, response)
    return response


def emit_assist_full_favor(player_data, response):
    changes = player_data.sav_pending_delta_json.modified_dict["troop"]["chars"]
    cap = const_json_loader[FAVOR_TABLE]["maxFavor"]
    reached = {key for key, row in changes.items() if row.get("favorPoint") == cap}
    if not reached:
        return
    assistants = player_data["building"]["assist"].copy()
    chars = player_data["troop"]["chars"]
    # The client resolves every seat before handling the message and aborts on an empty one.
    if any(str(inst_id) not in chars for inst_id in assistants):
        return
    previous = player_data.json_with_delta["troop"]["chars"]
    notified = set()
    for inst_id in assistants:
        key = str(inst_id)
        if key not in reached or key not in previous or previous[key]["favorPoint"] >= cap:
            continue
        char_id = chars[key]["charId"]
        if char_id not in notified:
            push(response, message("buildingAssistFullFavor", {"charInstId": inst_id}))
            notified.update(_alter_group(char_id) or (char_id,))


def validate_opening_assistant(player_data, index, inst_id):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    data = const_json_loader[BUILDING_DATA]
    control = player_data["building"]["roomSlots"][data["controlSlotId"]]
    thresholds = data["assistantUnlock"]
    if not 0 <= index < len(thresholds) or control["level"] < thresholds[index]:
        return building_error("Assistant slot is locked", "building_assistant_slot_locked")
    if inst_id != -1 and (
        str(inst_id) not in player_data["troop"]["chars"] or str(inst_id) not in player_data["building"]["chars"]
    ):
        return building_error("Operator is not owned", "building_trust_operator_missing")
    return None


def validate_opening_private_owner(player_data, slot_id, inst_id):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    building = player_data["building"]
    rooms = {key: room for key, room, _ in built_trust_rooms(building, "PRIVATE")}
    if slot_id not in rooms:
        return building_error("Activity room is unavailable", "building_private_room_unavailable")
    if inst_id != -1 and (str(inst_id) not in player_data["troop"]["chars"] or str(inst_id) not in building["chars"]):
        return building_error("Operator is not owned", "building_trust_operator_missing")
    if inst_id != -1 and any(
        key != slot_id and inst_id in room["owners"].copy()
        for key, room in building["rooms"]["PRIVATE"]
    ):
        return building_error("Operator already uses an activity room", "building_private_owner_already_assigned")
    return None
