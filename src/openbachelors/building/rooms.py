from math import ceil

from ..const.filepath import BUILDING_DATA, TMPL_JSON
from ..util.const_json_loader import const_json_loader
from .efficiency import base_multiplier
from ..medals.building import record_opening_manufacture_medals, refresh_opening_building_medals
from ..push_message import message, push, toast
from ..user.guide import is_opening_feature_unlocked
from ..mission.missions import ITEM_TABLE, grant_mission_reward, refresh_opening_missions
from .assistant_report import record_production
from .manufacture import factory_morale_display, factory_staff_bonus, power_skill_speeds, power_staff_bonus
from ..quest.stage import has_cleared_opening_stage, refresh_player_opening_ap
from .workforce import MAX_MORALE
from ..special_operator.missions import record_sanity


EARLY_ROOMS = {
    "POWER", "MANUFACTURE", "TRADING", "DORMITORY", "WORKSHOP",
    "MEETING", "HIRE", "TRAINING", "PRIVATE", "RECYCLE",
}
AUTO_ROOMS = {"ELEVATOR": "ELEVATOR", "CORRIDOR": "CORRIDOR", "CUSTOM": "DORMITORY"}
PAID_DORMITORY_CONSTRUCTION = "opening_paid_dormitory_construction"
DORM_STARTER_GRANTED = "opening_dorm_starter_furniture_granted"
DORM_STARTER_SLOTS = "opening_dorm_starter_granted_slots"


def building_available(player_data):
    return is_opening_feature_unlocked(player_data, "building")


def building_error(message, code=None):
    response = {"result": 1, "error": message, "alert": []}
    if code is not None:
        response["errorCode"] = code
    return response


def inventory_count(inventory, item_id):
    return inventory[item_id] if item_id in inventory else 0


def grant_building_tutorial_kit(player_data):
    extra = player_data.extra_save.save_obj
    if extra.get("building_tutorial_kit"):
        return
    # Match LA's one-time local tutorial stock so the first rooms can be built.
    inventory = player_data["inventory"]
    for item_id, amount in (("3131", 10), ("3132", 10), ("3133", 5), ("3003", 20)):
        if inventory_count(inventory, item_id) < amount:
            inventory[item_id] = amount
    extra["building_tutorial_kit"] = True


def refresh_building_labor(labor, timestamp):
    if labor["value"] >= labor["maxValue"] or timestamp <= labor["lastUpdateTime"]:
        return
    interval = const_json_loader[BUILDING_DATA]["laborRecoverTime"]
    elapsed = timestamp - labor["lastUpdateTime"]
    progress = round(labor["processPoint"] + elapsed * (1 + labor["buffSpeed"]), 6)
    gained, remainder = divmod(progress, interval)
    value = min(labor["maxValue"], labor["value"] + int(gained))
    if value != labor["value"]:
        labor["value"] = value
    labor["lastUpdateTime"] = timestamp
    labor["processPoint"] = 0 if value == labor["maxValue"] else remainder


def sync_opening_control(player_data, context):
    """Writes the morale rates the control center panel shows."""
    from .buffs.base import room_result

    config = const_json_loader[BUILDING_DATA]
    slot_id = config["controlSlotId"]
    rooms = player_data["building"]["rooms"]
    if "CONTROL" not in rooms or slot_id not in rooms["CONTROL"]:
        return
    room = rooms["CONTROL"][slot_id]
    # During an upgrade the context has neither the room nor its staff, so nothing but the base rate stays.
    working = sum(staff.working for staff in context.staff if staff.slot_id == slot_id)
    discount = working * config["controlData"]["basicCostBuff"]
    saved = room.copy()  # reading through the record would add empty entries to the delta
    if saved["buff"]["global"]["apCost"] != discount:
        room["buff"]["global"]["apCost"] = discount
    cost = config["rooms"]["CONTROL"]["phases"][player_data["building"]["roomSlots"][slot_id]["level"] - 1]["manpowerCost"]
    # 〔本地近似〕 CONTROL.apCost is the room-wide rate, the sum the morale panels of other rooms show.
    rate = room_result(context, slot_id).room_morale - max(0, cost + discount)
    rate = round(rate * base_multiplier(player_data))
    if saved["apCost"] != rate:
        room["apCost"] = rate


def sync_opening_power(player_data, timestamp):
    """Syncs the drones, and the control center's morale panel with the same base reading."""
    from .buffs.base import base_skill_context

    building = player_data["building"]
    labor = building["status"]["labor"]
    refresh_building_labor(labor, timestamp)
    context = base_skill_context(player_data, timestamp)
    sync_opening_control(player_data, context)
    rooms = building["rooms"]
    total = 0
    if "POWER" in rooms:
        slots = building["roomSlots"]
        skill_speeds = power_skill_speeds(context, labor["maxValue"])
        for slot_id, room in rooms["POWER"]:
            speed = round(power_staff_bonus(player_data, slots[slot_id]) + skill_speeds.get(slot_id, 0), 4)
            if room["buff"]["laborSpeed"] != speed:
                room["buff"]["laborSpeed"] = speed
            total += speed
    total = round(total, 4)
    multiplier = base_multiplier(player_data)
    if multiplier != 1:
        total = (1 + total) * multiplier - 1
    if labor["buffSpeed"] != total:
        labor["buffSpeed"] = total
    return labor


def pay_room_cost(player_data, items, drones, timestamp, extra_capacity=0):
    labor = sync_opening_power(player_data, timestamp)
    if labor["value"] < drones:
        return building_error("Not enough drones", "building_drones_insufficient")
    inventory = player_data["inventory"]
    for _, item in items:
        if inventory_count(inventory, item["id"]) < item["count"]:
            return building_error("Not enough building materials", "building_materials_insufficient")
    for _, item in items:
        inventory[item["id"]] -= item["count"]
    if drones and labor["value"] == labor["maxValue"]:
        labor["lastUpdateTime"] = timestamp
        labor["processPoint"] = 0
    if extra_capacity:
        labor["maxValue"] += extra_capacity
    if drones or extra_capacity:
        labor["value"] += extra_capacity - drones
    return None


def buy_opening_labor(player_data, cost_ap, timestamp):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    config = const_json_loader[BUILDING_DATA]
    control = player_data["building"]["roomSlots"][config["controlSlotId"]]
    if control["level"] < config["apToLaborUnlockLevel"]:
        return building_error("Rapid drone charging is locked", "building_labor_buy_locked")
    labor = sync_opening_power(player_data, timestamp)
    units = cost_ap * config["apToLaborRatio"]
    if cost_ap <= 0 or units > labor["maxValue"] - labor["value"]:
        error = building_error("Not enough space for charged drones", "building_labor_capacity")
        return toast("无人机数量已更新，本次未消耗理智，请重新选择充能数量。", **error)
    status = refresh_player_opening_ap(player_data, timestamp)
    ap = status["ap"]
    if cost_ap > ap:
        return building_error("Not enough sanity", "building_labor_sanity_insufficient")
    status["ap"] = ap - cost_ap
    record_sanity(player_data, cost_ap)
    if ap >= status["maxAp"] > status["ap"]:
        status["lastApAddTime"] = timestamp
    labor["value"] += units
    if labor["value"] == labor["maxValue"]:
        labor["processPoint"] = 0
    return {}


def ensure_opening_furniture_stock(furniture, item_id, minimum):
    if item_id not in furniture:
        furniture[item_id] = {"count": minimum, "inUse": 0}
    elif furniture[item_id]["count"] < minimum:
        furniture[item_id]["count"] = minimum
    else:
        return False
    return True


def furniture_room(furniture, item_id):
    """Copies of a piece the player can still take under its isOnly cap; None when uncapped."""
    definitions = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    cap = definitions[item_id]["isOnly"] if item_id in definitions else -1
    if cap <= 0:
        return None
    return max(0, cap - (furniture[item_id]["count"] if item_id in furniture else 0))


def add_opening_furniture(furniture, item_id, count):
    """Add copies of a piece without passing its isOnly cap (-1 is unlimited); return how many were added."""
    room = furniture_room(furniture, item_id)
    added = count if room is None else min(count, room)
    if added > 0:
        if item_id in furniture:
            furniture[item_id]["count"] += added
        else:
            furniture[item_id] = {"count": added, "inUse": 0}
    return added


def grant_opening_meeting_furniture(building):
    custom = const_json_loader[BUILDING_DATA]["customData"]
    furniture = building["furniture"]
    for _, item_id in custom["themes"]["furniM_set_basicRoom"]["furnitures"]:
        ensure_opening_furniture_stock(furniture, item_id, custom["furnitures"][item_id]["quantity"])


def unlock_opening_music(building, music_id):
    state = building["music"]["state"]
    if music_id not in state:
        state[music_id] = {"progress": None, "unlock": True}
    elif not state[music_id]["unlock"]:
        state[music_id]["unlock"] = True


def _background_music_ids(backgrounds):
    for music_id, row in const_json_loader[BUILDING_DATA]["musicData"]["musicDatas"]:
        if row["unlockType"] == "MainBG" and row["unlockParams"][0] in backgrounds:
            yield music_id


def unlock_background_music(player_data, backgrounds=None):
    if backgrounds is None:
        from ..user.profile_cosmetics import _record_is_owned

        backgrounds = {key for key, row in player_data["background"]["bgs"] if _record_is_owned("HOME_BACKGROUND", row)}
    for music_id in _background_music_ids(backgrounds):
        unlock_opening_music(player_data["building"], music_id)


def push_background_music(player_data, response, backgrounds):
    modified = player_data.sav_pending_delta_json.modified_dict
    changes = modified.get("building", {}).get("music", {}).get("state", {})
    unlocked = [key for key in _background_music_ids(backgrounds) if changes.get(key, {}).get("unlock")]
    if unlocked:
        push(response, message("buildingUnlockMusic", {"musicIdList": unlocked}))


def dormitory_starter_furniture_ids():
    """The 初始配套 set (furni_set_warehouse) listed in defaultFurnitures for the dormitory prefab."""
    data = const_json_loader[BUILDING_DATA]
    custom = data["customData"]
    room = data["rooms"]["DORMITORY"]
    prefab = room["defaultPrefabId"] if "defaultPrefabId" in room else None
    defaults = custom["defaultFurnitures"] if "defaultFurnitures" in custom else {}
    if prefab not in defaults:
        return []
    themes = custom["themes"]
    members = (
        {item_id for _, item_id in themes["furni_set_warehouse"]["furnitures"]}
        if "furni_set_warehouse" in themes else None
    )
    furnitures = custom["furnitures"]
    return [
        row["furnitureId"] for _, row in defaults[prefab]
        if row["furnitureId"] in furnitures and furnitures[row["furnitureId"]]["quantity"] > 0
        and (members is None or row["furnitureId"] in members)
    ]


def grant_opening_dormitory_furniture(building):
    furnitures = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    changed = False
    for item_id in dormitory_starter_furniture_ids():
        changed |= ensure_opening_furniture_stock(building["furniture"], item_id, furnitures[item_id]["quantity"])
    return changed


def dorm_starter_granted_slots(player_data):
    """Slots that already received their starter set; a profile-wide marker covers every dorm built now."""
    extra = player_data.extra_save.save_obj
    if DORM_STARTER_SLOTS not in extra:
        granted = {}
        if extra.get(DORM_STARTER_GRANTED):
            granted = {
                slot_id: True for slot_id, slot in player_data["building"]["roomSlots"]
                if slot["roomId"] == "DORMITORY" and slot["state"] == 2
            }
        extra.pop(DORM_STARTER_GRANTED, None)
        extra[DORM_STARTER_SLOTS] = granted
    return extra[DORM_STARTER_SLOTS]


def grant_dorm_starter_once(player_data, slot_id):
    """Give a dormitory slot its starter set the first time it is built; return whether it was marked."""
    granted = dorm_starter_granted_slots(player_data)
    if slot_id in granted:
        return False
    granted[slot_id] = True
    grant_opening_dormitory_furniture(player_data["building"])
    return True


def repair_dorm_starter_furniture(player_data, timestamp):
    built = [
        slot_id for slot_id, slot in player_data["building"]["roomSlots"]
        if slot["roomId"] == "DORMITORY" and slot["state"] == 2
    ]
    return any([grant_dorm_starter_once(player_data, slot_id) for slot_id in built])


def repair_collection_inventory(player_data, timestamp):
    """Turn collection ids an old claim left in inventory into their furniture."""
    inventory = player_data["inventory"]
    collections = const_json_loader[ITEM_TABLE]["uniCollectionInfo"]
    stale = [
        item_id for item_id, count in inventory
        if item_id in collections and type(count) is int and count > 0
    ]
    for item_id in stale:
        grant_mission_reward(player_data, {"type": "UNI_COLLECTION", "id": item_id, "count": 1}, [])
        del inventory[item_id]
    return bool(stale)


def get_room_initial_data(room_id, timestamp, *, multiplier=1):
    if room_id == "RECYCLE":
        config = const_json_loader[BUILDING_DATA]
        constants = config["recycleRoomConsts"]
        points = constants["recycleTimeRequirement"]
        return {
            "buff": {"speed": 0, "boostSpeed": 0},
            "state": 1,
            "lastUpdateTime": timestamp,
            "completeWorkTime": timestamp + ceil(points / multiplier),
            "productList": [],
            "capacity": constants["recycleBaseCapacity"],
            "curPoint": 0,
            "totalPoint": points,
            "boostRemainTime": 0,
            "speed": multiplier,
            "poolId": next(iter(config["recycleRoomOutputPoolDatas"]))[0],
            "display": {"base": round((multiplier - 1) * 100), "buff": 0},
            "presetQueue": [],
        }
    templates = const_json_loader[TMPL_JSON]["building"]["rooms"]
    if room_id not in templates:
        return {}
    _, template = next(iter(templates[room_id]))
    room = template.copy()
    if "lastUpdateTime" in room:
        room["lastUpdateTime"] = timestamp
    if room_id in {"DORMITORY", "PRIVATE"}:
        room["comfort"] = 0
    if room_id == "MANUFACTURE":
        room.update(
            formulaId="1",
            state=0,
            capacity=const_json_loader[BUILDING_DATA]["manufactData"]["phases"][0][
                "outputCapacity"
            ],
        )
        room["buff"]["speed"] = 0
    if room_id == "TRADING":
        room["state"] = 0
        room["stockLimit"] = const_json_loader[BUILDING_DATA]["tradingData"]["phases"][
            0
        ]["orderLimit"]
    if room_id == "HIRE":
        room["refreshCount"] = 0
    if room_id == "MEETING":
        room["infoShare"] = {"ts": 0, "reward": 0}
        room["messageLeave"]["lastVisitTs"] = 0
    return room


def set_built_opening_room(building, slot_id, room_id, phase, timestamp, *, multiplier=1):
    slots = building["roomSlots"]
    slots[slot_id] = {
        "state": 2,
        "level": 1,
        "roomId": room_id,
        "charInstIds": [-1] * phase["maxStationedNum"],
        "completeConstructTime": -1,
    }
    rooms = building["rooms"]
    if room_id not in rooms:
        rooms[room_id] = {}
    rooms[room_id][slot_id] = get_room_initial_data(room_id, timestamp, multiplier=multiplier)
    if room_id == "MEETING":
        grant_opening_meeting_furniture(building)


def resync_opening_room(player_data, slot_id, material_ids, timestamp):
    building = player_data["building"]
    slots = building["roomSlots"]
    slot = slots[slot_id].copy()
    slots[slot_id] = slot
    rooms = building["rooms"]
    room_id = slot["roomId"]
    if room_id in rooms and slot_id in rooms[room_id]:
        rooms[room_id][slot_id] = rooms[room_id][slot_id].copy()
    status = building["status"]
    labor = status["labor"].copy()
    refresh_building_labor(labor, timestamp)
    status["labor"] = labor
    inventory = player_data["inventory"]
    for item_id in sorted(set(material_ids)):
        if item_id in inventory:
            inventory[item_id] = inventory[item_id]


def clean_opening_room(player_data, slot_id, timestamp):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    building = player_data["building"]
    slots = building["roomSlots"]
    config = const_json_loader[BUILDING_DATA]
    layout = config["layouts"]["v0"]
    layouts = layout["slots"]
    if slot_id not in layouts:
        return building_error("Room slot cannot be cleaned", "building_slot_invalid")

    slot = layouts[slot_id]
    storey_id = slot["storeyId"]
    control_level = slots[config["controlSlotId"]]["level"]
    if storey_id and control_level < layout["storeys"][storey_id]["unlockControlLevel"]:
        return building_error("Room floor is locked", "building_floor_locked")
    cost_id = slot["cleanCostId"]
    costs = layout["cleanCosts"][cost_id]["number"]
    if slot_id in slots:
        material_ids = (item["id"] for _, cost in costs for _, item in cost["items"])
        resync_opening_room(player_data, slot_id, material_ids, timestamp)
        return {"result": 0}
    # The client prices the next slot from the number already cleared in its cost group.
    cleared_count = sum(
        other_id in slots for other_id, definition in layouts if definition["cleanCostId"] == cost_id
    )
    items = costs[str(cleared_count)]["items"]
    error = pay_room_cost(
        player_data, items, slot["costLabor"], timestamp, slot["provideLabor"]
    )
    if error:
        return error
    room_id = AUTO_ROOMS.get(slot["category"])
    if room_id:
        phase = config["rooms"][room_id]["phases"][0]
        set_built_opening_room(building, slot_id, room_id, phase, timestamp)
        if room_id == "DORMITORY":
            grant_dorm_starter_once(player_data, slot_id)
    else:
        slots[slot_id] = {
            "state": 0,
            "level": 0,
            "roomId": "NONE",
            "charInstIds": [],
            "completeConstructTime": -1,
        }
    return {"result": 0}


def build_opening_room(player_data, slot_id, room_id, timestamp):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    building = player_data["building"]
    slots = building["roomSlots"]
    if slot_id not in slots:
        return building_error("Clean the room slot first", "building_slot_not_cleaned")
    if room_id not in EARLY_ROOMS:
        return building_error("Room type is unavailable", "building_room_unavailable")
    config = const_json_loader[BUILDING_DATA]
    room = config["rooms"][room_id]
    layout = config["layouts"]["v0"]["slots"][slot_id]
    if layout["category"] != room["category"]:
        return building_error("Room type does not fit this slot", "building_room_mismatch")
    slot = slots[slot_id]
    phase = room["phases"][0]
    cost = phase["buildCost"]
    if slot["state"] == 2 and slot["roomId"] == room_id:
        material_ids = (item["id"] for _, item in cost["items"])
        resync_opening_room(player_data, slot_id, material_ids, timestamp)
        return {"result": 0, "alert": []}
    if slot["state"] != 0:
        return building_error("Room slot is already occupied", "building_slot_occupied")
    count = sum(slot["roomId"] == room_id for _, slot in slots)
    if count >= room["maxCount"]:
        return building_error("Room limit reached", "building_room_limit")

    conditions = config["roomUnlockConds"][phase["unlockCondId"]]["number"]
    condition = conditions[str(count + 1)]
    completed = [slot for _, slot in slots if slot["state"] == 2]
    if sum(
        slot["roomId"] == condition["type"] and slot["level"] >= condition["level"]
        for slot in completed
    ) < condition["count"]:
        return building_error("Build the prerequisite room first", "building_prerequisite_missing")
    available_power = sum(
        config["rooms"][slot["roomId"]]["phases"][slot["level"] - 1]["electricity"]
        for slot in completed
    )
    if available_power + phase["electricity"] < 0:
        return building_error("Not enough power", "building_power_insufficient")

    error = pay_room_cost(player_data, cost["items"], cost["labor"], timestamp)
    if error:
        return error
    set_built_opening_room(building, slot_id, room_id, phase, timestamp, multiplier=base_multiplier(player_data))
    if room_id == "DORMITORY":
        grant_dorm_starter_once(player_data, slot_id)
        player_data.extra_save.save_obj.setdefault(PAID_DORMITORY_CONSTRUCTION, {})[slot_id] = True
    return {"result": 0, "alert": []}


def building_room_staff_capacity(slot):
    phases = const_json_loader[BUILDING_DATA]["rooms"][slot["roomId"]]["phases"]
    return phases[slot["level"] - 1]["maxStationedNum"]


def validate_building_room_staff(player_data, slot_id, char_num_ids):
    if player_data.is_opening and not building_available(player_data):
        return "The base is locked"
    building = player_data["building"]
    slots = building["roomSlots"]
    if slot_id not in slots or slots[slot_id]["state"] != 2:
        return "Room is unavailable"
    max_chars = building_room_staff_capacity(slots[slot_id])
    workers = [str(char_num_id) for char_num_id in char_num_ids if char_num_id != -1]
    if len(workers) > max_chars or len(workers) != len(set(workers)):
        return "Too many operators for this room"
    if any(inst_id not in building["chars"] for inst_id in workers):
        return "Operator is not owned"
    return None


def get_room_preset_queues(player_data, slot_id):
    if player_data.is_opening and not building_available(player_data):
        return None, [], 0
    building = player_data["building"]
    slots = building["roomSlots"]
    if slot_id not in slots or slots[slot_id]["state"] != 2:
        return None, [], 0
    room_id = slots[slot_id]["roomId"]
    preset_config = const_json_loader[BUILDING_DATA]["slotPrequeDatas"]
    if room_id not in preset_config or not preset_config[room_id]["isPreque"]:
        return None, [], 0
    rooms = building["rooms"]
    if room_id not in rooms or slot_id not in rooms[room_id]:
        return None, [], 0
    room = rooms[room_id][slot_id]
    queues = room["presetQueue"].copy() if "presetQueue" in room else []
    return room, queues, preset_config[room_id]["prequeNum"]


def normalize_building_preset_queue(slot, queue):
    capacity = building_room_staff_capacity(slot)
    if any(char_id != -1 for char_id in queue[capacity:]):
        return None
    seats = queue[:capacity]
    return seats + [-1] * (capacity - len(seats))


def validate_building_preset_use(player_data, slot_id, queue):
    building = player_data["building"]
    slots = building["roomSlots"]
    workers = (building["chars"][str(char_id)] for char_id in queue if char_id != -1)
    for worker in workers:
        source_id = worker["roomSlotId"]
        if not source_id or source_id == slot_id:
            continue
        if slots[source_id]["roomId"] != "DORMITORY":
            return "Operator is working in another room"
        dorm = building["rooms"]["DORMITORY"][source_id]
        index = worker["index"]
        if "lockQueue" in dorm:
            locks = dorm["lockQueue"]
            if 0 <= index < len(locks) and locks[index]:
                return "Operator is locked in a dormitory"
    return None


def plan_workforce_rotation(player_data):
    building = player_data["building"]
    slots = building["roomSlots"]
    chars = building["chars"]
    config = const_json_loader[BUILDING_DATA]
    preset_types = config["slotPrequeDatas"]
    layout = config["layouts"]["v0"]["slots"]
    threshold = config["tiredApThreshold"]
    work_slots = [
        (slot_id, slot) for slot_id, slot in slots
        if slot["roomId"] in preset_types and preset_types[slot["roomId"]]["isPreque"]
    ]
    work_slots.sort(key=lambda pair: (
        preset_types[pair[1]["roomId"]]["typeSortId"],
        layout[pair[0]]["offset"]["row"], layout[pair[0]]["offset"]["col"],
    ))
    selected = {}
    reserved = set()
    for slot_id, slot in work_slots:
        current = {char_id for char_id in slot["charInstIds"].copy() if char_id != -1}
        if current and all(chars[str(char_id)]["ap"] > threshold for char_id in current):
            continue
        _, queues, _ = get_room_preset_queues(player_data, slot_id)
        best = None
        best_morale = -1
        for stored in queues:
            queue = normalize_building_preset_queue(slot, stored)
            if queue is None:
                continue
            workers = {char_id for char_id in queue if char_id != -1}
            if not workers or workers == current or workers & reserved:
                continue
            if validate_building_room_staff(player_data, slot_id, queue):
                continue
            morale = [chars[str(char_id)]["ap"] for char_id in workers]
            if min(morale) <= threshold or validate_building_preset_use(player_data, slot_id, queue):
                continue
            team_morale = sum(morale) / len(morale)
            if team_morale > best_morale:
                best = queue
                best_morale = team_morale
        if best is not None:
            selected[slot_id] = best
            reserved.update(char_id for char_id in best if char_id != -1)
    return selected


def plan_dorm_rest(player_data):
    building = player_data["building"]
    rooms = building["rooms"]
    if "DORMITORY" not in rooms:
        return {}
    chars = building["chars"]
    candidates = iter(sorted(
        (char["ap"], int(char_id)) for char_id, char in chars
        if not char["roomSlotId"] and char["ap"] < MAX_MORALE
    ))
    slots = building["roomSlots"]
    layout = const_json_loader[BUILDING_DATA]["layouts"]["v0"]["slots"]
    dorms = sorted(rooms["DORMITORY"], key=lambda pair: (
        -pair[1]["comfort"], layout[pair[0]]["offset"]["row"], layout[pair[0]]["offset"]["col"],
    ))
    selected = {}
    for slot_id, dorm in dorms:
        slot = slots[slot_id]
        if slot["state"] != 2:
            continue
        staffing = normalize_building_preset_queue(slot, slot["charInstIds"].copy())
        if staffing is None:
            continue
        locks = dorm["lockQueue"].copy() if "lockQueue" in dorm else []
        for index, char_id in enumerate(staffing):
            if index < len(locks) and locks[index]:
                continue
            if char_id != -1 and chars[str(char_id)]["ap"] < MAX_MORALE:
                continue
            next_worker = next(candidates, None)
            if next_worker is None:
                return selected
            staffing[index] = next_worker[1]
            selected[slot_id] = staffing
    return selected


def edit_dorm_locks(player_data, lock_positions):
    building = player_data["building"]
    rooms = building["rooms"]
    slots = building["roomSlots"]
    updates = {}
    for slot_id, locks in lock_positions.items():
        if "DORMITORY" not in rooms or slot_id not in rooms["DORMITORY"] or slots[slot_id]["state"] != 2:
            return building_error("Dormitory is unavailable", "building_dorm_unavailable")
        capacity = building_room_staff_capacity(slots[slot_id])
        if len(locks) != capacity or any(lock not in (0, 1) for lock in locks):
            return building_error("Dormitory lock positions are invalid", "building_dorm_lock_invalid")
        updates[slot_id] = [int(lock) for lock in locks]
    for slot_id, locks in updates.items():
        rooms["DORMITORY"][slot_id]["lockQueue"] = locks
    return {}


def factory_queue_space(room, formula):
    slots = room["capacity"] // formula["weight"] - room["outputSolutionCnt"]
    return max(0, min(room["remainSolutionCnt"], slots))


def factory_progress(room):
    # A legacy normalized processPoint never exceeds its raw saveTime.
    return max(room["saveTime"], room["processPoint"])


def factory_speed(room, level):
    phase = const_json_loader[BUILDING_DATA]["manufactData"]["phases"][level - 1]
    bonus = room["buff"]["speed"]
    return phase["speed"] + (bonus if bonus > -1 else 0)


def publish_factory_timer(room, level, duration, timestamp, points):
    if room["saveTime"] != int(points):
        room["saveTime"] = int(points)
    if room["processPoint"] != points:
        room["processPoint"] = points
    deadline = timestamp + ceil((duration - points) / factory_speed(room, level)) if room["state"] else -1
    if room["completeWorkTime"] != deadline:
        room["completeWorkTime"] = deadline


def advance_opening_factory(player_data, room, level, timestamp, extra_points=0):
    if room["state"] != 1 or (timestamp <= room["lastUpdateTime"] and not extra_points):
        return
    config = const_json_loader[BUILDING_DATA]
    formulas = config["manufactFormulas"]
    if not room["formulaId"]:
        return
    formula = formulas[room["formulaId"]]
    duration = formula["costPoint"]
    last_update = room["lastUpdateTime"]
    timestamp = max(timestamp, last_update)
    speed = factory_speed(room, level)
    starting_points = factory_progress(room)
    progress = round(starting_points + (timestamp - last_update) * speed + extra_points, 6)
    target = factory_queue_space(room, formula)
    produced = min(int(progress // duration), target)
    record_production(player_data, formula, last_update, timestamp, starting_points, speed, produced, produced == target)
    room["lastUpdateTime"] = timestamp
    if produced:
        room["remainSolutionCnt"] -= produced
        room["outputSolutionCnt"] += produced
    if produced == target:
        room["state"] = 0
    if room["state"]:
        points = progress - produced * duration
    else:
        points = starting_points if target == 0 and room["remainSolutionCnt"] else 0
    publish_factory_timer(room, level, duration, timestamp, points)
    if produced == target and not extra_points:
        needed = max(0, target * duration - starting_points)
        return min(timestamp, last_update + ceil(needed / speed))


def update_opening_factory(player_data, slot, room, timestamp):
    level = slot["level"]
    stopped_at = advance_opening_factory(player_data, room, level, timestamp)
    config = const_json_loader[BUILDING_DATA]
    formula = config["manufactFormulas"][room["formulaId"]] if room["formulaId"] else None
    formula_type = formula["formulaType"] if formula else None
    speed, limit = factory_staff_bonus(player_data, slot, formula_type, timestamp)
    phase = config["manufactData"]["phases"][level - 1]
    multiplier = base_multiplier(player_data)
    if multiplier != 1:
        base_speed = phase["speed"]
        speed = (base_speed + (speed if speed > -1 else 0)) * multiplier - base_speed
    capacity = max(1, phase["outputCapacity"] + limit)
    capacity_bonus = capacity - phase["outputCapacity"]
    if room["buff"]["speed"] != speed:
        room["buff"]["speed"] = speed
    if room["buff"]["capacity"] != capacity_bonus:
        room["buff"]["capacity"] = capacity_bonus
    if room["capacity"] != capacity:
        room["capacity"] = capacity
    running = int(slot["state"] == 2 and formula is not None and factory_queue_space(room, formula) > 0)
    if running != room["state"]:
        room["state"] = running
        room["lastUpdateTime"] = max(timestamp, room["lastUpdateTime"])
    if slot["state"] == 2:
        display = factory_morale_display(player_data, slot, formula_type, room["state"] == 1, multiplier, timestamp)
        for key, value in display.items():
            if room["display"][key] != value:
                room["display"][key] = value
    duration = formula["costPoint"] if formula else 1
    publish_factory_timer(room, level, duration, room["lastUpdateTime"], factory_progress(room))
    return stopped_at


def sync_opening_factories(player_data, timestamp, slot_ids=None):
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "MANUFACTURE" not in rooms:
        return stopped
    slots = building["roomSlots"]
    for slot_id, room in rooms["MANUFACTURE"]:
        if slots[slot_id]["state"] == 2 and (slot_ids is None or slot_id in slot_ids):
            stopped_at = update_opening_factory(player_data, slots[slot_id], room, timestamp)
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def formula_available(player_data, formula):
    slots = player_data["building"]["roomSlots"]
    return all(
        sum(
            slot["state"] == 2
            and slot["roomId"] == requirement["roomId"]
            and slot["level"] >= requirement["roomLevel"]
            for _, slot in slots
        ) >= requirement["roomCount"]
        for _, requirement in formula["requireRooms"]
    ) and all(
        has_cleared_opening_stage(player_data, condition["stageId"], condition["rank"])
        for _, condition in formula["requireStages"]
    )


def sync_opening_building(player_data, timestamp):
    from .clock import sync_opening_base_clock

    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    grant_building_tutorial_kit(player_data)
    building = player_data["building"]
    if any(slot["roomId"] == "MEETING" and slot["level"] > 0 for _, slot in building["roomSlots"]):
        grant_opening_meeting_furniture(building)
    repair_dorm_starter_furniture(player_data, timestamp)
    repair_collection_inventory(player_data, timestamp)
    sync_opening_base_clock(player_data, timestamp)
    refresh_opening_building_medals(player_data, timestamp)
    return {"ts": timestamp}


def change_opening_manufacture(player_data, slot_id, formula_id, count, timestamp):
    if not building_available(player_data):
        return {"change": False, "error": "The base is locked"}
    building = player_data["building"]
    rooms = building["rooms"]
    if "MANUFACTURE" not in rooms or slot_id not in rooms["MANUFACTURE"]:
        return {"change": False, "error": "Manufacturing room is unavailable"}
    slot = building["roomSlots"][slot_id]
    formulas = const_json_loader[BUILDING_DATA]["manufactFormulas"]
    if slot["state"] != 2 or formula_id not in formulas:
        return {"change": False, "error": "Formula is unavailable"}
    formula = formulas[formula_id]
    if not formula_available(player_data, formula) or any(
        requirement["roomId"] == "MANUFACTURE" and requirement["roomLevel"] > slot["level"]
        for _, requirement in formula["requireRooms"]
    ):
        return {"change": False, "error": "Formula is unavailable"}
    room = rooms["MANUFACTURE"][slot_id]
    update_opening_factory(player_data, slot, room, timestamp)
    if room["formulaId"] != formula_id and room["outputSolutionCnt"]:
        return {"change": False, "error": "Collect the current output first"}

    count = count if count > 0 else (1 if formula["costs"] else room["capacity"])
    inventory = player_data["inventory"]
    costs = {}
    if room["formulaId"]:
        old_formula = formulas[room["formulaId"]]
        for _, item in old_formula["costs"]:
            costs[item["id"]] = -item["count"] * room["remainSolutionCnt"]
    for _, item in formula["costs"]:
        costs[item["id"]] = costs.get(item["id"], 0) + item["count"] * count
    if any(inventory_count(inventory, item_id) < cost for item_id, cost in costs.items()):
        return {"change": False, "error": "Not enough production materials"}
    for item_id, cost in costs.items():
        if cost:
            inventory[item_id] = inventory_count(inventory, item_id) - cost

    if room["formulaId"] != formula_id:
        room["formulaId"] = formula_id
        room["saveTime"] = 0
        room["processPoint"] = 0
    room["remainSolutionCnt"] = count
    update_opening_factory(player_data, slot, room, timestamp)
    return {"change": True}


def settle_opening_manufacture(player_data, slot_ids, timestamp, *, supplement=0):
    response = {"supplement": 0}
    if not building_available(player_data):
        return building_error("The base is locked")
    building = player_data["building"]
    rooms = building["rooms"]
    if "MANUFACTURE" not in rooms:
        return response
    inventory = player_data["inventory"]
    config = const_json_loader[BUILDING_DATA]
    formulas = config["manufactFormulas"]
    events = {}
    settled_runs = 0
    for slot_id, room in rooms["MANUFACTURE"]:
        if slot_ids and slot_id not in slot_ids:
            continue
        slot = building["roomSlots"][slot_id]
        if slot["state"] != 2:
            continue
        update_opening_factory(player_data, slot, room, timestamp)
        output = room["outputSolutionCnt"]
        if output:
            formula = formulas[room["formulaId"]]
            item_id = formula["itemId"]
            count = output * formula["count"]
            inventory[item_id] = inventory_count(inventory, item_id) + count
            settled_runs += output
            event = f"ManufactureItem:{item_id}"
            events[event] = events.get(event, 0) + count
            # Local rule: replace only the runs collected, up to the input limit.
            if supplement and not formula["costs"] and room["remainSolutionCnt"] < config["manufactInputCapacity"]:
                room["remainSolutionCnt"] = min(room["remainSolutionCnt"] + output, config["manufactInputCapacity"])
                response["supplement"] = 1
            room["outputSolutionCnt"] = 0
            update_opening_factory(player_data, slot, room, timestamp)
    if events:
        events["ManufactureItem"] = 1
        record_opening_manufacture_medals(player_data, settled_runs, timestamp)
        refresh_opening_missions(player_data, events)
    return response


def accelerate_opening_manufacture(player_data, slot_id, cost, timestamp):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    config = const_json_loader[BUILDING_DATA]
    building = player_data["building"]
    slots = building["roomSlots"]
    if slots[config["controlSlotId"]]["level"] < config["laborAssistUnlockLevel"]:
        return building_error("Drone acceleration is locked", "building_manufacture_accel_locked")
    rooms = building["rooms"]
    if "MANUFACTURE" not in rooms or slot_id not in rooms["MANUFACTURE"] or slots[slot_id]["state"] != 2:
        return building_error("Manufacturing room is unavailable", "building_manufacture_room_unavailable")
    room = rooms["MANUFACTURE"][slot_id]
    slot = slots[slot_id]
    update_opening_factory(player_data, slot, room, timestamp)
    if room["state"] != 1 or cost <= 0:
        error = building_error("Manufacture cannot be accelerated", "building_manufacture_accel_unavailable")
        return toast("制造站已停止生产，本次未消耗无人机。", **error)
    formula = config["manufactFormulas"][room["formulaId"]]
    per_drone = config["manufactReduceTimeUnit"]
    unit = config["manufactLaborCostUnit"]
    remaining = formula["costPoint"] * factory_queue_space(room, formula) - factory_progress(room)
    drones = min(cost, ceil(remaining / per_drone) * unit)
    error = pay_room_cost(player_data, (), drones, timestamp)
    if error:
        return error
    advance_opening_factory(player_data, room, slot["level"], timestamp, min(remaining, drones / unit * per_drone))
    return {}
