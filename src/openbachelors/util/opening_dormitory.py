from dataclasses import replace

from .opening_base_efficiency import base_multiplier
from .opening_base_skills import BASE_ASSIGNMENTS, base_skill_context, room_result
from .opening_base_skills_dormitory import full_morale, seated, swaps_morale


def _dormitories(player_data, context):
    """(slot_id, stored record) of every built dormitory."""
    rooms = player_data["building"]["rooms"]
    return [
        (slot_id, rooms["DORMITORY"][slot_id])
        for slot_id, (room_type, _) in context.rooms.items()
        if room_type == "DORMITORY" and "DORMITORY" in rooms and slot_id in rooms["DORMITORY"]
    ]


def _write(record, key, value):
    # Reading through the record would add empty entries to the delta.
    if record["buff"].copy()["apCost"][key] != value:
        record["buff"]["apCost"][key] = value


def _release_moved_target(player_data, context, slot_id, record):
    """Frees the "single" target who took another seat of her dormitory."""
    target = context.locks.get(slot_id)
    assigned = player_data.extra_save.save_obj.get(BASE_ASSIGNMENTS, {}).get(target)
    seats = [staff.index for staff in seated(context, slot_id) if staff.inst_id == target]
    if assigned and seats and list(assigned[:2]) != [slot_id, seats[0]]:
        _write(record, "single", {"target": None, "value": 0})


def settle_new_seats(player_data, slot_id, newcomers, timestamp):
    """What taking a seat does at once: 患难之交 swaps morale, and a moved "single" target is freed."""
    if player_data["building"]["roomSlots"][slot_id]["roomId"] != "DORMITORY":
        return
    context = base_skill_context(player_data, timestamp)
    record = dict(_dormitories(player_data, context)).get(slot_id)
    if record is None:
        return
    _release_moved_target(player_data, context, slot_id, record)
    chars = player_data["building"]["chars"]
    occupants = seated(context, slot_id)
    for staff in occupants:
        # A second call finds her no longer full, or her partner as full as she is.
        if staff.inst_id not in newcomers or not full_morale(staff) or not swaps_morale(staff):
            continue
        ahead = [other for other in occupants if other.index < staff.index]
        if not ahead:
            continue
        other = max(ahead, key=lambda one: one.index)
        if other.ap == staff.ap:
            continue
        for inst_id, ap in ((staff.inst_id, other.ap), (other.inst_id, staff.ap)):
            chars[inst_id]["ap"] = ap
            chars[inst_id]["lastApAddTime"] = timestamp  # the swapped morale starts its own interval


def _settled_result(context, slot_id):
    """The dormitory's result with its "single" recovery resting on the target it names."""
    locks = dict(context.locks)
    for _ in range(len(context.staff) + 1):
        result = room_result(replace(context, locks=locks), slot_id)
        if result.single is None or result.single[0] == locks.get(slot_id):
            break
        locks[slot_id] = result.single[0]
    return result


def _for_everyone(result):
    """The "all" recovery the client's meter shows: per skill what each of its targets gets, the largest."""
    # 〔本地近似〕 extras that only some operators get stay out of the meter.
    return max((
        min(value for _, kind, value in part.peaks if kind == "all")
        for _, _, part in result.parts if any(kind == "all" for _, kind, _ in part.peaks)
    ), default=0)


def sync_dormitories(player_data, timestamp):
    """Writes the dormitories' recovery terms for the client and keeps each "single" target."""
    context = base_skill_context(player_data, timestamp)
    multiplier = base_multiplier(player_data)
    for slot_id, record in _dormitories(player_data, context):
        result = _settled_result(context, slot_id)
        target, value = result.single or (None, 0)
        _write(record, "all", round(_for_everyone(result) * multiplier))
        _write(record, "single", {"target": target, "value": round(value * multiplier)})
