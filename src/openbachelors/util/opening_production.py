import re
from dataclasses import replace
from types import MappingProxyType

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_guide import opening_items


DIRECT_POWER_SPEED = re.compile(r"power_rec_spd\[\d+\]")
PERCENT_BONUS = re.compile(r"<@cc\.vup>\+(\d+)%</>")


def focused_production_staff(player_data, slot):
    if slot["state"] != 2:
        return []
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    building_chars = player_data["building"]["chars"]
    troop_chars = player_data["troop"]["chars"]
    staff = [str(char_id) for _, char_id in slot["charInstIds"] if char_id != -1]
    return [
        troop_chars[char_id] for char_id in staff
        if char_id in building_chars and char_id in troop_chars
        and building_chars[char_id]["ap"] > threshold
    ]


def active_production_skills(config, char, room_type):
    char_id = char["charId"]
    if char_id not in config["chars"]:
        return
    for _, group in config["chars"][char_id]["buffChar"]:
        unlocked = None
        for _, skill in group["buffData"]:
            condition = skill["cond"]
            phase = int(condition["phase"][-1])
            if (char["evolvePhase"], char["level"]) >= (phase, condition["level"]):
                unlocked = skill["buffId"]
        if unlocked is not None and config["buffs"][unlocked]["roomType"] == room_type:
            yield unlocked, config["buffs"][unlocked]["description"]


def power_staff_bonus(player_data, slot):
    config = const_json_loader[BUILDING_DATA]
    staff = focused_production_staff(player_data, slot)
    speed = len(staff) * config["powerData"]["basicSpeedBuff"]
    for char in staff:
        for skill, description in active_production_skills(config, char, "POWER"):
            if DIRECT_POWER_SPEED.fullmatch(skill):
                speed += int(PERCENT_BONUS.search(description)[1]) / 100
    return round(speed, 4)


def factory_skill_context(player_data, slot, formula_type, timestamp):
    from .opening_base_skills import base_skill_context

    # The caller holds the slot record, not its id; twins (same level, same seats) give equal results.
    record = slot.copy()
    slots = player_data["building"]["roomSlots"]
    slot_id = next(
        (
            slot_id for slot_id, other in opening_items(slots)
            if "roomId" in other and other["roomId"] == "MANUFACTURE" and other.copy() == record
        ),
        None,
    )
    if slot_id is None:
        raise ValueError("Manufacture slot record not found")
    context = base_skill_context(player_data, timestamp)
    return replace(context, formula=MappingProxyType({**context.formula, slot_id: formula_type})), slot_id


def factory_staff_bonus(player_data, slot, formula_type, timestamp):
    from .opening_base_skills import room_result

    if slot["state"] != 2:
        return 0.0, 0
    context, slot_id = factory_skill_context(player_data, slot, formula_type, timestamp)
    result = room_result(context, slot_id)
    working = sum(staff.working for staff in context.staff if staff.slot_id == slot_id)
    speed = working * const_json_loader[BUILDING_DATA]["manufactData"]["basicSpeedBuff"] + result.speed
    return round(speed, 4), result.limit


def factory_morale_display(player_data, slot, formula_type, running, multiplier, timestamp):
    from .opening_base_skills import morale_display

    context, slot_id = factory_skill_context(player_data, slot, formula_type, timestamp)
    return morale_display(context, slot_id, running=running, multiplier=multiplier)
