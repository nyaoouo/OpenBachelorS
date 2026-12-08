from collections import Counter

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_trust import sync_opening_trust
from .opening_base_decor import reconcile_opening_furniture_use, refresh_opening_room_comfort
from .opening_building import (
    PAID_DORMITORY_CONSTRUCTION,
    advance_opening_factory,
    building_error,
    inventory_count,
    opening_building_available,
    sync_opening_power,
    update_opening_factory,
)
from .opening_drops import grant_battle_item
from .opening_facilities import FUNCTIONAL_CATEGORIES, ROOM_UPGRADES
from .opening_trading import update_trading_room


def downgrade_breaks_upgrade(slots, upgrades, config, slot_id, target_level):
    definitions = config["rooms"]
    for pending_id, level in upgrades.items():
        room_id = slots[pending_id]["roomId"]
        room_count = sum(slot["roomId"] == room_id for _, slot in slots)
        condition_id = definitions[room_id]["phases"][level - 1]["unlockCondId"]
        requirement = config["roomUnlockConds"][condition_id]["number"][str(room_count)]
        required_type = requirement["type"]
        required_level = requirement["level"]
        required_count = requirement["count"]
        eligible = [
            key for key, slot in slots
            if slot["state"] == 2
            and slot["level"] >= required_level
            and (
                slot["roomId"] == required_type
                or (
                    required_type == "FUNCTIONAL"
                    and definitions[slot["roomId"]]["category"] in FUNCTIONAL_CATEGORIES
                )
            )
        ]
        if slot_id in eligible and target_level < required_level and len(eligible) == required_count:
            return True
    return False


def prepare_factory_downgrade(player_data, room, level, target_level, timestamp, config):
    advance_opening_factory(room, level, timestamp)
    formulas = config["manufactFormulas"]
    formula = formulas[room["formulaId"] or "1"]
    stop_formula = target_level == 0 or any(
        requirement["roomId"] == "MANUFACTURE" and requirement["roomLevel"] > target_level
        for _, requirement in formula["requireRooms"]
    )
    capacity = (
        config["manufactData"]["phases"][target_level - 1]["outputCapacity"]
        if target_level else 0
    )
    output_weight = room["outputSolutionCnt"] * formula["weight"]
    if output_weight and (stop_formula or output_weight > capacity):
        return building_error("Collect the current output first", "building_room_output_pending")
    if stop_formula:
        inventory = player_data["inventory"]
        for _, item in formula["costs"]:
            item_id = item["id"]
            refund = item["count"] * room["remainSolutionCnt"]
            if refund:
                inventory[item_id] = inventory_count(inventory, item_id) + refund
        room["formulaId"] = "1"
        room["remainSolutionCnt"] = 0
        room["saveTime"] = 0
        room["processPoint"] = 0
    if stop_formula or output_weight == capacity:
        room["state"] = 0
        room["completeWorkTime"] = -1
    room["capacity"] = capacity
    return None


def downgrade_payback(player_data, room_id, slot_id, phases, target_level, level):
    paid_dorms = player_data.extra_save.save_obj.get(PAID_DORMITORY_CONSTRUCTION, {})
    first_phase = target_level
    if target_level == 0 and room_id == "DORMITORY" and not paid_dorms.get(slot_id):
        # Existing level-one dorms were placed as part of cleaning, before a build charge.
        first_phase = 1
    amounts = Counter()
    for phase_index in range(first_phase, level):
        for _, item in phases[phase_index]["buildCost"]["items"]:
            amounts[item["id"], item["type"]] += item["count"]
    payback = [
        {"id": item_id, "type": item_type, "count": count}
        for (item_id, item_type), count in amounts.items()
    ]
    for item in payback:
        grant_battle_item(player_data, item)
    if target_level == 0 and room_id == "DORMITORY":
        paid_dorms.pop(slot_id, None)
    return payback


def remove_opening_room(building, room_id, slot_id):
    rooms = building["rooms"]
    del rooms[room_id][slot_id]
    building["roomSlots"][slot_id] = {
        "state": 0, "level": 0, "roomId": "NONE", "charInstIds": [], "completeConstructTime": -1,
    }
    reconcile_opening_furniture_use(building)


def degrade_opening_room(player_data, slot_id, target_level, timestamp):
    if not opening_building_available(player_data):
        return building_error("The base is locked", "building_locked")
    building = player_data["building"]
    slots = building["roomSlots"]
    if slot_id not in slots:
        return building_error("Room is unavailable", "building_room_unavailable")
    slot = slots[slot_id]
    if slot["state"] == 0 and target_level == 0:
        return {"payback": []}
    if slot["state"] != 2:
        return building_error("Room is unavailable", "building_room_unavailable")
    room_id = slot["roomId"]
    config = const_json_loader[BUILDING_DATA]
    definitions = config["rooms"]
    definition = definitions[room_id]
    phases = definition["phases"]
    level = slot["level"]
    if not definition["canLevelDown"]:
        return building_error("Room cannot be downgraded", "building_room_downgrade_unavailable")
    if target_level == level:
        return {"payback": []}
    if not 0 <= target_level < level:
        return building_error("Invalid downgrade level", "building_downgrade_invalid")

    upgrades = player_data.extra_save.save_obj.get(ROOM_UPGRADES, {})
    old_power = phases[level - 1]["electricity"]
    new_power = phases[target_level - 1]["electricity"] if target_level else 0
    if new_power < old_power:
        remaining_power = 0
        for key, candidate in slots:
            current = candidate["level"]
            if key == slot_id or current == 0:
                continue
            candidate_phases = definitions[candidate["roomId"]]["phases"]
            planned = upgrades.get(key, current)
            # Reserve pending demand without relying on power a generator has yet to add.
            remaining_power += min(
                candidate_phases[current - 1]["electricity"],
                candidate_phases[planned - 1]["electricity"],
            )
        if remaining_power + new_power < 0:
            return building_error("Not enough power", "building_power_insufficient")
    if downgrade_breaks_upgrade(slots, upgrades, config, slot_id, target_level):
        return building_error("This room supports an upgrade", "building_prerequisite_missing")

    room = building["rooms"][room_id][slot_id]
    if room_id == "POWER":
        sync_opening_power(player_data, timestamp)
    elif room_id == "MANUFACTURE":
        error = prepare_factory_downgrade(player_data, room, level, target_level, timestamp, config)
        if error:
            return error
    elif room_id == "TRADING":
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
        if target_level == 0 and len(room["stock"]):
            return building_error("Deliver or delete the stock first", "building_room_output_pending")

    sync_opening_trust(player_data, timestamp)
    chars = building["chars"]
    for _, char_id in slot["charInstIds"]:
        key = str(char_id)
        if char_id != -1 and key in chars and chars[key]["roomSlotId"] == slot_id:
            chars[key]["roomSlotId"] = ""
            chars[key]["index"] = -1
    payback = downgrade_payback(player_data, room_id, slot_id, phases, target_level, level)
    if target_level == 0:
        remove_opening_room(building, room_id, slot_id)
        if room_id == "POWER":
            sync_opening_power(player_data, timestamp)
        return {"payback": payback}

    capacity = phases[target_level - 1]["maxStationedNum"]
    slot["level"] = target_level
    slot["charInstIds"] = [-1] * capacity
    if "presetQueue" in room:
        room["presetQueue"] = [queue[:capacity] for queue in room["presetQueue"].copy()]
    if room_id == "POWER":
        sync_opening_power(player_data, timestamp)
    elif room_id == "MANUFACTURE":
        update_opening_factory(player_data, slot, room, timestamp)
    elif room_id == "TRADING":
        if target_level < config["tradingStrategyUnlockLevel"]:
            room["strategy"] = "O_GOLD"
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "DORMITORY":
        room["lockQueue"] = [0] * capacity
        refresh_opening_room_comfort(building, slot_id)
    elif room_id == "PRIVATE":
        refresh_opening_room_comfort(building, slot_id)
    return {"payback": payback}
