from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier
from .opening_base_skills import base_skill_context, morale_deltas, record_base_assignments
from .opening_guide import opening_items


ACTIVE_MORALE_CHARS = "opening_workforce_active_chars"
FRACTIONAL_MORALE = "opening_workforce_fractional_morale"
MAX_MORALE = 24 * 360000
PRODUCTIVE_ROOMS = {"MANUFACTURE", "TRADING", "HIRE", "RECYCLE", "MEETING", "TRAINING"}
SKILL_MORALE_ROOMS = {"MANUFACTURE", "TRADING"}
TEAM_DISCOUNTS = {
    "MANUFACTURE": "manufactManpowerCostByNum",
    "TRADING": "tradingManpowerCostByNum",
}


def workforce_rates(building, timestamp, morale=None):
    config = const_json_loader[BUILDING_DATA]
    chars = building["chars"]
    rooms = building["rooms"]
    staffed_rooms = {}
    for slot_id, slot in opening_items(building["roomSlots"]):
        if "state" not in slot or slot["state"] != 2 or "charInstIds" not in slot:
            continue
        staff = [
            str(char_id) for char_id in slot["charInstIds"].copy()
            if char_id != -1 and str(char_id) in chars
        ]
        if staff:
            staffed_rooms[slot_id] = slot, staff

    threshold = config["tiredApThreshold"]
    control_slot = config["controlSlotId"]
    control_staff = staffed_rooms.get(control_slot, (None, []))[1]
    global_discount = sum(chars[char_id]["ap"] > threshold for char_id in control_staff)
    global_discount *= config["controlData"]["basicCostBuff"]
    rates = {}
    for slot_id, (slot, staff) in staffed_rooms.items():
        room_type = slot["roomId"]
        phase = slot["level"] - 1
        if room_type == "DORMITORY":
            dorm = config["dormData"]["phases"][phase]
            comfort = min(dorm["decorationLimit"], rooms[room_type][slot_id]["comfort"])
            rate = dorm["manpowerRecover"] + comfort // config["comfortManpowerRecoverFactor"]
        else:
            base_cost = config["rooms"][room_type]["phases"][phase]["manpowerCost"]
            if not base_cost:
                continue
            if room_type in PRODUCTIVE_ROOMS and rooms[room_type][slot_id]["state"] != 1:
                continue
            if room_type == "TRAINING":
                deadline = rooms[room_type][slot_id]["completeWorkTime"]
                if 0 <= deadline <= timestamp:
                    continue
            team_discount = 0
            if room_type in TEAM_DISCOUNTS:
                awake = sum(chars[char_id]["ap"] > threshold for char_id in staff)
                team_discount = config[TEAM_DISCOUNTS[room_type]][awake]
            rate = -max(0, base_cost + global_discount + team_discount)
            if morale is not None and room_type in SKILL_MORALE_ROOMS:
                rates.update((char_id, rate + morale.get(char_id, 0)) for char_id in staff)
                continue
            if room_type == "TRAINING":
                trainer = slot["charInstIds"][0]
                staff = [str(trainer)] if trainer != -1 else []
        rates.update(dict.fromkeys(staff, rate))
    return rates


def in_dormitory(building, char):
    slots = building["roomSlots"]
    return char["roomSlotId"] in slots and slots[char["roomSlotId"]]["roomId"] == "DORMITORY"


def sync_workforce(player_data, timestamp, stopped_at=None):
    if not player_data.is_opening:
        return
    record_base_assignments(player_data, timestamp)
    building = player_data["building"]
    stopped_at = stopped_at or {}
    extra = player_data.extra_save.save_obj
    chars = building["chars"]
    fractions = {char_id: progress for char_id, progress in extra.get(FRACTIONAL_MORALE, {}).items() if char_id in chars}
    previous = extra.get(ACTIVE_MORALE_CHARS)
    if previous is None:
        # Existing profiles start at their saved morale on first use.
        affected = {char_id for char_id, char in opening_items(chars) if char["changeScale"]}
    else:
        affected = {char_id for char_id in previous if char_id in chars}
        for char_id in affected:
            char = chars[char_id]
            rate, remainder = fractions.get(char_id, (char["changeScale"], 0))
            cutoff = stopped_at.get(char["roomSlotId"])
            if cutoff is not None and (not rate or in_dormitory(building, char)):
                cutoff = None
            end = min(timestamp, cutoff) if cutoff is not None else timestamp
            elapsed = end - char["lastApAddTime"]
            if elapsed > 0 and rate:
                ap = char["ap"]
                change, fraction = divmod(round(remainder + elapsed * rate, 9), 1)
                exact_ap = ap + int(change)
                new_ap = min(MAX_MORALE, max(0, exact_ap))
                fraction = round(fraction, 9) if 0 <= exact_ap < MAX_MORALE else 0
                if ap != new_ap:
                    char["ap"] = new_ap
                if fraction != remainder:
                    fractions[char_id] = (rate, fraction)
                if ap != new_ap or fraction != remainder:
                    char["lastApAddTime"] = timestamp
            if cutoff is not None and char["lastApAddTime"] < timestamp:
                char["lastApAddTime"] = timestamp

    rates = workforce_rates(building, timestamp, morale_deltas(base_skill_context(player_data, timestamp)))
    multiplier = base_multiplier(player_data)
    for char_id in affected | rates.keys():
        char = chars[char_id]
        rate = round(rates.get(char_id, 0) * multiplier, 9)
        old_rate, remainder = fractions.get(char_id, (char["changeScale"], 0))
        # The client projects integer rates while the server retains exact progress.
        wire_rate = round(rate)
        if wire_rate != char["changeScale"]:
            char["changeScale"] = wire_rate
        if rate != old_rate or (previous is None and rate):
            char["lastApAddTime"] = timestamp
        if remainder or rate != wire_rate:
            fractions[char_id] = (rate, remainder)
        else:
            fractions.pop(char_id, None)
    if fractions:
        extra[FRACTIONAL_MORALE] = fractions
    else:
        extra.pop(FRACTIONAL_MORALE, None)
    extra[ACTIVE_MORALE_CHARS] = sorted(char_id for char_id, rate in rates.items() if rate)
