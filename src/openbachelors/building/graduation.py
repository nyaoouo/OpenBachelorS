"""基建 at graduation: every slot cleared, rooms raised and empty ones filled, as far as the power allows."""
from collections import Counter

from ..const.filepath import BUILDING_DATA, TMPL_JSON
from ..graduation import Graduation
from ..util.const_json_loader import const_json_loader
from .clock import sync_opening_base_clock
from .diy import refresh_opening_room_comfort
from .efficiency import base_multiplier
from .facilities import ROOM_UPGRADES, finish_opening_room_upgrade
from .intimacy import sync_opening_trust
from .rooms import AUTO_ROOMS, EARLY_ROOMS, building_available, grant_dorm_starter_once, set_built_opening_room


# Who gets the power first; other room types follow.
PRIORITY = {"CONTROL": 0, "POWER": 1, "MANUFACTURE": 2, "TRADING": 2, "DORMITORY": 3}


def _priority(room_id):
    return PRIORITY.get(room_id, len(PRIORITY))


def _power(building):
    rooms = const_json_loader[BUILDING_DATA]["rooms"]
    return sum(
        rooms[slot["roomId"]]["phases"][slot["level"] - 1]["electricity"]
        for _, slot in building["roomSlots"] if slot["level"] > 0
    )


def _finish_upgrades(player_data, timestamp):
    slots = player_data["building"]["roomSlots"]
    for slot_id, level in list(player_data.extra_save.save_obj.get(ROOM_UPGRADES, {}).items()):
        slots[slot_id]["completeConstructTime"] = min(slots[slot_id]["completeConstructTime"], timestamp)
        finish_opening_room_upgrade(player_data, slot_id, level, timestamp)


def _clear_slots(player_data, timestamp):
    """Clear every slot and raise the drone limit; a dormitory needs power, so its slot is left to be filled."""
    data = const_json_loader[BUILDING_DATA]
    building = player_data["building"]
    slots = building["roomSlots"]
    labor = building["status"]["labor"]
    for slot_id, definition in data["layouts"]["v0"]["slots"]:
        if slot_id in slots:
            continue
        room_id = AUTO_ROOMS.get(definition["category"])
        phase = data["rooms"][room_id]["phases"][0] if room_id else None
        if phase is not None and phase["electricity"] >= 0:
            set_built_opening_room(building, slot_id, room_id, phase, timestamp)
        else:
            slots[slot_id] = {
                "state": 0, "level": 0, "roomId": "NONE", "charInstIds": [], "completeConstructTime": -1,
            }
        if labor["value"] >= labor["maxValue"]:
            # A full stock has an old clock, which would at once fill the new room.
            labor["lastUpdateTime"], labor["processPoint"] = timestamp, 0
        labor["maxValue"] += definition["provideLabor"]


def _raise_room(building, slot_id):
    """Raise a built room level by level while the power lasts."""
    slot = building["roomSlots"][slot_id]
    phases = const_json_loader[BUILDING_DATA]["rooms"][slot["roomId"]]["phases"]
    level = target = slot["level"]
    spare = _power(building) - phases[level - 1]["electricity"]
    while target < len(phases) and spare + phases[target]["electricity"] >= 0:
        target += 1
    if target == level:
        return
    staff = slot["charInstIds"].copy()
    slot["charInstIds"] = staff + [-1] * (phases[target - 1]["maxStationedNum"] - len(staff))
    slot["level"] = target
    refresh_opening_room_comfort(building, slot_id)


def _fill_slots(player_data, room_ids, timestamp):
    """Build these types in empty slots: the default layout first, then up to the room limits."""
    data = const_json_loader[BUILDING_DATA]
    layout = data["layouts"]["v0"]["slots"]
    default = {slot_id: slot["roomId"] for slot_id, slot in const_json_loader[TMPL_JSON]["building"]["roomSlots"]}
    building = player_data["building"]
    slots = building["roomSlots"]
    for limits in (Counter(default.values()), {room_id: data["rooms"][room_id]["maxCount"] for room_id in room_ids}):
        for room_id in room_ids:
            room = data["rooms"][room_id]
            phase = room["phases"][0]
            empty = [
                slot_id for slot_id, slot in slots
                if slot["roomId"] == "NONE" and layout[slot_id]["category"] == room["category"]
                and (slot_id == data["meetingSlotId"]) == (room_id == "MEETING")
            ]
            for slot_id in sorted(empty, key=lambda slot_id: default.get(slot_id) != room_id):
                built = sum(slot["roomId"] == room_id for _, slot in slots)
                if built >= limits[room_id] or _power(building) + phase["electricity"] < 0:
                    break
                set_built_opening_room(
                    building, slot_id, room_id, phase, timestamp, multiplier=base_multiplier(player_data)
                )
                if room_id == "DORMITORY":
                    grant_dorm_starter_once(player_data, slot_id)
                _raise_room(building, slot_id)


def _base(player_data, timestamp):
    # Production, morale and trust are settled at the old levels first.
    sync_opening_base_clock(player_data, timestamp)
    sync_opening_trust(player_data, timestamp)
    _finish_upgrades(player_data, timestamp)
    _clear_slots(player_data, timestamp)

    building = player_data["building"]
    buildable = sorted(
        (room_id for room_id, _ in const_json_loader[BUILDING_DATA]["rooms"] if room_id in EARLY_ROOMS),
        key=_priority,
    )
    _fill_slots(player_data, ["POWER"], timestamp)
    built = sorted(
        ((slot_id, slot["roomId"]) for slot_id, slot in building["roomSlots"] if slot["state"] == 2),
        key=lambda pair: _priority(pair[1]),
    )
    for slot_id, _ in built:
        _raise_room(building, slot_id)
    _fill_slots(player_data, buildable, timestamp)
    sync_opening_base_clock(player_data, timestamp)


ENTRY = Graduation(
    id="building",
    name="基建",
    note="已有房间的种类、干员和产物不变；电力不够时先升制造站和贸易站。",
    opened=building_available,
    graduated=_base,
)
