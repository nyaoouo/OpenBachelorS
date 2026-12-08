import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from math import isfinite
from types import MappingProxyType

from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, GAMEDATA_CONST
from .const_json_loader import const_json_loader
from .opening_guide import opening_items


logger = logging.getLogger(__name__)

BASE_ASSIGNMENTS = "opening_base_assignments"
GROUP_TERM_HEADER = "包含以下"


class UnparsedBuff(ValueError):
    pass


@dataclass(frozen=True)
class Staff:
    inst_id: str
    char_id: str
    slot_id: str
    room_type: str
    index: int
    ap: int
    working: bool
    assigned_at: int
    buff_ids: tuple[str, ...]


@dataclass(frozen=True)
class BaseSkillContext:
    timestamp: int
    staff: tuple[Staff, ...]
    rooms: Mapping[str, tuple[str, int]]
    formula: Mapping[str, str | None]
    running: Mapping[str, bool]
    stock: Mapping[str, int]
    counters: Mapping[str, float]


@dataclass(frozen=True)
class Contribution:
    speed: float = 0.0
    limit: int = 0
    room_morale: float = 0.0
    morale: tuple[tuple[str, float], ...] = ()
    orders: tuple[str, ...] = ()


Part = tuple[Staff, str, Contribution]
Parse = Callable[[str, Mapping], object]


@dataclass(frozen=True)
class Family:
    parse: Parse
    apply: Callable[[BaseSkillContext, Staff, str, object], Contribution]


@dataclass(frozen=True)
class PostFamily:
    parse: Parse
    apply: Callable[[BaseSkillContext, str, Staff, str, object, tuple[Part, ...]], tuple[Part, ...]]


@dataclass(frozen=True)
class ResourceFamily:
    phase: int
    parse: Parse
    produce: Callable[[BaseSkillContext, Staff, str, object], tuple[tuple[str, float], ...]]


@dataclass(frozen=True)
class RoomResult:
    speed: float
    limit: int
    room_morale: float
    orders: tuple[str, ...]
    parts: tuple[tuple[str, str, Contribution], ...]


ZERO_RESULT = RoomResult(0.0, 0, 0.0, (), ())
MORALE_ROOMS = ("TRADING", "MANUFACTURE")
_PARSED = {}
_LOGGED = set()
_CACHES = {}


def family_of(buff_id):
    return buff_id.split("[", 1)[0]


def _log_once(key, message, *args):
    if key not in _LOGGED:
        _LOGGED.add(key)
        logger.warning(message, *args)


def _table(path, key=None):
    table = const_json_loader[path]
    if key is None:
        len(table)  # loads a lazy table
        return table.json_obj
    return table[key].json_obj


def _cached(name, source, build):
    held = _CACHES.get(name)
    if held is None or held[0] is not source:
        held = _CACHES[name] = (source, build(source))
    return held[1]


def _params(entry, buff_id, buff):
    key = (entry.parse, buff_id, buff.get("description", ""))
    if key not in _PARSED:
        try:
            _PARSED[key] = (entry.parse(buff_id, buff), None)
        except UnparsedBuff as error:
            _PARSED[key] = (None, error)
    return _PARSED[key]


def _check_number(buff_id, value):
    if not isfinite(value):
        raise ValueError(f"Base skill {buff_id} produced a non-finite number")


def _check_contribution(buff_id, contribution):
    _check_number(buff_id, contribution.speed)
    _check_number(buff_id, contribution.limit)
    _check_number(buff_id, contribution.room_morale)
    for _, delta in contribution.morale:
        _check_number(buff_id, delta)


def _stored_room(rooms, room_type, slot_id):
    if room_type in rooms and slot_id in rooms[room_type]:
        return rooms[room_type][slot_id]
    return None


def _valid_record(record):
    return (
        isinstance(record, (list, tuple)) and len(record) == 3
        and isinstance(record[0], str)
        and all(isinstance(value, int) and not isinstance(value, bool) for value in record[1:])
    )


def _seats(building):
    seats = {}
    for slot_id, slot in opening_items(building["roomSlots"]):
        if "charInstIds" not in slot:
            continue
        for index, inst in enumerate(slot["charInstIds"].copy()):
            if inst != -1:
                seats.setdefault(str(inst), (slot_id, index))
    return seats


def base_skill_context(player_data, timestamp):
    from .opening_production import active_production_skills

    building = player_data["building"]
    troop_chars = player_data["troop"]["chars"]
    building_chars = building["chars"]
    stored_rooms = building["rooms"]
    records = player_data.extra_save.save_obj.get(BASE_ASSIGNMENTS)
    if not isinstance(records, dict):
        records = {}
    config = const_json_loader[BUILDING_DATA]
    threshold = config["tiredApThreshold"]
    formulas = config["manufactFormulas"]

    staff = []
    rooms = {}
    formula = {}
    running = {}
    stock = {}
    for slot_id, slot in opening_items(building["roomSlots"]):
        if "state" not in slot or slot["state"] != 2 or "roomId" not in slot:
            continue
        room_type = slot["roomId"]
        rooms[slot_id] = room_type, slot["level"]
        if room_type in MORALE_ROOMS:
            record = _stored_room(stored_rooms, room_type, slot_id)
            running[slot_id] = record is not None and "state" in record and record["state"] == 1
            if room_type == "TRADING":
                stock[slot_id] = len(record["stock"]) if record is not None and "stock" in record else 0
            else:
                formula_id = record["formulaId"] if record is not None and "formulaId" in record else None
                known = formula_id and formula_id in formulas
                formula[slot_id] = formulas[formula_id]["formulaType"] if known else None
        if "charInstIds" not in slot:
            continue
        for index, raw in enumerate(slot["charInstIds"].copy()):
            inst_id = str(raw)
            if raw == -1 or inst_id not in building_chars or inst_id not in troop_chars:
                continue
            troop_char = troop_chars[inst_id]
            ap = building_chars[inst_id]["ap"]
            assignment = records.get(inst_id)
            seated = _valid_record(assignment) and assignment[0] == slot_id and assignment[1] == index
            staff.append(Staff(
                inst_id=inst_id,
                char_id=troop_char["charId"],
                slot_id=slot_id,
                room_type=room_type,
                index=index,
                ap=ap,
                working=ap > threshold and (room_type != "TRAINING" or index == 0),
                assigned_at=assignment[2] if seated else timestamp,
                buff_ids=tuple(buff_id for buff_id, _ in active_production_skills(config, troop_char, room_type)),
            ))
    context = BaseSkillContext(
        timestamp=timestamp,
        staff=tuple(staff),
        rooms=MappingProxyType(rooms),
        formula=MappingProxyType(formula),
        running=MappingProxyType(running),
        stock=MappingProxyType(stock),
        counters=MappingProxyType({}),
    )
    return replace(context, counters=MappingProxyType(_resource_counters(context)))


def _resource_counters(context):
    buffs = _table(BUILDING_DATA, "buffs")
    phases = sorted({
        family.phase for module in ROOM_MODULES.values() for family in module.RESOURCE_FAMILIES.values()
    })
    totals = {}
    for phase in phases:
        seen = replace(context, counters=MappingProxyType(dict(totals)))
        gained = {}
        for staff in context.staff:
            module = ROOM_MODULES.get(staff.room_type)
            if module is None or not staff.working:
                continue
            for buff_id in staff.buff_ids:
                entry = module.RESOURCE_FAMILIES.get(family_of(buff_id))
                if entry is None or entry.phase != phase:
                    continue
                params, error = _params(entry, buff_id, buffs[buff_id])
                if error is not None:
                    continue
                try:
                    produced = entry.produce(seen, staff, buff_id, params)
                except UnparsedBuff as error:
                    _log_once(("produce", buff_id), "Base skill %s cannot be read: %s", buff_id, error)
                    continue
                for term_id, amount in produced:
                    _check_number(buff_id, amount)
                    gained[term_id] = gained.get(term_id, 0) + amount
        for term_id, amount in gained.items():
            totals[term_id] = totals.get(term_id, 0) + amount
    return {term_id: amount for term_id, amount in totals.items() if amount != 0}


def room_result(ctx, slot_id, *, stock=None):
    if stock is not None and stock < 0:
        raise ValueError("stock must not be negative")
    if slot_id not in ctx.rooms:
        return ZERO_RESULT
    room_type = ctx.rooms[slot_id][0]
    module = ROOM_MODULES.get(room_type)
    holders = [staff for staff in ctx.staff if staff.slot_id == slot_id and staff.working]
    if module is None or not holders:
        return ZERO_RESULT
    if stock is not None and room_type == "TRADING":
        ctx = replace(ctx, stock=MappingProxyType({**ctx.stock, slot_id: stock}))
    buffs = _table(BUILDING_DATA, "buffs")

    parts = []
    for staff in holders:
        for buff_id in staff.buff_ids:
            entry = module.FAMILIES.get(family_of(buff_id))
            if entry is None:
                continue
            params, error = _params(entry, buff_id, buffs[buff_id])
            if error is not None:
                continue
            try:
                contribution = entry.apply(ctx, staff, buff_id, params)
            except UnparsedBuff as error:
                _log_once(("apply", buff_id), "Base skill %s cannot be read: %s", buff_id, error)
                continue
            _check_contribution(buff_id, contribution)
            parts.append((staff, buff_id, contribution))
    parts = tuple(parts)

    for family_id, entry in module.POST_FAMILIES.items():
        for staff in holders:
            for buff_id in staff.buff_ids:
                if family_of(buff_id) != family_id:
                    continue
                params, error = _params(entry, buff_id, buffs[buff_id])
                if error is not None:
                    continue
                try:
                    changed = tuple(entry.apply(ctx, slot_id, staff, buff_id, params, parts))
                except UnparsedBuff as error:
                    _log_once(("apply", buff_id), "Base skill %s cannot be read: %s", buff_id, error)
                    continue
                for _, _, contribution in changed:
                    _check_contribution(buff_id, contribution)
                parts = changed

    contributions = [contribution for _, _, contribution in parts]
    return RoomResult(
        speed=round(sum(contribution.speed for contribution in contributions), 6) + 0.0,
        limit=sum(contribution.limit for contribution in contributions),
        room_morale=round(sum(contribution.room_morale for contribution in contributions), 6) + 0.0,
        orders=tuple(order for contribution in contributions for order in contribution.orders)
        if room_type == "TRADING" else (),
        parts=tuple((staff.inst_id, buff_id, contribution) for staff, buff_id, contribution in parts),
    )


def morale_deltas(ctx):
    kept = {staff.inst_id for staff in ctx.staff if staff.room_type in ROOM_MODULES}
    deltas = {}
    for slot_id, (room_type, _) in ctx.rooms.items():
        if room_type not in ROOM_MODULES:
            continue
        result = room_result(ctx, slot_id)
        if result.room_morale:
            for staff in ctx.staff:
                if staff.slot_id == slot_id:
                    deltas[staff.inst_id] = deltas.get(staff.inst_id, 0) + result.room_morale
        for _, _, contribution in result.parts:
            for inst_id, delta in contribution.morale:
                if inst_id in kept:
                    deltas[inst_id] = deltas.get(inst_id, 0) + delta
    rounded = {inst_id: round(delta, 6) for inst_id, delta in deltas.items()}
    return {inst_id: delta for inst_id, delta in rounded.items() if delta}


def morale_display(ctx, slot_id, *, running, multiplier):
    if slot_id not in ctx.rooms or ctx.rooms[slot_id][0] not in MORALE_ROOMS or not isfinite(multiplier):
        raise ValueError(f"No morale display for {slot_id}")
    room_type, level = ctx.rooms[slot_id]
    config = const_json_loader[BUILDING_DATA]
    cost = config["rooms"][room_type]["phases"][level - 1]["manpowerCost"]
    if not running:
        return {"base": -cost, "buff": 0}
    awake = sum(staff.working for staff in ctx.staff if staff.slot_id == slot_id)
    by_num = config["tradingManpowerCostByNum" if room_type == "TRADING" else "manufactManpowerCostByNum"]
    team = by_num[min(awake, len(by_num) - 1)]
    control = sum(staff.working for staff in ctx.staff if staff.slot_id == config["controlSlotId"])
    discount = control * config["controlData"]["basicCostBuff"]
    base = -(cost + team)
    room_wide = room_result(ctx, slot_id).room_morale
    return {"base": base, "buff": round(multiplier * (-(cost + discount + team) + room_wide)) - base}


def record_base_assignments(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    stored = extra.get(BASE_ASSIGNMENTS)
    if not isinstance(stored, dict):
        stored = {}
    records = {}
    for inst_id, (slot_id, index) in _seats(player_data["building"]).items():
        record = stored.get(inst_id)
        if _valid_record(record) and record[0] == slot_id and record[1] == index:
            records[inst_id] = list(record)
        else:
            records[inst_id] = [slot_id, index, timestamp]
    if records == extra.get(BASE_ASSIGNMENTS) or (not records and BASE_ASSIGNMENTS not in extra):
        return False
    if records:
        extra[BASE_ASSIGNMENTS] = records
    else:
        del extra[BASE_ASSIGNMENTS]
    return True


def term_names(term_id):
    terms = _table(GAMEDATA_CONST, "termDescriptionDict")
    description = terms.get(term_id, {}).get("description")
    if not isinstance(description, str):
        return None
    lines = description.split("\n")
    if len(lines) < 2 or not lines[0].startswith(GROUP_TERM_HEADER):
        return None
    return tuple(name.strip() for name in lines[1].split("、") if name.strip())


def term_members(term_id):
    names = term_names(term_id)
    if names is None:
        return None
    members = set()
    for name in names:
        found = chars_named(name)
        if not found:
            _log_once(("term-name", name), "Term %s names %s, who is not in the character table", term_id, name)
        members |= found
    return frozenset(members)


def _index_names(chars):
    by_name = {}
    for char_id, char in chars.items():
        if char_id.startswith("char_"):
            by_name.setdefault(char["name"], set()).add(char_id)
    return {name: frozenset(char_ids) for name, char_ids in by_name.items()}


def chars_named(name):
    return _cached("chars_named", _table(CHARACTER_TABLE), _index_names).get(name, frozenset())


def base_skill_overlay_items():
    from .opening_facilities import DIRECT_TRAINING_SKILLS
    from .opening_production import DIRECT_POWER_SPEED
    from .opening_workshop import DIRECT_BYPRODUCT_SKILLS

    buffs = _table(BUILDING_DATA, "buffs")
    room_names = {room_type: room["name"] for room_type, room in _table(BUILDING_DATA, "rooms").items()}
    module_names = [room_names[room_type] for room_type in ROOM_MODULES if room_type in room_names]
    direct = DIRECT_BYPRODUCT_SKILLS | DIRECT_TRAINING_SKILLS
    reasons = {}
    for buff_id, buff in buffs.items():
        room_type = buff["roomType"]
        family = family_of(buff_id)
        label = f"{room_names.get(room_type, room_type)}技能「{buff['buffName']}」"
        module = ROOM_MODULES.get(room_type)
        if module is not None:
            entries = [
                entry for registry in (module.FAMILIES, module.POST_FAMILIES, module.RESOURCE_FAMILIES)
                if (entry := registry.get(family)) is not None
            ]
            if not entries:
                reasons.setdefault(family, f"{label}尚未实现。")
            elif any(_params(entry, buff_id, buff)[1] is not None for entry in entries):
                reasons.setdefault(family, f"{label}的描述无法解析，已停用。")
        elif family not in direct and not DIRECT_POWER_SPEED.fullmatch(buff_id):
            affected = [name for name in module_names if name in buff.get("description", "")]
            if affected:
                reasons.setdefault(family, f"{label}对{'、'.join(affected)}的效果尚未实现。")
    return [{"id": f"base-skill:{family}", "state": "off", "reason": reasons[family]} for family in sorted(reasons)]


from . import opening_base_skills_manufacture, opening_base_skills_trading  # noqa: E402

ROOM_MODULES = {"TRADING": opening_base_skills_trading, "MANUFACTURE": opening_base_skills_manufacture}
