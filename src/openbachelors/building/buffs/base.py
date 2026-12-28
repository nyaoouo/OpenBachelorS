import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import cache, cached_property
from math import isfinite
from types import MappingProxyType

from ...const.filepath import BUILDING_DATA, CHAR_PATCH_TABLE, CHARACTER_TABLE, GAMEDATA_CONST
from ...registry import Entry, Registry
from ...util.const_json_loader import const_json_loader
from ...user.guide import mapping_items


logger = logging.getLogger(__name__)

BASE_ASSIGNMENTS = "opening_base_assignments"
GROUP_TERM_HEADER = "包含以下"
FORMULA_TYPES = {"作战记录": "F_EXP", "贵金属": "F_GOLD", "源石": "F_DIAMOND"}  # class names in the descriptions
# A morale term of x per hour as printed ("心情每小时消耗-0.1") is -100·x ap/s (+ == less drain).
AP_PER_MORALE = 100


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
class TrainingPlan:
    slot_id: str
    trainee: str
    char_id: str
    profession: str
    branch: str
    level: int  # the mastery being trained, 1-3


@dataclass(frozen=True)
class BaseSkillContext:
    timestamp: int
    staff: tuple[Staff, ...]
    rooms: Mapping[str, tuple[str, int]]
    formula: Mapping[str, str | None]
    running: Mapping[str, bool]
    stock: Mapping[str, int]
    counters: Mapping[str, float]
    plan: TrainingPlan | None
    exchange: bool
    board: frozenset[str]
    locks: Mapping[str, str]  # DORMITORY slot -> the operator its "single" recovery stays on

    @cached_property
    def remote(self):
        return remote_parts(self)


@dataclass(frozen=True)
class Contribution:
    speed: float = 0.0
    limit: int = 0
    room_morale: float = 0.0
    morale: tuple[tuple[str, float], ...] = ()
    orders: tuple[str, ...] = ()
    pooled: bool = False  # 同种效果取最高: of these, a room takes only the largest speed
    peaks: tuple[tuple[str, str, float], ...] = ()  # (inst_id, kind, ap/s): per operator and kind the largest applies
    single: tuple[str, float] | None = None  # (target inst_id, ap/s): per slot the largest applies
    alone: tuple[tuple[str, float], ...] = ()  # (inst_id, ap/s): replaces every other skill term of that operator
    clues: tuple[tuple[str, float], ...] = ()  # (kind, amount), MEETING only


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
class RemoteFamily:
    parse: Parse
    apply: Callable[[BaseSkillContext, Staff, str, object], tuple[tuple[str, Contribution], ...]]  # by slot id


@dataclass(frozen=True, kw_only=True)
class BaseSkill(Entry):
    """One base skill family; its id is the buff id without the bracket part."""

    room: str  # the room type it works in; in any other room type nothing below runs
    # in a room result, per skill of each working operator there: (ctx, owner, buff_id, params) -> Contribution
    effect: Family | None = None
    # after all effects of the room, in registration order: (ctx, slot_id, owner, buff_id, params, parts) -> parts
    post: PostFamily | None = None
    # when the context is built, by phase, per skill of each working operator:
    # (ctx, owner, buff_id, params) -> ((term, amount), ...)
    counters: tuple[ResourceFamily, ...] | None = None
    # on other rooms, per skill of each working operator: (ctx, owner, buff_id, params) -> ((slot_id, part), ...)
    remote: RemoteFamily | None = None
    # in a workshop craft, per skill of the working operator: (ctx, owner, buff_id, params) -> CraftEffect
    craft: Family | None = None


def _base_skills():
    from . import (
        control as buffs_control,
        dormitory,
        hire,
        manufacture,
        meeting,
        power,
        recycle,
        remote as buffs_remote,
        trading,
        training as buffs_training,
        workshop,
    )

    return (
        *buffs_control.ENTRIES,
        *dormitory.ENTRIES,
        *hire.ENTRIES,
        *manufacture.ENTRIES,
        *meeting.ENTRIES,
        *power.ENTRIES,
        *recycle.ENTRIES,
        *buffs_remote.ENTRIES,
        *trading.ENTRIES,
        *buffs_training.ENTRIES,
        *workshop.ENTRIES,
    )


BASE_SKILLS = Registry("base-skills", _base_skills)


@dataclass(frozen=True)
class RoomResult:
    speed: float
    limit: int
    room_morale: float
    orders: tuple[str, ...]
    parts: tuple[tuple[str, str, Contribution], ...]
    single: tuple[str, float] | None = None
    clues: tuple[tuple[str, float], ...] = ()


ZERO_RESULT = RoomResult(0.0, 0, 0.0, (), ())
DISPLAY_ROOMS = ("TRADING", "MANUFACTURE", "RECYCLE")  # the rooms morale_display serves
# Room records the context reads; reading any other one would add empty entries to the profile delta.
RECORD_ROOMS = ("TRADING", "MANUFACTURE", "HIRE", "MEETING", "RECYCLE", "DORMITORY")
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


@cache
def _skill_rooms():
    return frozenset(skill.room for skill in BASE_SKILLS)


def _skill(buff_id, room_type):
    """The base skill of a buff that works in this room type, else None."""
    skill = BASE_SKILLS.get(family_of(buff_id))
    return skill if skill is not None and skill.room == room_type else None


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
    single = (contribution.single,) if contribution.single is not None else ()
    values = (
        contribution.speed, contribution.limit, contribution.room_morale,
        *(value for _, value in (*contribution.morale, *contribution.alone, *contribution.clues, *single)),
        *(value for _, _, value in contribution.peaks),
    )
    for value in values:
        _check_number(buff_id, value)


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
    for slot_id, slot in mapping_items(building["roomSlots"]):
        if "charInstIds" not in slot:
            continue
        for index, inst in enumerate(slot["charInstIds"].copy()):
            if inst != -1:
                seats.setdefault(str(inst), (slot_id, index))
    return seats


def _running_plan(player_data, rooms):
    """The stored specialization of a built training room, finished but unsettled ones included."""
    from ..facilities import TRAINING

    extra = player_data.extra_save.save_obj
    for slot_id, training in extra.get(TRAINING, {}).items():
        if slot_id not in rooms or rooms[slot_id][0] != "TRAINING":
            continue
        char = player_data["troop"]["chars"][str(training["trainee"])]
        form = training["form"]
        node = char["tmpl"][form] if form else char
        definitions = const_json_loader[CHARACTER_TABLE]
        definition_id = form or char["charId"]
        if definition_id not in definitions:
            definitions = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        definition = definitions[definition_id]
        return TrainingPlan(
            slot_id=slot_id,
            trainee=str(training["trainee"]),
            char_id=char["charId"],
            profession=definition["profession"],
            branch=definition["subProfessionId"],
            level=node["skills"].copy()[training["skillIndex"]]["specializeLevel"] + 1,
        )
    return None


def _held_buffs(char, room_type):
    """The buff ids an operator holds in a room type, remembered per promotion and level."""
    from ..manufacture import active_production_skills

    known = _cached("held_buffs", _table(BUILDING_DATA), lambda table: {})
    key = char["charId"], char["evolvePhase"], char["level"], room_type
    if key not in known:
        skills = active_production_skills(const_json_loader[BUILDING_DATA], char, room_type)
        known[key] = tuple(buff_id for buff_id, _ in skills)
    return known[key]


def base_skill_context(player_data, timestamp, *, plan=None):
    from ..visit import active_info_share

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
    board = set()
    locks = {}
    for slot_id, slot in mapping_items(building["roomSlots"]):
        if "state" not in slot or slot["state"] != 2 or "roomId" not in slot:
            continue
        room_type = slot["roomId"]
        rooms[slot_id] = room_type, slot["level"]
        record = _stored_room(stored_rooms, room_type, slot_id) if room_type in RECORD_ROOMS else None
        has_state = record is not None and "state" in record
        if room_type in ("TRADING", "MANUFACTURE") or has_state:
            running[slot_id] = has_state and record["state"] == 1
        if room_type == "TRADING":
            stock[slot_id] = len(record["stock"]) if record is not None and "stock" in record else 0
        elif room_type == "MANUFACTURE":
            formula_id = record["formulaId"] if record is not None and "formulaId" in record else None
            known = formula_id and formula_id in formulas
            formula[slot_id] = formulas[formula_id]["formulaType"] if known else None
        elif room_type == "MEETING" and record is not None:
            board.update(record["board"].copy())
        elif room_type == "DORMITORY" and record is not None:
            target = record["buff"].copy()["apCost"]["single"]["target"]
            if target is not None:
                locks[slot_id] = str(target)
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
                # A dormitory lifts an operator over the threshold within a second, long before the next sync.
                working=(ap > threshold or room_type == "DORMITORY") and (room_type != "TRAINING" or index == 0),
                assigned_at=assignment[2] if seated else timestamp,
                buff_ids=_held_buffs(troop_char, room_type),
            ))
    if plan is None:
        plan = _running_plan(player_data, rooms)
    elif plan.slot_id not in rooms or rooms[plan.slot_id][0] != "TRAINING":
        raise ValueError(f"No training room at {plan.slot_id}")
    for slot_id, (room_type, _) in rooms.items():
        if room_type == "TRAINING":
            running[slot_id] = plan is not None and plan.slot_id == slot_id
    context = BaseSkillContext(
        timestamp=timestamp,
        staff=tuple(staff),
        rooms=MappingProxyType(rooms),
        formula=MappingProxyType(formula),
        running=MappingProxyType(running),
        stock=MappingProxyType(stock),
        counters=MappingProxyType({}),
        plan=plan,
        exchange=active_info_share(player_data, timestamp)[0] > 0,
        board=frozenset(board),
        locks=MappingProxyType(locks),
    )
    return replace(context, counters=MappingProxyType(_resource_counters(context)))


def _resource_counters(context):
    buffs = _table(BUILDING_DATA, "buffs")
    phases = sorted({family.phase for skill in BASE_SKILLS for family in skill.counters or ()})
    totals = {}
    for phase in phases:
        seen = replace(context, counters=MappingProxyType(dict(totals)))
        gained = {}
        for staff in context.staff:
            if not staff.working:
                continue
            for buff_id in staff.buff_ids:
                skill = _skill(buff_id, staff.room_type)
                if skill is None:
                    continue
                for entry in skill.counters or ():
                    if entry.phase != phase:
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


def facility_count(ctx, room_type):
    """Built rooms of a type, plus the virtual ones the counters add."""
    built = sum(kind == room_type for kind, _ in ctx.rooms.values())
    return built + int(ctx.counters.get(f"rooms:{room_type}", 0))


def extra_recruit_slots(ctx):
    """The recruit slots the office level adds; 0 without a built office."""
    return max(0, max((level for kind, level in ctx.rooms.values() if kind == "HIRE"), default=0) - 1)


def remote_parts(ctx):
    """(slot_id, owner, buff_id, contribution) of the working staff whose skills act on other rooms."""
    buffs = _table(BUILDING_DATA, "buffs")
    parts = []
    for staff in ctx.staff:
        if not staff.working:
            continue
        for buff_id in staff.buff_ids:
            skill = _skill(buff_id, staff.room_type)
            if skill is None or skill.remote is None:
                continue
            entry = skill.remote
            params, error = _params(entry, buff_id, buffs[buff_id])
            if error is not None:
                continue
            try:
                given = entry.apply(ctx, staff, buff_id, params)
            except UnparsedBuff as error:
                _log_once(("apply", buff_id), "Base skill %s cannot be read: %s", buff_id, error)
                continue
            for slot_id, contribution in given:
                _check_contribution(buff_id, contribution)
                if slot_id in ctx.rooms:
                    parts.append((slot_id, staff, buff_id, contribution))
    return parts


def outside_parts(ctx, slot_id):
    """The remote parts one slot receives; of the 同种效果取最高 speeds only the largest stays."""
    parts = [(staff, buff_id, part) for target, staff, buff_id, part in ctx.remote if target == slot_id]
    top = max((part for _, _, part in parts if part.pooled), key=lambda part: part.speed, default=None)
    return tuple(
        (staff, buff_id, replace(part, speed=0.0) if part.pooled and part is not top else part)
        for staff, buff_id, part in parts
    )


def room_result(ctx, slot_id, *, stock=None):
    if stock is not None and stock < 0:
        raise ValueError("stock must not be negative")
    if slot_id not in ctx.rooms:
        return ZERO_RESULT
    room_type = ctx.rooms[slot_id][0]
    if room_type not in _skill_rooms():
        return ZERO_RESULT
    holders = [staff for staff in ctx.staff if staff.slot_id == slot_id and staff.working]
    if stock is not None and room_type == "TRADING":
        ctx = replace(ctx, stock=MappingProxyType({**ctx.stock, slot_id: stock}))
    buffs = _table(BUILDING_DATA, "buffs")

    parts = []
    for staff in holders:
        for buff_id in staff.buff_ids:
            skill = _skill(buff_id, room_type)
            if skill is None or skill.effect is None:
                continue
            entry = skill.effect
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

    post_steps = ((skill.id, skill.post) for skill in BASE_SKILLS if skill.room == room_type and skill.post)
    for family_id, entry in post_steps:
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

    # After the post handlers: they read and zero only the operators of this room.
    parts += outside_parts(ctx, slot_id)
    contributions = [contribution for _, _, contribution in parts]
    return RoomResult(
        speed=round(sum(contribution.speed for contribution in contributions), 6) + 0.0,
        limit=sum(contribution.limit for contribution in contributions),
        room_morale=round(sum(contribution.room_morale for contribution in contributions), 6) + 0.0,
        orders=tuple(order for contribution in contributions for order in contribution.orders)
        if room_type == "TRADING" else (),
        parts=tuple((staff.inst_id, buff_id, contribution) for staff, buff_id, contribution in parts),
        single=_single(ctx, parts),
        clues=_clues(room_type, parts),
    )


def _single(ctx, parts):
    """The largest "single" term aimed at a seated operator; ties go to the lower seat of the owner."""
    seated = {staff.inst_id for staff in ctx.staff}
    offers = [
        (part.single[1], -owner.index, part.single)
        for owner, _, part in parts if part.single is not None and part.single[0] in seated
    ]
    return max(offers, key=lambda offer: offer[:2])[2] if offers else None


def _clues(room_type, parts):
    tokens = tuple((buff_id, token) for _, buff_id, part in parts for token in part.clues)
    if not tokens:
        return ()
    from ..meeting import CLUE_TYPES

    known = set()
    if room_type == "MEETING":
        typed = (f"{kind}:{clue_type}" for kind in ("team", "flag", "must") for clue_type in CLUE_TYPES)
        known = {"missing", "owned", "boost", *typed}
    for buff_id, (kind, _) in tokens:
        if kind not in known:
            _log_once(("clue", buff_id, kind), "Base skill %s gives an unusable clue token %s", buff_id, kind)
    return tuple(token for _, token in tokens if token[0] in known)


def morale_deltas(ctx):
    totals = {}
    peaks = {}
    alone = {}

    def add(inst_id, delta):
        totals[inst_id] = totals.get(inst_id, 0) + delta

    for slot_id, (room_type, _) in ctx.rooms.items():
        if room_type not in _skill_rooms():
            continue
        result = room_result(ctx, slot_id)
        if result.room_morale:
            for staff in ctx.staff:
                if staff.slot_id == slot_id:
                    add(staff.inst_id, result.room_morale)
        if result.single is not None:
            add(*result.single)
        for _, _, contribution in result.parts:
            for inst_id, delta in contribution.morale:
                add(inst_id, delta)
            for inst_id, kind, delta in contribution.peaks:
                peaks[inst_id, kind] = max(delta, peaks.get((inst_id, kind), delta))
            for inst_id, delta in contribution.alone:
                alone[inst_id] = max(delta, alone.get(inst_id, delta))
    for (inst_id, _), delta in peaks.items():
        add(inst_id, delta)
    totals.update(alone)
    seated = {staff.inst_id for staff in ctx.staff if staff.room_type in _skill_rooms()}
    rounded = {inst_id: round(delta, 6) for inst_id, delta in totals.items() if inst_id in seated}
    return {inst_id: delta for inst_id, delta in rounded.items() if delta}


def morale_display(ctx, slot_id, *, running, multiplier):
    if slot_id not in ctx.rooms or ctx.rooms[slot_id][0] not in DISPLAY_ROOMS or not isfinite(multiplier):
        raise ValueError(f"No morale display for {slot_id}")
    room_type, level = ctx.rooms[slot_id]
    config = const_json_loader[BUILDING_DATA]
    cost = config["rooms"][room_type]["phases"][level - 1]["manpowerCost"]
    if not running:
        return {"base": -cost, "buff": 0}
    awake = sum(staff.working for staff in ctx.staff if staff.slot_id == slot_id)
    team = 0
    if room_type != "RECYCLE":
        by_num = config["tradingManpowerCostByNum" if room_type == "TRADING" else "manufactManpowerCostByNum"]
        team = by_num[min(awake, len(by_num) - 1)]
    control = sum(staff.working for staff in ctx.staff if staff.slot_id == config["controlSlotId"])
    discount = control * config["controlData"]["basicCostBuff"]
    base = -(cost + team)
    result = room_result(ctx, slot_id)
    seated = {staff.inst_id for staff in ctx.staff if staff.slot_id == slot_id}
    # The "others" term is per operator, but the same for everyone it reaches in a room.
    others = max((
        delta for _, _, part in result.parts for inst_id, kind, delta in part.peaks
        if kind == "others" and inst_id in seated
    ), default=0)
    room_wide = result.room_morale + others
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


# Local operators come and go in the same table object.
const_json_loader.local_operator.watchers.append(lambda: _CACHES.pop("chars_named", None))


def base_skill_overlay_items():
    buffs = _table(BUILDING_DATA, "buffs")
    room_names = {room_type: room["name"] for room_type, room in _table(BUILDING_DATA, "rooms").items()}
    reasons = {}
    for buff_id, buff in buffs.items():
        room_type = buff["roomType"]
        family = family_of(buff_id)
        label = f"{room_names.get(room_type, room_type)}技能「{buff['buffName']}」"
        skill = _skill(buff_id, room_type)
        entries = [
            entry for entry in (skill.effect, skill.post, *(skill.counters or ()), skill.remote, skill.craft)
            if entry is not None
        ] if skill else []
        if not entries:
            reasons.setdefault(family, f"{label}尚未实现。")
        elif any(_params(entry, buff_id, buff)[1] is not None for entry in entries):
            reasons[family] = f"{label}的描述无法解析，已停用。"
    return [{"id": f"base-skill:{family}", "state": "off", "reason": reasons[family]} for family in sorted(reasons)]
