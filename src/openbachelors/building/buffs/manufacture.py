import re
from dataclasses import dataclass, replace
from math import floor
from typing import NamedTuple

from ...const.filepath import BUILDING_DATA, GAMEDATA_CONST
from ...util.const_json_loader import const_json_loader
from .base import (
    FORMULA_TYPES, BaseSkill, Contribution, Family, PostFamily, ResourceFamily, UnparsedBuff, chars_named,
    facility_count, term_members, term_names,
)


MORALE_UNIT = 100  # ap/s per morale/h, the unit of workforce_rates
# 〔本地近似〕 zeroing exempt set: the "根据设施数量提供加成" families (PRTS INFO note on 流程优化, 17-1 finding 10)
# manu_prod_spd_bd is exempt only for the 工程机器人 buffs (机械辅助): SBX L410-L414 groups them with the facility-level skills.
ZERO_EXEMPT = frozenset({
    "manu_prod_spd&power", "manu_prod_spd&manu", "manu_prod_spd&trade",
    "manu_prod_spd_train&lv", "manu_formula_spd&dorm&lv", "manu_token_prod_spd",
})
EXEMPT_TERMS = frozenset({"cc.bd_malist"})  # counter terms whose manu_prod_spd_bd buffs are exempt too
CONNECTORS = frozenset({"ELEVATOR", "CORRIDOR"})  # slots that are not facilities
_UP_DOWN = r"<@cc\.v(?:up|down)>"
_PCT = rf"{_UP_DOWN}([+-]?\d+(?:\.\d+)?)%</>"
_INT = rf"{_UP_DOWN}([+-]?\d+)</>"
_DEC = rf"{_UP_DOWN}([+-]?\d+(?:\.\d+)?)</>"
_SPEED = (rf"生产力{_PCT}", rf"{_PCT}的?生产力")
_GATE = re.compile(rf"<@cc\.kw>({'|'.join(FORMULA_TYPES)})</>类配方(时?)")
_TERM = re.compile(r"<\$(cc\.[\w.]+)>")


class Counted(NamedTuple):
    speed: float
    limit: int
    unit: int
    term: str
    per_speed: float
    per_limit: int


@dataclass(frozen=True)
class Rule:
    speed: float = 0.0  # a flat part, or the rate per counted unit
    extra: float = 0.0  # a second speed term (group partner, member count)
    limit: int = 0
    morale: float = 0.0  # ap/s, + == consumes less; owner only, per counted unit when counted
    cap: float = 0  # the largest count, or the speed cap
    gate: str | None = None
    gate_all: bool = False  # the gate also holds the limit and morale parts
    term: str = ""
    name: str = ""  # a named partner, met in `room` or else in the owner's slot
    room: str = ""


def _family(buff_id):
    return buff_id.split("[", 1)[0]


def _buffs():
    return const_json_loader[BUILDING_DATA]["buffs"].json_obj


def exempt(buff_id):
    """Whether a part is spared by the zeroing skills: the family set, or 机械辅助 by its counter term."""
    if _family(buff_id) in ZERO_EXEMPT:
        return True
    if _family(buff_id) != "manu_prod_spd_bd":
        return False
    return any(term in EXEMPT_TERMS for term in _TERM.findall(_buffs()[buff_id]["description"]))


def _search(buff_id, pattern, text):
    found = re.search(pattern, text)
    if found is None:
        raise UnparsedBuff(f"{buff_id}: no match for {pattern}")
    return found


def _fraction(value):
    return round(float(value) / 100, 6)


def _morale(value):
    return round(-float(value) * MORALE_UNIT, 6) + 0.0


def _speed(buff_id, text):
    for pattern in _SPEED:
        found = re.search(pattern, text)
        if found:
            return _fraction(found[1])
    raise UnparsedBuff(f"{buff_id}: no speed term")


def _gate(buff_id, text):
    found = _GATE.search(text)
    if found is None and "类配方" in text:
        raise UnparsedBuff(f"{buff_id}: unknown formula class")
    return (FORMULA_TYPES[found[1]], bool(found[2])) if found else (None, False)


def _group(buff_id, text):
    term = _search(buff_id, _TERM, text)[1]
    if term_members(term) is None:
        raise UnparsedBuff(f"{buff_id}: {term} is not a member list")
    return term


def _on(ctx, owner, gate):
    return gate is None or ctx.formula.get(owner.slot_id) == gate


def _contribution(owner, speed=0.0, limit=0, morale=0.0):
    return Contribution(
        speed=round(speed, 6), limit=limit, morale=((owner.inst_id, round(morale, 6)),) if morale else (),
    )


def _slot_staff(ctx, slot_id):
    return [staff for staff in ctx.staff if staff.slot_id == slot_id]


def _in_base(ctx, members, *, rested=False):
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    return sum(
        staff.char_id in members and (not rested or staff.ap > threshold)
        for staff in ctx.staff if staff.room_type != "PRIVATE"
    )


def _rooms(ctx, room_type):
    return [level for kind, level in ctx.rooms.values() if kind == room_type]


def _holds(ctx, slot_id, family):
    return any(
        _family(buff_id) == family
        for staff in _slot_staff(ctx, slot_id) if staff.working for buff_id in staff.buff_ids
    )


# T1: flat parts of the holder's own station

def parse_flat(buff_id, buff):
    text = buff["description"]
    speed = next((_fraction(found[1]) for pattern in _SPEED if (found := re.search(pattern, text))), None)
    limit = re.search(rf"仓库容量上限{_INT}", text)
    morale = re.search(rf"心情每小时消耗{_DEC}", text)
    if speed is None and limit is None and morale is None:
        raise UnparsedBuff(f"{buff_id}: no flat term")
    gate, gate_all = _gate(buff_id, text)
    return Rule(
        speed=speed or 0.0, limit=int(limit[1]) if limit else 0, morale=_morale(morale[1]) if morale else 0.0,
        gate=gate, gate_all=gate_all,
    )


def apply_flat(ctx, owner, buff_id, rule):
    on = _on(ctx, owner, rule.gate)
    speed, limit = (rule.speed, rule.limit) if on else (0.0, 0)
    return _contribution(owner, speed, limit, rule.morale if on or not rule.gate_all else 0.0)


def parse_cost(buff_id, buff):
    return _morale(_search(buff_id, rf"心情每小时消耗{_DEC}", buff["description"])[1])


def apply_cost(ctx, owner, buff_id, room_morale):
    return Contribution(room_morale=room_morale)


def parse_none(buff_id, buff):
    return None


def apply_nothing(ctx, owner, buff_id, params):
    return Contribution()


# T2 direct: the owner's own morale and seating time

def parse_reduce(buff_id, buff):
    found = _search(
        buff_id, rf"生产力{_PCT}，自身每有<@cc\.kw>(\d+)</>点<\$cc\.bd\.costdrop><@cc\.kw>心情落差</></>，生产力{_PCT}",
        buff["description"],
    )
    return _fraction(found[1]), int(found[2]), _fraction(found[3])


def morale_gap(ctx, owner):
    from ..workforce import MAX_MORALE

    return MAX_MORALE - owner.ap


def apply_reduce(ctx, owner, buff_id, params):
    base, step, drop = params
    factor = const_json_loader[BUILDING_DATA]["manpowerDisplayFactor"]
    return _contribution(owner, base + drop * (morale_gap(ctx, owner) // (step * factor)))


def parse_gap_bonus(buff_id, buff):
    found = _search(buff_id, rf"大于<@cc\.kw>(\d+)</>时，生产力{_PCT}，仓库容量{_INT}", buff["description"])
    return int(found[1]), _fraction(found[2]), int(found[3])


def apply_gap_bonus(ctx, owner, buff_id, params):
    gap, speed, limit = params
    if morale_gap(ctx, owner) > gap * const_json_loader[BUILDING_DATA]["manpowerDisplayFactor"]:
        return _contribution(owner, speed, limit)
    return Contribution()


def parse_addition(buff_id, buff):
    text = buff["description"]
    return (
        round(buff["efficiency"] / 100, 6), _fraction(_search(buff_id, rf"每小时{_PCT}", text)[1]),
        _fraction(_search(buff_id, rf"最终达到{_PCT}", text)[1]),
    )


def apply_addition(ctx, owner, buff_id, params):
    first, step, cap = params
    hours = max(0, ctx.timestamp - owner.assigned_at) // 3600  # 〔本地近似〕 manu_prod_spd_addition: whole hours
    return _contribution(owner, min(cap, first + step * hours))


def parse_stint(buff_id, buff):
    found = _search(buff_id, rf"单次工作时长达到<@cc\.vup>(\d+)</>小时，生产力{_PCT}", buff["description"])
    return int(found[1]) * 3600, _fraction(found[2])


def apply_stint(ctx, owner, buff_id, params):
    seconds, speed = params
    # 〔本地近似〕 manu_prod_cost_min: the stint is the time since seating
    return _contribution(owner, speed if ctx.timestamp - owner.assigned_at >= seconds else 0.0)


# T2 direct: groups, partners and other rooms

def parse_sees(buff_id, buff):
    text = buff["description"]
    return Rule(
        speed=_speed(buff_id, text), extra=_fraction(_search(buff_id, rf"额外{_PCT}", text)[1]),
        cap=int(_search(buff_id, r"最多<@cc\.kw>(\d+)</>名", text)[1]), term=_group(buff_id, text),
    )


def apply_sees(ctx, owner, buff_id, rule):
    # 〔本地近似〕 manu_prod_spd&bd: the owner and tired members count, in any non-PRIVATE slot
    count = min(rule.cap, _in_base(ctx, term_members(rule.term)))
    return _contribution(owner, rule.speed + rule.extra * count)


def parse_fraction(buff_id, buff):
    text = buff["description"]
    return Rule(speed=_speed(buff_id, text), term=_group(buff_id, text))


def apply_fraction(ctx, owner, buff_id, rule):
    members = term_members(rule.term)
    return _contribution(owner, rule.speed * sum(staff.char_id in members for staff in _slot_staff(ctx, owner.slot_id)))


def parse_cost_bd(buff_id, buff):
    text = buff["description"]
    gate, _ = _gate(buff_id, text)
    morale = re.search(rf"心情每小时消耗{_DEC}", text)
    return Rule(
        speed=_speed(buff_id, text), morale=_morale(morale[1]) if morale else 0.0, gate=gate,
        cap=int(_search(buff_id, r"最多<@cc\.kw>(\d+)</>名", text)[1]), term=_group(buff_id, text),
    )


def apply_cost_bd(ctx, owner, buff_id, rule):
    # PRTS 后勤技能的特殊联动 revid 439623: 挑大梁 and 造价高昂 do not count tired operators.
    # 〔本地近似〕 manu_formula_spd&cost_bd: the owner counts; the morale term is -0.15 x n
    count = min(rule.cap, _in_base(ctx, term_members(rule.term), rested=True))
    return _contribution(owner, rule.speed * count if _on(ctx, owner, rule.gate) else 0.0, morale=rule.morale * count)


def parse_token(buff_id, buff):
    text = buff["description"]
    return Rule(speed=_speed(buff_id, text), gate=_gate(buff_id, text)[0], term=_group(buff_id, text))


def apply_token(ctx, owner, buff_id, rule):
    # 〔本地近似〕 manu_token_prod_spd: tired 作业平台 count
    members = term_members(rule.term)
    count = sum(staff.char_id in members for staff in ctx.staff if staff.room_type == "POWER")
    return _contribution(owner, rule.speed * count if _on(ctx, owner, rule.gate) else 0.0)


def parse_partner(buff_id, buff):
    text = buff["description"]
    name = _search(buff_id, r"(?:当与|若)<@cc\.kw>([^<]+)</>在", text)[1]
    if not chars_named(name):
        raise UnparsedBuff(f"{buff_id}: {name} is not in the character table")
    room = "TRADING" if "在贸易站" in text else ""
    return Rule(speed=_speed(buff_id, text), gate=_gate(buff_id, text)[0], name=name, room=room)


def apply_partner(ctx, owner, buff_id, rule):
    named = chars_named(rule.name)
    seats = _slot_staff(ctx, owner.slot_id)
    if rule.room:
        seats = [seat for seat in ctx.staff if seat.room_type == rule.room]
    present = any(seat.char_id in named for seat in seats if seat.inst_id != owner.inst_id)
    return _contribution(owner, rule.speed if present and _on(ctx, owner, rule.gate) else 0.0)


def parse_leader(buff_id, buff):
    text = buff["description"]
    gate = _gate(buff_id, text)[0]
    if "额外" not in text:
        return Rule(speed=_speed(buff_id, text), gate=gate)
    return Rule(speed=_speed(buff_id, text), extra=_fraction(_search(buff_id, rf"额外{_PCT}", text)[1]), gate=gate,
                term=_group(buff_id, text))


def apply_leader(ctx, owner, buff_id, rule):
    if not _on(ctx, owner, rule.gate):
        return Contribution()
    members = term_members(rule.term) if rule.term else frozenset()
    seats = _slot_staff(ctx, owner.slot_id)
    partner = any(seat.char_id in members for seat in seats if seat.inst_id != owner.inst_id)
    return _contribution(owner, rule.speed + (rule.extra if partner else 0.0))


def parse_per_room(buff_id, buff):
    text = buff["description"]
    cap = re.search(rf"最多{_PCT}", text)
    return Rule(speed=_speed(buff_id, text), cap=_fraction(cap[1]) if cap else 0.0, gate=_gate(buff_id, text)[0])


def apply_per_trade(ctx, owner, buff_id, rule):
    return _contribution(owner, rule.speed * len(_rooms(ctx, "TRADING")) if _on(ctx, owner, rule.gate) else 0.0)


def apply_per_dorm_level(ctx, owner, buff_id, rule):
    return _contribution(owner, rule.speed * sum(_rooms(ctx, "DORMITORY")) if _on(ctx, owner, rule.gate) else 0.0)


def apply_per_training_level(ctx, owner, buff_id, rule):
    return _contribution(owner, min(rule.cap, rule.speed * sum(_rooms(ctx, "TRAINING"))))


# T2 post: skill classes

def parse_class(buff_id, buff):
    term = _search(buff_id, _TERM, buff["description"])[1]
    if term_names(term) is None:
        raise UnparsedBuff(f"{buff_id}: {term} is not a skill class")
    return term


def parse_class_change(buff_id, buff):
    text = buff["description"]
    sources = tuple(_TERM.findall(text))
    label = _search(buff_id, r"视作<@cc\.kw>(.+?)</>技能", text)[1]
    terms = const_json_loader[GAMEDATA_CONST]["termDescriptionDict"].json_obj
    targets = [term for term, entry in terms.items() if entry["termName"] == f"{label}技能"]
    if not sources or len(targets) != 1 or any(term_names(term) is None for term in sources + (targets[0],)):
        raise UnparsedBuff(f"{buff_id}: the reclassified skill classes cannot be read")
    return sources, targets[0]


def class_count(ctx, slot_id, term):
    names = set(term_names(term))
    buffs = _buffs()
    holders = [staff for staff in _slot_staff(ctx, slot_id) if staff.working]
    for staff in holders:
        for buff_id in staff.buff_ids:
            if _family(buff_id) == "manu_skill_change":
                sources, target = parse_class_change(buff_id, buffs[buff_id])
                if target == term:  # 〔本地近似〕 manu_skill_change: adds the target class, keeps the original
                    names.update(name for source in sources for name in term_names(source))
    # 〔本地近似〕 manu_skill_spd1, manu_skill_limit: the owner's own skill counts, a 金属工艺 skill counts on any formula
    return sum(buffs[buff_id]["buffName"] in names for staff in holders for buff_id in staff.buff_ids)


def parse_class_speed(buff_id, buff):
    return parse_class(buff_id, buff), _fraction(_search(buff_id, rf"为自身{_PCT}的生产力", buff["description"])[1])


def apply_class_speed(ctx, slot_id, owner, buff_id, params, parts):
    term, per = params
    return parts + ((owner, buff_id, _contribution(owner, per * class_count(ctx, slot_id, term))),)


def parse_class_limit(buff_id, buff):
    return parse_class(buff_id, buff), int(_search(buff_id, rf"为自身{_INT}的仓库上限容量", buff["description"])[1])


def apply_class_limit(ctx, slot_id, owner, buff_id, params, parts):
    term, per = params
    return parts + ((owner, buff_id, _contribution(owner, limit=per * class_count(ctx, slot_id, term))),)


# T2 post: speed read from the capacity or the speed of the others

def capacity_gains(parts):
    gains = {}
    for staff, _, contribution in parts:
        gains[staff.inst_id] = gains.get(staff.inst_id, 0) + contribution.limit
    return [max(0, gain) for gain in gains.values()]  # the editor note: the final gain per operator, at least +0 %


def parse_variable(buff_id, buff):
    return _fraction(_search(buff_id, rf"提供{_PCT}生产力", buff["description"])[1])


def apply_variable(ctx, slot_id, owner, buff_id, per_cell, parts):
    if _holds(ctx, slot_id, "manu_prod_spd_variable3"):  # 大就是好！ takes priority and 回收利用 gives nothing
        return parts
    return parts + ((owner, buff_id, _contribution(owner, per_cell * sum(capacity_gains(parts)))),)


def parse_variable3(buff_id, buff):
    found = _search(
        buff_id, rf"提升{_UP_DOWN}(\d+)</>格以下的，每格仓库容量提供{_PCT}生产力；提升大于{_UP_DOWN}\1</>格的，每格仓库容量提供{_PCT}",
        buff["description"],
    )
    return int(found[1]), _fraction(found[2]), _fraction(found[3])


def apply_variable3(ctx, slot_id, owner, buff_id, params, parts):
    threshold, low, high = params
    # 〔本地近似〕 manu_prod_spd_variable3: above 16, 3 % applies to the whole increase
    speed = sum(gain * (low if gain <= threshold else high) for gain in capacity_gains(parts))
    return parts + ((owner, buff_id, _contribution(owner, speed)),)


def parse_variable2(buff_id, buff):
    found = _search(
        buff_id, rf"其他干员提供的每{_PCT}生产力（[^）]*），额外提供{_PCT}生产力，最多提供{_PCT}生产力", buff["description"],
    )
    return _fraction(found[1]), _fraction(found[2]), _fraction(found[3])


def apply_variable2(ctx, slot_id, owner, buff_id, params, parts):
    unit, bonus, cap = params
    # 〔本地近似〕 manu_prod_spd_variable2: the others' speed without the basic term and the exempt parts, floor form
    others = round(sum(
        contribution.speed for staff, part_id, contribution in parts
        if staff.inst_id != owner.inst_id and not exempt(part_id)
    ), 6)
    return parts + ((owner, buff_id, _contribution(owner, min(cap, bonus * floor(round(others / unit, 6))))),)


# T2 post: zeroing and morale

def zero_others(parts, owner):
    return tuple(
        (staff, part_id, replace(contribution, speed=0.0))
        if staff.inst_id != owner.inst_id and not exempt(part_id) and contribution.speed
        else (staff, part_id, contribution)
        for staff, part_id, contribution in parts
    )


def parse_power(buff_id, buff):
    return _speed(buff_id, buff["description"])


def apply_power(ctx, slot_id, owner, buff_id, per_station, parts):
    # 〔本地近似〕 manu_prod_spd&power: every built power station counts, staffed or not
    gained = _contribution(owner, per_station * facility_count(ctx, "POWER"))
    return zero_others(parts, owner) + ((owner, buff_id, gained),)


def parse_crew(buff_id, buff):
    text = buff["description"]
    speed = re.search(rf"{_PCT}生产力", text)
    return Rule(
        speed=_fraction(speed[1]) if speed else 0.0,
        limit=int(_search(buff_id, rf"仓库容量上限{_INT}", text)[1]),
    )


def apply_crew(ctx, slot_id, owner, buff_id, rule, parts):
    # 〔本地近似〕 manu_prod_spd&manu: every staffed operator of the slot counts, the owner and tired ones included
    count = len(_slot_staff(ctx, slot_id))
    return zero_others(parts, owner) + ((owner, buff_id, _contribution(owner, rule.speed * count, rule.limit * count)),)


def apply_cost_all(ctx, slot_id, owner, buff_id, params, parts):
    # 〔本地近似〕 manu_cost_all: drops the self-targeted morale terms of both signs, keeps the room-wide terms
    return tuple(
        (staff, part_id, replace(contribution, morale=())) if contribution.morale else (staff, part_id, contribution)
        for staff, part_id, contribution in parts
    )


# T3: base resources

def parse_perception(buff_id, buff):
    from .trading import parse_perception as parse  # a top-level import is circular via the engine

    return parse(buff_id, buff)


def produce_perception(ctx, owner, buff_id, perception):
    from .trading import produce_perception as produce

    return produce(ctx, owner, buff_id, perception)


def convert_perception(ctx, owner, buff_id, perception):
    from .trading import convert_perception as convert

    return convert(ctx, owner, buff_id, perception)


def parse_bd_to_bd(buff_id, buff):
    found = _search(
        buff_id, rf"每{_UP_DOWN}(\d+)</>点<\$(cc\.[\w.]+)>.*?转化为{_UP_DOWN}(\d+)</>点<\$(cc\.[\w.]+)>",
        buff["description"],
    )
    return int(found[1]), found[2], int(found[3]), found[4]


def produce_bd_to_bd(ctx, owner, buff_id, params):
    step, source, ratio, target = params
    # 〔本地近似〕 every 5 点 of 人间烟火 gives 1 点, by floor.
    return ((target, ratio * floor(ctx.counters.get(source, 0) / step)),)


def parse_counted(buff_id, buff):
    head, _, tail = buff["description"].partition("每有")
    each = _search(buff_id, r"(\d+)(?:</>)?[^<$\d]{0,2}<\$(cc\.[\w.]+)>", tail)
    gained = tail.partition("则")[2]
    speed, limit = re.search(rf"生产力{_PCT}", gained), re.search(rf"仓库容量上限{_INT}", gained)
    if speed is None and limit is None:
        raise UnparsedBuff(f"{buff_id}: no counter term")
    flat_speed, flat_limit = re.search(rf"生产力{_PCT}", head), re.search(rf"仓库容量上限{_INT}", head)
    return Counted(
        speed=_fraction(flat_speed[1]) if flat_speed else 0.0, limit=int(flat_limit[1]) if flat_limit else 0,
        unit=int(each[1]), term=each[2], per_speed=_fraction(speed[1]) if speed else 0.0,
        per_limit=int(limit[1]) if limit else 0,
    )


def apply_counted(ctx, owner, buff_id, counted):
    # 〔本地近似〕 each counter point steps by floor.
    steps = floor(ctx.counters.get(counted.term, 0) / counted.unit)
    return _contribution(
        owner, counted.speed + counted.per_speed * steps, counted.limit + counted.per_limit * steps,
    )


def parse_constr(buff_id, buff):
    text = buff["description"]
    per_level = int(_search(buff_id, rf"每级{_UP_DOWN}\+?(\d+)</>", text)[1])
    return per_level, int(_search(buff_id, rf"上限{_UP_DOWN}(\d+)</>", text)[1]), _search(buff_id, _TERM, text)[1]


def produce_constr(ctx, owner, buff_id, params):
    per_level, cap, term = params
    # 〔本地近似〕 manu_constrLv: every state-2 slot except 活动室 and the connectors (电梯间, 走廊).
    levels = sum(level for kind, level in ctx.rooms.values() if kind != "PRIVATE" and kind not in CONNECTORS)
    return ((term, min(cap, per_level * levels)),)


def parse_counter_speed(buff_id, buff):
    text = buff["description"]
    found = _search(buff_id, rf"每{_UP_DOWN}(\d+)</>[个点]", text)
    return Rule(speed=_speed(buff_id, text), cap=int(found[1]), term=_search(buff_id, _TERM, text)[1])


def apply_counter_speed(ctx, owner, buff_id, rule):
    return _contribution(owner, rule.speed * floor(ctx.counters.get(rule.term, 0) / rule.cap))


ENTRIES = (
    *(
        BaseSkill(id=family, room="MANUFACTURE", effect=Family(parse_flat, apply_flat))
        for family in (
            "manu_prod_spd", "manu_prod_spd&limit", "manu_prod_limit&cost", "manu_prod_spd&limit&cost",
            "manu_formula_spd", "manu_formula_spd&limit&cost", "manu_formula_spd&cost", "manu_formula_cost",
            "manu_formula_limit",
        )
    ),
    BaseSkill(id="manu_cost", room="MANUFACTURE", effect=Family(parse_cost, apply_cost)),
    BaseSkill(id="manu_skill_change", room="MANUFACTURE", effect=Family(parse_class_change, apply_nothing)),
    BaseSkill(id="manu_prod_spd_addition", room="MANUFACTURE", effect=Family(parse_addition, apply_addition)),
    BaseSkill(id="manu_prod_cost_min", room="MANUFACTURE", effect=Family(parse_stint, apply_stint)),
    BaseSkill(id="manu_prod_spd_reduce", room="MANUFACTURE", effect=Family(parse_reduce, apply_reduce)),
    BaseSkill(id="manu_prod_spd_addition&cost", room="MANUFACTURE", effect=Family(parse_gap_bonus, apply_gap_bonus)),
    BaseSkill(id="manu_prod_spd&bd", room="MANUFACTURE", effect=Family(parse_sees, apply_sees)),
    BaseSkill(id="manu_prod_spd&fraction", room="MANUFACTURE", effect=Family(parse_fraction, apply_fraction)),
    BaseSkill(id="manu_formula_spd&cost_bd", room="MANUFACTURE", effect=Family(parse_cost_bd, apply_cost_bd)),
    BaseSkill(id="manu_token_prod_spd", room="MANUFACTURE", effect=Family(parse_token, apply_token)),
    BaseSkill(id="manu_prod_spd_double", room="MANUFACTURE", effect=Family(parse_partner, apply_partner)),
    BaseSkill(id="manu_formula_spd_P", room="MANUFACTURE", effect=Family(parse_partner, apply_partner)),
    BaseSkill(id="manu_formula_spd&bd", room="MANUFACTURE", effect=Family(parse_leader, apply_leader)),
    BaseSkill(id="manu_prod_spd&trade", room="MANUFACTURE", effect=Family(parse_per_room, apply_per_trade)),
    BaseSkill(id="manu_formula_spd&dorm&lv", room="MANUFACTURE", effect=Family(parse_per_room, apply_per_dorm_level)),
    BaseSkill(id="manu_prod_bd", room="MANUFACTURE", effect=Family(parse_counted, apply_counted)),
    BaseSkill(id="manu_prod_spd&limit&bd", room="MANUFACTURE", effect=Family(parse_counted, apply_counted)),
    BaseSkill(id="manu_prod_spd_bd", room="MANUFACTURE", effect=Family(parse_counter_speed, apply_counter_speed)),
    BaseSkill(id="manu_prod_spd_train&lv", room="MANUFACTURE", effect=Family(parse_per_room, apply_per_training_level)),
    # K14: the order of the post steps is the evaluation order
    BaseSkill(id="manu_skill_spd1", room="MANUFACTURE", post=PostFamily(parse_class_speed, apply_class_speed)),
    BaseSkill(id="manu_skill_limit", room="MANUFACTURE", post=PostFamily(parse_class_limit, apply_class_limit)),
    BaseSkill(id="manu_prod_spd_variable3", room="MANUFACTURE", post=PostFamily(parse_variable3, apply_variable3)),
    BaseSkill(id="manu_prod_spd_variable", room="MANUFACTURE", post=PostFamily(parse_variable, apply_variable)),
    BaseSkill(id="manu_prod_spd_variable2", room="MANUFACTURE", post=PostFamily(parse_variable2, apply_variable2)),
    BaseSkill(id="manu_prod_spd&power", room="MANUFACTURE", post=PostFamily(parse_power, apply_power)),
    BaseSkill(id="manu_prod_spd&manu", room="MANUFACTURE", post=PostFamily(parse_crew, apply_crew)),
    BaseSkill(id="manu_cost_all", room="MANUFACTURE", post=PostFamily(parse_none, apply_cost_all)),
    BaseSkill(id="manu_constrLv", room="MANUFACTURE", counters=(ResourceFamily(0, parse_constr, produce_constr),)),
    BaseSkill(
        id="manu_prod_spd_bd_n1", room="MANUFACTURE",
        counters=(
            ResourceFamily(0, parse_perception, produce_perception),
            ResourceFamily(2, parse_perception, convert_perception),
        ),
    ),
    BaseSkill(id="manu_bd_to_bd", room="MANUFACTURE", counters=(ResourceFamily(1, parse_bd_to_bd, produce_bd_to_bd),)),
)
