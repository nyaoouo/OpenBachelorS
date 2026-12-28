from math import ceil, inf

from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, CHAR_PATCH_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .diy import refresh_opening_room_comfort
from .efficiency import load_base_efficiency, load_one_second_training
from .buffs.base import TrainingPlan, base_skill_context, room_result
from .buffs.training import ACCUMULATION, MENTAL_TRAINING, held_skill
from .intimacy import sync_opening_trust
from .rooms import (
    advance_opening_factory,
    building_error,
    inventory_count,
    building_available,
    formula_available,
    pay_room_cost,
    sync_opening_power,
    update_opening_factory,
)
from ..medals.building import record_opening_workshop_medals
from ..char_build.upgrade import meets_phase_level, spend_upgrade_cost
from ..char_build.upgrade_cost import active_growth_cost
from ..mission.missions import refresh_opening_missions
from .manufacture import active_production_skills
from .hire import sync_opening_hire
from .recycle import update_recycle_room
from ..special_operator import TRAINING_ONLY, is_special_operator
from .meeting import sync_opening_meeting
from .trading import update_trading_room
from .workshop import refresh_opening_workshop, run_opening_workshop_crafts, workshop_gold_cost


ROOM_UPGRADES = "opening_room_upgrades"
ROOM_UPGRADE_TIMERS = "opening_room_upgrade_timers"
TRAINING = "opening_training"
FUNCTIONAL_CATEGORIES = {"OUTPUT", "FUNCTION", "CUSTOM"}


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
    deadline = _finish_at(efficiency, started_at, initial_points, base_speed)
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


def _finish_at(efficiency, started_at, points, speed):
    return efficiency.finish_at(started_at, round(points / speed, 6))  # no float noise in the ceiling


def training_seats_locked(player_data, room_id, seats):
    """Whether these seats would move the trainee of a running specialization; the assistant stays free."""
    wanted = [str(inst_id) for inst_id in seats]
    chars = player_data["building"]["chars"]
    for slot_id, training in player_data.extra_save.save_obj.get(TRAINING, {}).items():
        trainee = str(training["trainee"])
        if room_id == slot_id:
            if wanted[1:2] != [trainee]:
                return True
        elif trainee in wanted and chars[trainee]["roomSlotId"] == slot_id:
            return True
    return False


def sync_training_speed(player_data, timestamp):
    """Re-times the running specialization at the current bonus; the work already done keeps its speed."""
    pending = player_data.extra_save.save_obj.get(TRAINING, {})
    for slot_id, training in pending.items():
        rooms = player_data["building"]["rooms"]
        if training.get("oneSecond") or "TRAINING" not in rooms or slot_id not in rooms["TRAINING"]:
            continue
        room = rooms["TRAINING"][slot_id]
        if timestamp < room["lastUpdateTime"]:
            continue
        efficiency = load_base_efficiency().effective_through(timestamp)
        # Saves without a clock were never re-timed: the room still holds the start.
        stored = room.copy()
        started_at, points, speed = training.get("clock") or (
            stored["lastUpdateTime"], stored["trainee"]["processPoint"], stored["trainee"]["speed"],
        )
        deadline = _finish_at(efficiency, started_at, points, speed)
        if training["completeTs"] <= timestamp:
            deadline = min(deadline, training["completeTs"])  # a restored profile may lack its rate history
        context = base_skill_context(player_data, timestamp)
        _track_assistant(player_data, context, slot_id, training, timestamp, deadline, efficiency)
        if deadline <= timestamp:
            continue  # finished at the stored speed
        new_speed, bonus = _training_speed(context, slot_id)
        if abs(new_speed - speed) > 1e-9:
            remaining = round(points - efficiency.work_between(started_at, timestamp) * speed, 6)
            training["clock"] = (timestamp, remaining, new_speed)
            sync_specialization_timer(player_data, slot_id, training, timestamp, efficiency)
            refresh_opening_training_event(player_data, timestamp)
        _write_room_buff(room, "speed", bonus)


def _training_speed(context, slot_id):
    """The training speed and the part of it that skills give."""
    assisted = any(staff.slot_id == slot_id and staff.index == 0 and staff.working for staff in context.staff)
    bonus = room_result(context, slot_id).speed
    if not assisted and not bonus:
        return 1, 0
    base = const_json_loader[BUILDING_DATA]["trainingData"]["basicSpeedBuff"] if assisted else 0
    return round(1 + base + bonus, 4), bonus


def _tired_from(char):
    """When an operator runs out of morale at the stored rate."""
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    if char["ap"] <= threshold:
        return char["lastApAddTime"]
    if char["changeScale"] >= 0:
        return inf
    return char["lastApAddTime"] + ceil((char["ap"] - threshold) / -char["changeScale"])


def _room_buff(room):
    # A copy: reading a nested room object directly would add empty entries to the profile delta.
    return room.copy()["buff"]


def _write_room_buff(room, key, value):
    if _room_buff(room).get(key) != value:
        room["buff"][key] = value


def _write_accumulation(room, **changes):
    """Updates the client's 武道 counter."""
    stored = _room_buff(room).get("reduceTimeBd") or {
        "fulltime": False, "activated": False, "cnt": 0, "reset": False,
    }
    _write_room_buff(room, "reduceTimeBd", {**stored, **changes})


def _accumulated(room):
    return _room_buff(room).get("reduceTimeBd", {}).get("cnt", 0)


def _earned_reduction(room):
    """The stored 精神锻炼 effect, else None."""
    reduce = _room_buff(room).get("reduce")
    return reduce if reduce and reduce["target"] is not None else None


def _track_assistant(player_data, context, slot_id, training, timestamp, deadline, efficiency):
    """Counts the assistant's unbroken time for 精神锻炼 and ends a full 武道 assist when she changes or tires."""
    record = training.get("assist")
    if record and record.get("over"):
        return
    room = player_data["building"]["rooms"]["TRAINING"][slot_id]
    finished = deadline <= timestamp
    seated = next((staff for staff in context.staff if staff.slot_id == slot_id and staff.index == 0), None)
    current = seated if seated is not None and seated.working else None
    if record:
        chars = player_data["building"]["chars"]
        trainer = record["trainer"]
        tired = _tired_from(chars[trainer]) if trainer in chars else record["since"]
        end = min(timestamp, deadline, tired)
        # 〔本地近似〕 the hours are base time, within one plan.
        if (
            record["reduce"] and seated is not None and seated.inst_id == trainer
            and efficiency.work_between(record["since"], end) >= record["reduce"][0]
        ):
            seconds, left = record["reduce"]
            _write_room_buff(room, "reduce", {"target": int(training["trainee"]), "progress": seconds, "cut": left})
        broken = tired < min(timestamp, deadline) or (
            not finished and (current is None or current.inst_id != trainer)
        )
        if broken and record["points"]:
            record["points"] = 0
            _write_accumulation(room, fulltime=False)
        if finished:
            record["over"] = True
            return
        if not broken:
            return
    if finished:
        return
    reduce = held_skill(current.buff_ids, MENTAL_TRAINING) if current else None
    if reduce or (current and held_skill(current.buff_ids, ACCUMULATION)):
        training["assist"] = {
            "trainer": current.inst_id, "since": timestamp, "reduce": list(reduce) if reduce else None, "points": 0,
        }
    else:
        training.pop("assist", None)


def start_opening_room_upgrade(player_data, slot_id, target_level, timestamp):
    building = player_data["building"]
    slots = building["roomSlots"]
    if not building_available(player_data) or slot_id not in slots:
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
        advance_opening_factory(player_data, room, slot["level"], timestamp)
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
    if not building_available(player_data) or slot_id not in slots:
        return building_error("Workshop is unavailable")
    slot = slots[slot_id]
    if slot["state"] != 2 or slot["roomId"] != "WORKSHOP":
        return building_error("Workshop is unavailable")
    formulas = data["workshopFormulas"]
    if formula_id not in formulas or times <= 0:
        return building_error("Unknown workshop formula")
    formula = formulas[formula_id]
    if not formula_available(player_data, formula):
        return building_error("Workshop formula is locked")
    costs = {}
    for _, item in formula["costs"]:
        costs[item["id"]] = costs.get(item["id"], 0) + item["count"] * times
    timestamp = int(faketime())
    state = refresh_opening_workshop(player_data, slot_id, timestamp)
    if not spend_upgrade_cost(player_data, costs, workshop_gold_cost(state.buff, formula) * times):
        return building_error("Not enough synthesis materials or gold")
    additional, recovered = run_opening_workshop_crafts(player_data, state, formula_id, formula, times)
    # The spent morale can leave the worker tired, which ends her skills.
    refresh_opening_workshop(player_data, slot_id, timestamp)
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
        "recoverCost": recovered,
    }


def active_skill_definition(char):
    if "currentTmpl" in char and char["currentTmpl"]:
        form = char["currentTmpl"]
        chars = const_json_loader[CHARACTER_TABLE]
        definitions = chars if form in chars else const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        return char["tmpl"][form], definitions[form]
    return char, const_json_loader[CHARACTER_TABLE][char["charId"]]


def prepare_opening_training(player_data, slot_id, staffing):
    """Writes new training room seats; a running specialization keeps its trainee and timing."""
    room = player_data["building"]["rooms"]["TRAINING"][slot_id]
    trainer, trainee = (staffing + [-1, -1])[:2]
    pending = slot_id in player_data.extra_save.save_obj.get(TRAINING, {})
    reduce = _earned_reduction(room)
    if reduce and (
        str(trainee) != str(reduce["target"]) or str(trainer) != str(room.copy()["trainer"]["charInstId"])
    ):
        room["buff"]["reduce"] = {"target": None, "progress": 0, "cut": 1}  # either one left the room
    held = False
    if str(trainer) in player_data["troop"]["chars"]:
        skills = active_production_skills(
            const_json_loader[BUILDING_DATA], player_data["troop"]["chars"][str(trainer)], "TRAINING"
        )
        held = held_skill([skill_id for skill_id, _ in skills], ACCUMULATION) is not None
    if held or _room_buff(room).get("reduceTimeBd", {}).get("activated"):
        _write_accumulation(room, activated=held)
    room["trainer"]["charInstId"] = trainer
    room["trainer"]["state"] = (1 if pending else 3) if trainer != -1 else 0
    if pending:
        return
    room["trainee"]["charInstId"] = trainee
    room["trainee"]["state"] = 3 if trainee != -1 else 0
    room["trainee"]["targetSkill"] = -1
    room["trainee"]["processPoint"] = 0
    room["trainee"]["speed"] = 1
    room["completeWorkTime"] = -1
    room["buff"]["speed"] = 0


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
    if is_special_operator(char["charId"]):
        return building_error(TRAINING_ONLY)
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
    plan = TrainingPlan(
        slot_id=slot_id,
        trainee=str(trainee_id),
        char_id=char["charId"],
        profession=definition["profession"],
        branch=definition["subProfessionId"],
        level=level + 1,
    )
    context = base_skill_context(player_data, timestamp, plan=plan)
    speed, bonus = _training_speed(context, slot_id)
    points = condition["lvlUpTime"]
    assistant = next(
        (staff for staff in context.staff if staff.slot_id == slot_id and staff.index == 0 and staff.working), None
    )
    buff_ids = assistant.buff_ids if assistant else ()
    mental = held_skill(buff_ids, MENTAL_TRAINING)
    accumulation = held_skill(buff_ids, ACCUMULATION)
    instant = (
        accumulation is not None
        and plan.profession in accumulation.professions
        and plan.level == accumulation.level
        and _accumulated(room) >= const_json_loader[BUILDING_DATA]["trainingBonusMax"]
    )
    reduce = _earned_reduction(room)
    if instant:
        points = 0
        _write_accumulation(room, fulltime=False, cnt=0)
    # 〔本地近似〕 a tired assistant applies nothing and the earned effect waits for a later plan.
    elif mental and reduce and str(reduce["target"]) == plan.trainee:
        points = round(points * reduce["cut"])
        room["buff"]["reduce"] = {"target": None, "progress": 0, "cut": 1}
    one_second = load_one_second_training()
    efficiency = load_base_efficiency().effective_through(timestamp)
    if instant:
        end = timestamp
    else:
        end = timestamp + 1 if one_second else _finish_at(efficiency, timestamp, points, speed)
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
    if not instant and (mental or accumulation):
        gained = accumulation.points[level] if accumulation else 0
        training["assist"] = {
            "trainer": assistant.inst_id, "since": timestamp, "reduce": list(mental) if mental else None,
            "points": gained,
        }
        if accumulation:
            _write_accumulation(room, fulltime=True)
    ongoing[slot_id] = training
    player_data.extra_save.save_obj[TRAINING] = ongoing
    room["state"] = 1
    room["lastUpdateTime"] = timestamp
    room["completeWorkTime"] = end
    room["buff"]["speed"] = bonus
    if room["trainer"]["charInstId"] != -1:
        room["trainer"]["state"] = 1
    trainee = room["trainee"]
    trainee["state"] = 2 if instant else 1
    trainee["targetSkill"] = skill_index
    trainee["processPoint"] = points
    multiplier = efficiency.multiplier_at(timestamp)
    trainee["speed"] = points if one_second and not instant else speed * multiplier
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
    record = training.get("assist")
    if record and record["points"]:
        cap = const_json_loader[BUILDING_DATA]["trainingBonusMax"]
        _write_accumulation(room, fulltime=False, cnt=min(cap, _accumulated(room) + record["points"]))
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
