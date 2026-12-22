from math import ceil

from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, CHAR_PATCH_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_base_decor import refresh_opening_room_comfort
from .opening_base_efficiency import load_base_efficiency, load_one_second_training
from .opening_base_trust import sync_opening_trust
from .opening_building import (
    advance_opening_factory,
    building_error,
    inventory_count,
    opening_building_available,
    opening_formula_available,
    pay_room_cost,
    sync_opening_power,
    update_opening_factory,
)
from .opening_building_medals import record_opening_workshop_medals
from .opening_growth import meets_phase_level, spend_upgrade_cost
from .opening_growth_cost import active_growth_cost
from .opening_mission import refresh_opening_missions
from .opening_production import active_production_skills
from .opening_hire import sync_opening_hire
from .opening_recycle import update_recycle_room
from .opening_reception import sync_opening_meeting
from .opening_trading import update_trading_room
from .opening_workshop import roll_opening_workshop_byproducts


ROOM_UPGRADES = "opening_room_upgrades"
ROOM_UPGRADE_TIMERS = "opening_room_upgrade_timers"
TRAINING = "opening_training"
FUNCTIONAL_CATEGORIES = {"OUTPUT", "FUNCTION", "CUSTOM"}
DIRECT_TRAINING_SKILLS = {
    "train_spd", "train_spd&profession", "train_spd&profession2", "train_spd&profession3",
    "train_spd_doubleProf", "train_spd_doubleProf2", "train_spd_doubleProf3",
}


def sync_opening_facility_timers(player_data, timestamp, efficiency):
    extra = player_data.extra_save.save_obj
    if efficiency.changes:
        first_change = efficiency.changes[0][0]
        slots = player_data["building"]["roomSlots"]
        timers = extra.get(ROOM_UPGRADE_TIMERS, {})
        for slot_id in extra.get(ROOM_UPGRADES, {}):
            if slot_id not in slots or slots[slot_id]["state"] != 1:
                continue
            slot = slots[slot_id]
            deadline = slot["completeConstructTime"]
            timer = timers.get(slot_id)
            if timer is None:
                if deadline <= first_change:
                    continue
                # Existing upgrades had already progressed at 1× up to the first change.
                timer = (first_change, deadline - first_change)
                extra.setdefault(ROOM_UPGRADE_TIMERS, {})[slot_id] = timer
            new_deadline = efficiency.finish_at(*timer)
            if deadline != new_deadline:
                slot["completeConstructTime"] = new_deadline

    stopped_at = {}
    rooms = player_data["building"]["rooms"]
    for slot_id, training in extra.get(TRAINING, {}).items():
        if efficiency.changes and training["completeTs"] > efficiency.changes[0][0] and not training.get("oneSecond"):
            sync_specialization_timer(player_data, slot_id, training, timestamp, efficiency)
        if training["completeTs"] <= timestamp:
            stopped_at[slot_id] = training["completeTs"]
            if "TRAINING" in rooms and slot_id in rooms["TRAINING"]:
                trainee = rooms["TRAINING"][slot_id]["trainee"]
                if trainee["state"] == 1:
                    trainee["state"] = 2  # OUTOFDATE: the client settles when it sees this
    refresh_opening_training_event(player_data, timestamp)
    return stopped_at


def refresh_opening_training_event(player_data, timestamp):
    pending = player_data.extra_save.save_obj.get(TRAINING, {})
    # The client's DateTime converter treats zero as no event.
    player_data["event"]["building"] = min(
        (training["completeTs"] for training in pending.values() if training["completeTs"] > timestamp),
        default=0,
    )


def sync_specialization_timer(player_data, slot_id, training, timestamp, efficiency):
    rooms = player_data["building"]["rooms"]
    if "TRAINING" not in rooms or slot_id not in rooms["TRAINING"]:
        return
    room = rooms["TRAINING"][slot_id]
    trainee = room["trainee"]
    if timestamp < room["lastUpdateTime"]:
        return
    started_at, initial_points, base_speed = training.setdefault("clock", (
        room["lastUpdateTime"], trainee["processPoint"], trainee["speed"],
    ))
    deadline = efficiency.finish_at(started_at, initial_points / base_speed)
    reference = min(timestamp, deadline)
    effective_speed = base_speed * efficiency.multiplier_at(reference)
    if deadline != training["completeTs"]:
        char = player_data["troop"]["chars"][str(training["trainee"])]
        node = char["tmpl"][training["form"]] if training["form"] else char
        skills = node["skills"].copy()
        skills[training["skillIndex"]]["completeUpgradeTime"] = deadline
        node["skills"] = skills
        room["completeWorkTime"] = deadline
        training["completeTs"] = deadline
    elif effective_speed == trainee["speed"]:
        return
    remaining = initial_points - efficiency.work_between(started_at, reference) * base_speed
    room["lastUpdateTime"] = reference
    trainee["processPoint"] = ceil(max(0, round(remaining, 6)))
    trainee["speed"] = effective_speed


def start_opening_room_upgrade(player_data, slot_id, target_level, timestamp):
    building = player_data["building"]
    slots = building["roomSlots"]
    if not opening_building_available(player_data) or slot_id not in slots:
        return building_error("Room is unavailable", "building_room_unavailable")
    slot = slots[slot_id]
    room_id = slot["roomId"]
    if slot["state"] != 2 or target_level != slot["level"] + 1:
        return building_error("Room cannot start that upgrade", "building_upgrade_invalid")
    data = const_json_loader[BUILDING_DATA]
    definitions = data["rooms"]
    phases = definitions[room_id]["phases"]
    if target_level > len(phases):
        return building_error("Room is already at maximum level", "building_upgrade_max_level")
    planned = player_data.extra_save.save_obj.get(ROOM_UPGRADES, {})
    target = phases[target_level - 1]
    count = sum(candidate["roomId"] == room_id for _, candidate in slots)
    requirements = data["roomUnlockConds"][target["unlockCondId"]]["number"]
    requirement = requirements[str(count)]
    required_type = requirement["type"]
    met = sum(
        candidate["state"] == 2
        and candidate["level"] >= requirement["level"]
        and (
            candidate["roomId"] == required_type
            or (
                required_type == "FUNCTIONAL"
                and definitions[candidate["roomId"]]["category"] in FUNCTIONAL_CATEGORIES
            )
        )
        for _, candidate in slots
    )
    if met < requirement["count"]:
        return building_error("Room upgrade prerequisite is missing", "building_prerequisite_missing")
    power = sum(
        definitions[candidate["roomId"]]["phases"][
            planned.get(key, candidate["level"]) - 1
        ]["electricity"]
        for key, candidate in slots
        if candidate["level"] > 0
    )
    if power - phases[slot["level"] - 1]["electricity"] + target["electricity"] < 0:
        return building_error("Not enough power", "building_power_insufficient")
    if room_id == "TRAINING" and slot_id in player_data.extra_save.save_obj.get(TRAINING, {}):
        return building_error("Complete the current training first", "building_training_in_progress")
    cost = target["buildCost"]
    error = pay_room_cost(player_data, cost["items"], cost["labor"], timestamp)
    if error:
        return error
    sync_opening_trust(player_data, timestamp)
    if room_id == "MANUFACTURE":
        room = building["rooms"][room_id][slot_id]
        advance_opening_factory(room, slot["level"], timestamp)
    elif room_id == "TRADING":
        room = building["rooms"][room_id][slot_id]
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "RECYCLE":
        room = building["rooms"][room_id][slot_id]
        update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "HIRE":
        sync_opening_hire(player_data, timestamp, {slot_id})
    elif room_id == "MEETING":
        sync_opening_meeting(player_data, timestamp, {slot_id})
    slot["state"] = 1
    if room_id == "POWER":
        sync_opening_power(player_data, timestamp)
    elif room_id == "MANUFACTURE":
        update_opening_factory(player_data, slot, room, timestamp)
    elif room_id == "TRADING":
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "RECYCLE":
        update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "HIRE":
        sync_opening_hire(player_data, timestamp, {slot_id})
    elif room_id == "MEETING":
        sync_opening_meeting(player_data, timestamp, {slot_id})
    extra = player_data.extra_save.save_obj
    efficiency = load_base_efficiency().effective_through(timestamp)
    work = max(1, cost["time"])
    slot["completeConstructTime"] = efficiency.finish_at(timestamp, work)
    if efficiency.changes:
        extra.setdefault(ROOM_UPGRADE_TIMERS, {})[slot_id] = (timestamp, work)
    extra.setdefault(ROOM_UPGRADES, {})[slot_id] = target_level
    return {"result": 0}


def finish_opening_room_upgrade(player_data, slot_id, target_level, timestamp):
    upgrades = player_data.extra_save.save_obj.get(ROOM_UPGRADES, {})
    if upgrades.get(slot_id) != target_level:
        return building_error("Room has no matching upgrade", "building_upgrade_missing")
    building = player_data["building"]
    slot = building["roomSlots"][slot_id]
    if timestamp < slot["completeConstructTime"]:
        return building_error("Room upgrade is not finished", "building_upgrade_in_progress")
    config = const_json_loader[BUILDING_DATA]
    room_id = slot["roomId"]
    phase = config["rooms"][room_id]["phases"][target_level - 1]
    sync_opening_trust(player_data, timestamp)
    staff = slot["charInstIds"].copy()
    staff.extend([-1] * (phase["maxStationedNum"] - len(staff)))
    slot["charInstIds"] = staff
    slot["level"] = target_level
    slot["state"] = 2
    slot["completeConstructTime"] = -1
    if room_id == "MANUFACTURE":
        room = building["rooms"][room_id][slot_id]
        room["lastUpdateTime"] = timestamp
        update_opening_factory(player_data, slot, room, timestamp)
    if room_id == "POWER":
        sync_opening_power(player_data, timestamp)
    if room_id == "TRADING":
        room = building["rooms"][room_id][slot_id]
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "RECYCLE":
        room = building["rooms"][room_id][slot_id]
        update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    elif room_id == "HIRE":
        sync_opening_hire(player_data, timestamp, {slot_id})
    elif room_id == "MEETING":
        sync_opening_meeting(player_data, timestamp, {slot_id})
    elif room_id in ("DORMITORY", "PRIVATE"):
        refresh_opening_room_comfort(building, slot_id)
    del upgrades[slot_id]
    extra = player_data.extra_save.save_obj
    timers = extra.get(ROOM_UPGRADE_TIMERS, {})
    timers.pop(slot_id, None)
    if not timers:
        extra.pop(ROOM_UPGRADE_TIMERS, None)
    return {"result": 0}


def synthesize_opening_workshop(player_data, slot_id, formula_id, times):
    data = const_json_loader[BUILDING_DATA]
    slots = player_data["building"]["roomSlots"]
    if not opening_building_available(player_data) or slot_id not in slots:
        return building_error("Workshop is unavailable")
    slot = slots[slot_id]
    if slot["state"] != 2 or slot["roomId"] != "WORKSHOP":
        return building_error("Workshop is unavailable")
    formulas = data["workshopFormulas"]
    if formula_id not in formulas or times <= 0:
        return building_error("Unknown workshop formula")
    formula = formulas[formula_id]
    if not opening_formula_available(player_data, formula):
        return building_error("Workshop formula is locked")
    costs = {}
    for _, item in formula["costs"]:
        costs[item["id"]] = costs.get(item["id"], 0) + item["count"] * times
    worker_id = next((str(i) for i in slot["charInstIds"].copy() if i != -1), None)
    worker = player_data["building"]["chars"][worker_id] if worker_id is not None else None
    morale_cost = formula["apCost"] * times
    if worker is not None and worker["ap"] < morale_cost:
        return building_error("Not enough operator morale")
    if not spend_upgrade_cost(player_data, costs, formula["goldCost"] * times):
        return building_error("Not enough synthesis materials or gold")
    additional = roll_opening_workshop_byproducts(player_data, worker_id, formula, times)
    if worker is not None:
        worker["ap"] -= morale_cost
    inventory = player_data["inventory"]
    item_id = formula["itemId"]
    produced = formula["count"] * times
    inventory[item_id] = inventory_count(inventory, item_id) + produced
    events = {f"WorkshopSynthesis:{item_id}": produced}
    if additional:
        events["WorkshopExBonus"] = sum(item["count"] for item in additional)
    record_opening_workshop_medals(player_data, formula_id, formula["formulaType"], int(faketime()))
    refresh_opening_missions(player_data, events)
    return {
        "results": {"type": "MATERIAL", "id": item_id, "count": produced},
        "additional": additional,
        "recoverCost": 0,
    }


def active_skill_definition(char):
    if "currentTmpl" in char and char["currentTmpl"]:
        form = char["currentTmpl"]
        chars = const_json_loader[CHARACTER_TABLE]
        definitions = chars if form in chars else const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        return char["tmpl"][form], definitions[form]
    return char, const_json_loader[CHARACTER_TABLE][char["charId"]]


def prepare_opening_training(player_data, slot_id, staffing):
    room = player_data["building"]["rooms"]["TRAINING"][slot_id]
    trainer, trainee = (staffing + [-1, -1])[:2]
    room["trainer"]["charInstId"] = trainer
    room["trainer"]["state"] = 3 if trainer != -1 else 0
    room["trainee"]["charInstId"] = trainee
    room["trainee"]["state"] = 3 if trainee != -1 else 0
    room["trainee"]["targetSkill"] = -1
    room["trainee"]["processPoint"] = 0
    room["trainee"]["speed"] = 1
    room["completeWorkTime"] = -1
    room["buff"]["speed"] = 0


def specialization_speed(player_data, staffing, profession):
    config = const_json_loader[BUILDING_DATA]
    trainer = str(staffing[0]) if staffing else "-1"
    staff = player_data["building"]["chars"]
    if trainer not in staff or staff[trainer]["ap"] <= config["tiredApThreshold"]:
        return 1, 0
    owned = player_data["troop"]["chars"]
    bonus = 0
    for skill_id, _ in active_production_skills(config, owned[trainer], "TRAINING"):
        buff = config["buffs"][skill_id]
        if (
            skill_id.split("[", 1)[0] in DIRECT_TRAINING_SKILLS
            and profession in buff["targets"].copy()
        ):
            bonus += buff["efficiency"]
    bonus /= 100
    base = config["trainingData"]["basicSpeedBuff"]
    return round(1 + base + bonus, 4), bonus


def start_opening_specialization(player_data, skill_index, timestamp):
    building = player_data["building"]
    slots = building["roomSlots"]
    room_entry = next(
        (
            (slot_id, slot) for slot_id, slot in slots
            if slot["roomId"] == "TRAINING" and slot["state"] == 2
        ),
        None,
    )
    if room_entry is None:
        return building_error("Training room is unavailable")
    slot_id, slot = room_entry
    ongoing = player_data.extra_save.save_obj.get(TRAINING, {})
    if slot_id in ongoing:
        return building_error("Training is already in progress")
    room = building["rooms"]["TRAINING"][slot_id]
    staffing = slot["charInstIds"].copy()
    trainee_id = staffing[1] if len(staffing) > 1 else -1
    owned = player_data["troop"]["chars"]
    if str(trainee_id) not in owned:
        return building_error("Assign an operator to train")
    char = owned[str(trainee_id)]
    node, definition = active_skill_definition(char)
    skills = node["skills"].copy()
    if char["mainSkillLvl"] < 7 or not 0 <= skill_index < len(skills):
        return building_error("Operator or skill is not ready to specialize")
    skill = skills[skill_index]
    level = skill["specializeLevel"]
    limits = const_json_loader[BUILDING_DATA]["trainingData"]["phases"][slot["level"] - 1]
    costs = definition["skills"][skill_index]["levelUpCostCond"]
    if level >= limits["specSkillLvlLimit"] or level >= len(costs):
        return building_error("Training level is locked")
    condition = costs[level]
    if not meets_phase_level(char, condition["unlockCond"]):
        return building_error("Operator has not reached the required level")
    if condition["levelUpCost"] is None:
        return building_error("Specialization cost is unavailable")
    required = active_growth_cost().materials(condition["levelUpCost"].copy())
    if not spend_upgrade_cost(player_data, required):
        return building_error("Not enough training materials")
    prepare_opening_training(player_data, slot_id, staffing)
    speed, bonus = specialization_speed(player_data, staffing, definition["profession"])
    points = condition["lvlUpTime"]
    one_second = load_one_second_training()
    efficiency = load_base_efficiency().effective_through(timestamp)
    end = timestamp + 1 if one_second else efficiency.finish_at(timestamp, points / speed)
    skill["completeUpgradeTime"] = end
    node["skills"] = skills
    training = {
        "trainee": trainee_id,
        "form": char["currentTmpl"] if "currentTmpl" in char else None,
        "skillIndex": skill_index,
        "completeTs": end,
    }
    if one_second:
        training["oneSecond"] = True
    elif efficiency.changes:
        training["clock"] = (timestamp, points, speed)
    ongoing[slot_id] = training
    player_data.extra_save.save_obj[TRAINING] = ongoing
    room["state"] = 1
    room["lastUpdateTime"] = timestamp
    room["completeWorkTime"] = end
    room["buff"]["speed"] = bonus
    if room["trainer"]["charInstId"] != -1:
        room["trainer"]["state"] = 1
    trainee = room["trainee"]
    trainee["state"] = 1
    trainee["targetSkill"] = skill_index
    trainee["processPoint"] = points
    multiplier = efficiency.multiplier_at(timestamp)
    trainee["speed"] = points if one_second else speed * multiplier
    refresh_opening_training_event(player_data, timestamp)
    return {"result": 0}


def finish_opening_specialization(player_data, timestamp):
    pending = player_data.extra_save.save_obj.get(TRAINING, {})
    if not pending:
        return building_error("No specialization is in progress")
    slot_id, training = next(iter(pending.items()))
    if timestamp < training["completeTs"]:
        return building_error("Specialization is not finished")
    char = player_data["troop"]["chars"][str(training["trainee"])]
    node = char["tmpl"][training["form"]] if training["form"] else char
    skills = node["skills"].copy()
    skill = skills[training["skillIndex"]]
    skill["specializeLevel"] += 1
    skill["completeUpgradeTime"] = -1
    node["skills"] = skills
    room = player_data["building"]["rooms"]["TRAINING"][slot_id]
    room["state"] = 0
    room["lastUpdateTime"] = timestamp
    room["completeWorkTime"] = -1
    room["buff"]["speed"] = 0
    if room["trainer"]["charInstId"] != -1:
        room["trainer"]["state"] = 3
    room["trainee"]["state"] = 3
    room["trainee"]["targetSkill"] = -1
    room["trainee"]["processPoint"] = 0
    room["trainee"]["speed"] = 1
    del pending[slot_id]
    refresh_opening_training_event(player_data, timestamp)
    refresh_opening_missions(player_data, {"UpgradeSpecialization": 1})
    return {"result": 0}
