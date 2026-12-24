import re
from collections import namedtuple
from dataclasses import replace
from math import floor

from ...const.filepath import BUILDING_DATA, GAMEDATA_CONST
from ...util.const_json_loader import const_json_loader
from .base import (
    AP_PER_MORALE,
    BaseSkill,
    Contribution,
    Family,
    PostFamily,
    ResourceFamily,
    UnparsedBuff,
    chars_named,
    family_of,
    outside_parts,
    term_members,
    term_names,
)


TAG = re.compile(r"(?:<\$([\w.]+)>)?<@cc\.(\w+)>([^<]*)</>")
NESTED_TERM = re.compile(r"(<@cc\.\w+>)(<\$[\w.]+>)")
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?%?")
# PRTS 后勤技能的特殊联动 revid 439623: 可露希尔's order efficiency is not recognised by 孑 and 雪雉.
UNRECOGNISED = frozenset({"trade_ord_closure"})

TERM = re.compile(r"<\$(cc\.[\w.]+)>")
FLOW = "cc.t.flow_gold"
# PRTS 罗德岛基建/贸易站 revid 448466: 违约 means fewer than 4 赤金, 龙舌兰's bonus needs more than 3.
VIOLATED_BELOW = 4
LONG_ABOVE = 3
QUALITY_LEVEL = 3
# 〔本地近似〕 17-1 trade_ord_wt&cost: PRTS 贸易站 revid 448466 gives the tables, the ramp times are the candidate.
QUALITY = {"小幅提升": ((15, 30, 55), 3 * 3600), "提升": ((5, 10, 85), 5 * 3600)}  # 赤金 weights 2/3/4, ramp seconds

Flat = namedtuple("Flat", "speed limit room own", defaults=(0.0, 0, 0.0, 0.0))
Counted = namedtuple("Counted", "speed limit step rate term")
Perception = namedtuple("Perception", "per gain unit ratio source target")
Smoke = namedtuple("Smoke", "per gain step rate term")
Cost = namedtuple("Cost", "base step each term")


def _table(path, key):
    table = const_json_loader[path]
    len(table)  # loads a lazy table
    return table[key].json_obj


def _morale(printed):
    return round(-printed * AP_PER_MORALE, 6) + 0.0


def _read(buff_id, buff, numbers, names):
    text = NESTED_TERM.sub(r"\2\1", buff["description"])
    tags = [(kind, value, term or None) for term, kind, value in TAG.findall(text)]
    values = [
        float(value.rstrip("%")) / (100 if value.endswith("%") else 1)
        for kind, value, _ in tags if kind != "rem" and NUMBER.fullmatch(value)
    ]
    named = [(value, term) for kind, value, term in tags if kind == "kw" and not NUMBER.fullmatch(value)]
    if len(values) not in numbers or len(named) not in names:
        raise UnparsedBuff(f"{buff_id} does not have the expected shape")
    return values, named


def _group(buff_id, term):
    members = term_members(term) if term is not None else None
    if members is None:
        raise UnparsedBuff(f"{buff_id} names the unknown group {term}")
    return members


def _partner(buff_id, name, term):
    """The characters a named partner stands for: the name, plus the group term of the same name."""
    if term is not None:
        return _group(buff_id, term)
    found = chars_named(name)
    for term_id, entry in _table(GAMEDATA_CONST, "termDescriptionDict").items():
        if entry["termName"] == name and entry["description"].startswith("包含以下干员"):
            found |= term_members(term_id) or frozenset()
    if not found:
        raise UnparsedBuff(f"{buff_id} names {name}, who is not in the character table")
    return found


def _room_types(buff_id, term):
    names = term_names(term)
    rooms = _table(BUILDING_DATA, "rooms")
    # 〔本地近似〕 a 工作场所 type is the room whose name ends the facility name (人力办公室 is the table's 办公室).
    types = {room_type for name in names or () for room_type, room in rooms.items() if name.endswith(room["name"])}
    if not types:
        raise UnparsedBuff(f"{buff_id} names the unknown facilities {term}")
    return frozenset(types)


def _count(ctx, owner, ids):
    return sum(staff.char_id in ids for staff in ctx.staff if staff.slot_id == owner.slot_id)


def _facilities(ctx, ids):
    return len({staff.slot_id for staff in ctx.staff if staff.char_id in ids and staff.room_type != "PRIVATE"})


def _flat_apply(ctx, owner, buff_id, flat):
    own = ((owner.inst_id, flat.own),) if flat.own else ()
    return Contribution(speed=flat.speed, limit=flat.limit, room_morale=flat.room, morale=own)


def _integer(buff_id, value):
    if value != int(value):
        raise UnparsedBuff(f"{buff_id} has a fractional order limit")
    return int(value)


def _parse_trade_cost(buff_id, buff):
    (printed,), _ = _read(buff_id, buff, (1,), (0,))
    return Flat(room=_morale(printed))


def _parse_speed(buff_id, buff):
    (speed,), _ = _read(buff_id, buff, (1,), (0,))
    return Flat(speed=speed)


def _parse_speed_limit(buff_id, buff):
    values, _ = _read(buff_id, buff, (1, 2), (0,))
    return Flat(speed=values[0], limit=_integer(buff_id, values[1]) if len(values) == 2 else 0)


def _parse_speed_cost(buff_id, buff):
    (speed, printed), _ = _read(buff_id, buff, (2,), (0,))
    return Flat(speed=speed, own=_morale(printed))


def _parse_limit_cost(buff_id, buff):
    (limit, printed), _ = _read(buff_id, buff, (2,), (0,))
    return Flat(limit=_integer(buff_id, limit), own=_morale(printed))


def _parse_dorm_level(buff_id, buff):
    (per_level,), _ = _read(buff_id, buff, (1,), (0,))
    return per_level


def _apply_dorm_level(ctx, owner, buff_id, per_level):
    return Contribution(speed=per_level * sum(level for kind, level in ctx.rooms.values() if kind == "DORMITORY"))


def _parse_own_level(buff_id, buff):
    (per_level,), _ = _read(buff_id, buff, (1,), (0,))
    return _integer(buff_id, per_level)


def _apply_own_level(ctx, owner, buff_id, per_level):
    return Contribution(limit=per_level * ctx.rooms[owner.slot_id][1])


def _parse_meeting(buff_id, buff):
    (base, per_level, cap), _ = _read(buff_id, buff, (3,), (0,))
    return base, per_level, cap


def _apply_meeting(ctx, owner, buff_id, params):
    base, per_level, cap = params
    level = max((level for kind, level in ctx.rooms.values() if kind == "MEETING"), default=0)
    return Contribution(speed=base + min(cap - base, per_level * level))


def _parse_formula(buff_id, buff):
    (base, per, extra), _ = _read(buff_id, buff, (3,), (0,))
    return base, per, extra


def _apply_formula(ctx, owner, buff_id, params):
    base, per, extra = params
    # 〔本地近似〕 N = distinct formula types of running manufacture stations.
    classes = {kind for slot_id, kind in ctx.formula.items() if kind is not None and ctx.running.get(slot_id)}
    return Contribution(speed=base + extra * floor(len(classes) / per))


def _parse_share(buff_id, buff):
    (per_operator,), _ = _read(buff_id, buff, (1,), (0,))
    return per_operator


def _apply_share(ctx, owner, buff_id, per_operator):
    others = sum(
        staff.working for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.inst_id != owner.inst_id
    )
    return Contribution(speed=per_operator * others)


def _parse_speed_partner(buff_id, buff):
    (printed, speed), ((name, term),) = _read(buff_id, buff, (2,), (1,))
    return _partner(buff_id, name, term), Flat(speed=speed, own=_morale(printed))


def _parse_limit_partner(buff_id, buff):
    values, ((name, term),) = _read(buff_id, buff, (1, 2), (1,))
    limit = _integer(buff_id, values[1]) if len(values) == 2 else 0
    return _partner(buff_id, name, term), Flat(limit=limit, own=_morale(values[0]))


def _apply_partner(ctx, owner, buff_id, params):
    ids, flat = params
    return _flat_apply(ctx, owner, buff_id, flat) if _count(ctx, owner, ids) else Contribution()


def _parse_limit_tag(buff_id, buff):
    (limit, per_member), ((_, term),) = _read(buff_id, buff, (2,), (1,))
    return _group(buff_id, term), _integer(buff_id, limit), per_member


def _apply_limit_tag(ctx, owner, buff_id, params):
    ids, limit, per_member = params
    # 〔本地近似〕 the owner counts when she is in the list; tired members count.
    return Contribution(limit=limit, speed=per_member * _count(ctx, owner, ids))


def _parse_group_par(buff_id, buff):
    values, named = _read(buff_id, buff, (1, 2), (1, 2))
    group = _group(buff_id, named[0][1])
    partner = _partner(buff_id, *named[1]) if len(named) == 2 else None
    if (len(values) == 2) != (partner is not None):
        raise UnparsedBuff(f"{buff_id} does not have the expected shape")
    return group, values[0], partner, values[1] if partner is not None else 0.0


def _apply_group_par(ctx, owner, buff_id, params):
    group, per_member, partner, bonus = params
    # 〔本地近似〕 the owner counts when she is in the list; tired members count.
    speed = per_member * _count(ctx, owner, group)
    if partner is not None and _count(ctx, owner, partner):
        speed += bonus
    return Contribution(speed=speed)


def _parse_multi_par(buff_id, buff):
    values, named = _read(buff_id, buff, (1, 2), (0, 1))
    if len(values) != len(named) + 1:
        raise UnparsedBuff(f"{buff_id} does not have the expected shape")
    partner = _partner(buff_id, *named[0]) if named else None
    return values[0], partner, values[1] if named else 0.0


def _apply_multi_par(ctx, owner, buff_id, params):
    speed, partner, bonus = params
    return Contribution(speed=speed + (bonus if partner is not None and _count(ctx, owner, partner) else 0.0))


def _parse_work_places(buff_id, buff):
    (base, extra), named = _read(buff_id, buff, (2,), (2, 3))
    *operators, (_, term) = named
    if term is None:
        raise UnparsedBuff(f"{buff_id} does not name the facilities")
    return base, extra, tuple(_partner(buff_id, name, operator_term) for name, operator_term in operators), \
        _room_types(buff_id, term)


def _apply_work_places(ctx, owner, buff_id, params):
    base, extra, operators, types = params
    # 〔本地近似〕 any non-PRIVATE slot of the seven 工作场所 types counts, tired operators included.
    present = sum(any(s.char_id in ids and s.room_type in types for s in ctx.staff) for ids in operators)
    return Contribution(speed=base + extra * present)


def _parse_anywhere(buff_id, buff):
    (base, extra), ((name, term),) = _read(buff_id, buff, (2,), (1,))
    return base, extra, _partner(buff_id, name, term)


def _apply_anywhere(ctx, owner, buff_id, params):
    base, extra, ids = params
    # 〔本地近似〕 any non-PRIVATE slot counts, tired operators included.
    return Contribution(speed=base + (extra if _facilities(ctx, ids) else 0))


def _parse_facility_group(buff_id, buff):
    values, named = _read(buff_id, buff, (1, 2, 3), (0, 1))
    if not named:
        if len(values) != 1:
            raise UnparsedBuff(f"{buff_id} does not have the expected shape")
        return values[0], 0.0, 0, None
    if len(values) < 2:
        raise UnparsedBuff(f"{buff_id} does not have the expected shape")
    base = values[0] if len(values) == 3 else 0.0
    per_facility, most = values[-2:]
    return base, per_facility, int(most), _group(buff_id, named[0][1])


def _apply_facility_group(ctx, owner, buff_id, params):
    base, per_facility, most, group = params
    if group is None:
        return Contribution(speed=base)
    # 〔本地近似〕 one non-PRIVATE slot is one facility; tired operators and the owner count.
    return Contribution(speed=base + per_facility * min(most, _facilities(ctx, group)))


def _raised(parts):
    """Per-operator final limit increase, clamped at 0, summed over the post."""
    limits = {}
    for staff, _, part in parts:
        limits[staff.inst_id] = limits.get(staff.inst_id, 0) + part.limit
    # 〔本地近似〕 each operator's final limit increase counts from 0 (锏's -6 counts 0).
    return sum(max(0, limit) for limit in limits.values())


def _others_points(parts, owner):
    """Percentage points of order efficiency the other operators' skills give, as 雪雉 and 孑 read them."""
    # 〔本地近似〕 the basic 1 %/operator term is not a skill part; 可露希尔's +10 % is not recognised.
    total = sum(
        part.speed for staff, buff_id, part in parts
        if staff.inst_id != owner.inst_id and family_of(buff_id) not in UNRECOGNISED
    )
    return round(total * 100, 6)


def _appended(parts, owner, buff_id, contribution):
    return (*parts, (owner, buff_id, contribution))


def _parse_variable(buff_id, buff):
    (per_order,), _ = _read(buff_id, buff, (1,), (0,))
    return per_order


def _apply_variable(ctx, slot_id, owner, buff_id, per_order, parts):
    return _appended(parts, owner, buff_id, Contribution(speed=per_order * _raised(parts)))


def _parse_variable3(buff_id, buff):
    (step, gain, cap), _ = _read(buff_id, buff, (3,), (0,))
    return step, gain, cap


def _apply_variable3(ctx, slot_id, owner, buff_id, params, parts):
    step, gain, cap = params
    return _appended(parts, owner, buff_id, Contribution(speed=min(cap, gain * floor(_raised(parts) / step))))


def _parse_variable2(buff_id, buff):
    (step, gain, cap), _ = _read(buff_id, buff, (3,), (0,))
    return step, gain, cap


def _apply_variable2(ctx, slot_id, owner, buff_id, params, parts):
    step, gain, cap = params
    steps = floor(_others_points(parts, owner) / round(step * 100, 6))
    return _appended(parts, owner, buff_id, Contribution(speed=min(cap, gain * steps)))


def _parse_limit_count(buff_id, buff):
    (step, cut, orders, bonus), _ = _read(buff_id, buff, (4,), (0,))
    return step, _integer(buff_id, cut), bonus / orders


def _apply_limit_count(ctx, slot_id, owner, buff_id, params, parts):
    step, cut, per_order = params
    steps = floor(_others_points(parts, owner) / round(step * 100, 6))
    # 〔本地近似〕 P_o is read as 天道酬勤 reads it; the +4 %/order term never feeds 天道酬勤 (it runs after it).
    return _appended(parts, owner, buff_id, Contribution(speed=per_order * ctx.stock[slot_id], limit=cut * steps))


def _parse_limit_diff(buff_id, buff):
    (orders, per_difference), _ = _read(buff_id, buff, (2,), (0,))
    return per_difference / orders


def _apply_limit_diff(ctx, slot_id, owner, buff_id, per_order, parts):
    level = ctx.rooms[slot_id][1]
    phase = _table(BUILDING_DATA, "tradingData")["phases"][level - 1]
    received = (*parts, *outside_parts(ctx, slot_id))  # the post's limit includes what the control center adds
    limit = max(1, phase["orderLimit"] + sum(part.limit for _, _, part in received))
    return _appended(parts, owner, buff_id, Contribution(speed=per_order * max(0, limit - ctx.stock[slot_id])))


def _parse_vodfox(buff_id, buff):
    (per_operator, printed), _ = _read(buff_id, buff, (2,), (0,))
    return per_operator, _morale(printed)


def _apply_vodfox(ctx, slot_id, owner, buff_id, params, parts):
    per_operator, room_morale = params
    zeroed = tuple(
        (staff, held, part if staff.inst_id == owner.inst_id else replace(part, speed=0.0))
        for staff, held, part in parts
    )
    # 〔本地近似〕 n = the other working operators; the basic 1 %/operator term is never zeroed.
    others = sum(staff.working for staff in ctx.staff if staff.slot_id == slot_id and staff.inst_id != owner.inst_id)
    return _appended(zeroed, owner, buff_id, Contribution(speed=per_operator * others, room_morale=room_morale))


def _terms(buff_id, buff):
    found = TERM.findall(buff["description"])
    if not found:
        raise UnparsedBuff(f"{buff_id} names no term")
    return found


def _dorm_staff(ctx):
    # 〔本地近似〕 every operator of every DORMITORY slot counts.
    return sum(staff.room_type == "DORMITORY" for staff in ctx.staff)


def _gold_lines(ctx):
    # 〔本地近似〕 a manufacture line is a running F_GOLD station; 鸿雪's and 绮良's lines sit in the counter.
    own = sum(
        ctx.running.get(slot_id, False) and ctx.formula.get(slot_id) == "F_GOLD"
        for slot_id, (room_type, _) in ctx.rooms.items() if room_type == "MANUFACTURE"
    )
    return own + ctx.counters.get(FLOW, 0)


def _parse_cost_bd(buff_id, buff):
    (base, step, extra), _ = _read(buff_id, buff, (3,), (0,))
    return Cost(base=_morale(base), step=_integer(buff_id, step), each=_morale(extra), term=_terms(buff_id, buff)[0])


def _apply_cost_bd(ctx, owner, buff_id, cost):
    # 〔本地近似〕 trade_cost&bd2: steps by floor.
    return Contribution(room_morale=cost.base + cost.each * floor(ctx.counters.get(cost.term, 0) / cost.step))


def _parse_special(term):
    def parse(buff_id, buff):
        values, named = _read(buff_id, buff, (0, 1), (1,))
        if named[0][1] != term:
            raise UnparsedBuff(f"{buff_id} does not name {term}")
        return Flat(speed=values[0] if values else 0.0)
    return parse


def _apply_special(ctx, owner, buff_id, flat):
    return Contribution(speed=flat.speed, orders=(f"special:{family_of(buff_id)}:{owner.char_id}",))


def _parse_gold_order(buff_id, buff):
    (speed, count), _ = _read(buff_id, buff, (2,), (2,))
    return Flat(speed=speed, limit=_integer(buff_id, count))


def _apply_gold_order(ctx, owner, buff_id, flat):
    return Contribution(speed=flat.speed, orders=(f"gold:{flat.limit}",))


def _parse_law(buff_id, buff):
    (below,), _ = _read(buff_id, buff, (1,), (2,))
    if below != VIOLATED_BELOW:
        raise UnparsedBuff(f"{buff_id} violates below {below}, not {VIOLATED_BELOW}")


def _apply_law(ctx, owner, buff_id, params):
    return Contribution(orders=("violate",))


def _parse_against(buff_id, buff):
    (extra,), _ = _read(buff_id, buff, (1,), (3,))
    return _integer(buff_id, extra)


def _apply_against(ctx, owner, buff_id, extra):
    return Contribution(orders=(f"violate+:{extra}",))


def _parse_long(buff_id, buff):
    (above, bonus, printed), _ = _read(buff_id, buff, (3,), (1,))
    if above != LONG_ABOVE:
        raise UnparsedBuff(f"{buff_id} pays above {above}, not {LONG_ABOVE}")
    return Flat(limit=_integer(buff_id, bonus), own=_morale(printed))


def _apply_long(ctx, owner, buff_id, flat):
    return Contribution(morale=((owner.inst_id, flat.own),) if flat.own else (), orders=(f"long+:{flat.limit}",))


def _parse_quality(buff_id, buff):
    (printed,), named = _read(buff_id, buff, (1,), (2,))
    if named[0][0] not in QUALITY:
        raise UnparsedBuff(f"{buff_id} has the unknown wording {named[0][0]}")
    return (*QUALITY[named[0][0]], _morale(printed))


def _apply_quality(ctx, owner, buff_id, params):
    from ..trading import GOLD_WEIGHTS

    target, ramp, own = params
    morale = ((owner.inst_id, own),) if own else ()
    if ctx.rooms[owner.slot_id][1] != QUALITY_LEVEL:
        return Contribution(morale=morale)
    done = min(1.0, max(0, ctx.timestamp - owner.assigned_at) / ramp)
    row = (round(start + (end - start) * done, 6) for start, end in zip(GOLD_WEIGHTS[QUALITY_LEVEL - 1], target))
    return Contribution(morale=morale, orders=("weights:" + "/".join(f"{weight:g}" for weight in row),))


def _parse_gold_lines(buff_id, buff):
    values, _ = _read(buff_id, buff, (2, 3), (1,))
    base = values[0] if len(values) == 3 else 0.0
    return Counted(speed=base, limit=0, step=_integer(buff_id, values[-2]), rate=values[-1], term=FLOW)


def _apply_gold_lines(ctx, owner, buff_id, counted):
    return Contribution(speed=counted.speed + counted.rate * floor(_gold_lines(ctx) / counted.step))


def _parse_line_gold(buff_id, buff):
    (speed, step, extra), _ = _read(buff_id, buff, (3,), (2,))
    return Counted(speed=speed, limit=_integer(buff_id, extra), step=_integer(buff_id, step), rate=0.0, term=FLOW)


def _apply_line_gold(ctx, owner, buff_id, counted):
    return Contribution(speed=counted.speed)


def _produce_line_gold(ctx, owner, buff_id, counted):
    # 〔本地近似〕 绮良's extras are 2 x floor(L0 / N) from the manufacture and 鸿雪 lines, base-wide, no recursion.
    return ((FLOW, counted.limit * floor(_gold_lines(ctx) / counted.step)),)


def _parse_line_durin(buff_id, buff):
    (per, most, gain), named = _read(buff_id, buff, (3,), (2,))
    return _integer(buff_id, per), _integer(buff_id, most), _integer(buff_id, gain), _group(buff_id, named[0][1])


def _produce_line_durin(ctx, owner, buff_id, params):
    per, most, gain, members = params
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    # PRTS 后勤技能的特殊联动 revid 439623: 际崖居民 does not count a tired 杜林族.
    # 〔本地近似〕 every non-PRIVATE slot counts.
    count = sum(
        staff.char_id in members and staff.ap > threshold for staff in ctx.staff if staff.room_type != "PRIVATE"
    )
    return ((FLOW, gain * floor(min(most, count) / per)),)


def parse_perception(buff_id, buff):
    (per, gain, unit, ratio), _ = _read(buff_id, buff, (4,), (0,))
    terms = _terms(buff_id, buff)
    if len(terms) < 3:
        raise UnparsedBuff(f"{buff_id} has no conversion")
    return Perception(per=_integer(buff_id, per), gain=gain, unit=unit, ratio=ratio, source=terms[0], target=terms[2])


def produce_perception(ctx, owner, buff_id, perception):
    return ((perception.source, floor(_dorm_staff(ctx) / perception.per) * perception.gain),)


def convert_perception(ctx, owner, buff_id, perception):
    """Converts the whole of the source counter, whoever produced it (PRTS MID L7)."""
    total = ctx.counters.get(perception.source, 0)
    return ((perception.target, perception.ratio * floor(total / perception.unit)),)


def _parse_smoke(buff_id, buff):
    (per, gain, step, rate), _ = _read(buff_id, buff, (4,), (0,))
    return Smoke(per=_integer(buff_id, per), gain=_integer(buff_id, gain), step=step, rate=rate,
                 term=_terms(buff_id, buff)[0])


def _apply_smoke(ctx, owner, buff_id, smoke):
    # 〔本地近似〕 乌有's +1 %/point is not floored.
    return Contribution(speed=smoke.rate * ctx.counters.get(smoke.term, 0) / smoke.step)


def _produce_smoke(ctx, owner, buff_id, smoke):
    return ((smoke.term, floor(_dorm_staff(ctx) / smoke.per) * smoke.gain),)


def _parse_counter_speed(buff_id, buff):
    (step, rate), _ = _read(buff_id, buff, (2,), (0,))
    return Counted(speed=0.0, limit=0, step=step, rate=rate, term=_terms(buff_id, buff)[0])


def _apply_counter_speed(ctx, owner, buff_id, counted):
    # 〔本地近似〕 每N点 counters step by floor.
    return Contribution(speed=counted.rate * floor(ctx.counters.get(counted.term, 0) / counted.step))


def _parse_pet(buff_id, buff):
    values, _ = _read(buff_id, buff, (1, 2, 3), (0,))
    terms = TERM.findall(buff["description"])
    if len(values) == 1 and not terms:
        return Counted(speed=values[0], limit=0, step=1, rate=0.0, term="")
    if not terms or len(values) < 2:
        raise UnparsedBuff(f"{buff_id} does not have the expected shape")
    limit = _integer(buff_id, values[1]) if len(values) == 3 else 0
    return Counted(speed=values[0], limit=limit, step=1, rate=values[-1], term=terms[0])


def _apply_pet(ctx, owner, buff_id, counted):
    extra = counted.rate * ctx.counters.get(counted.term, 0) if counted.term else 0.0
    return Contribution(speed=counted.speed + extra, limit=counted.limit)


ENTRIES = (
    BaseSkill(id="trade_cost", room="TRADING", effect=Family(_parse_trade_cost, _flat_apply)),
    BaseSkill(id="trade_ord_spd", room="TRADING", effect=Family(_parse_speed, _flat_apply)),
    BaseSkill(id="trade_ord_spd&limit", room="TRADING", effect=Family(_parse_speed_limit, _flat_apply)),
    BaseSkill(id="trade_ord_spd&cost", room="TRADING", effect=Family(_parse_speed_cost, _flat_apply)),
    BaseSkill(id="trade_ord_limit&cost", room="TRADING", effect=Family(_parse_limit_cost, _flat_apply)),
    BaseSkill(id="trade_ord_spd&dorm&lv", room="TRADING", effect=Family(_parse_dorm_level, _apply_dorm_level)),
    BaseSkill(id="trade_ord_limit&trade&lv", room="TRADING", effect=Family(_parse_own_level, _apply_own_level)),
    BaseSkill(id="trade_ord_spd&meet", room="TRADING", effect=Family(_parse_meeting, _apply_meeting)),
    BaseSkill(id="trade_ord_spd&formula", room="TRADING", effect=Family(_parse_formula, _apply_formula)),
    BaseSkill(id="trade_ord_spd&share", room="TRADING", effect=Family(_parse_share, _apply_share)),
    BaseSkill(id="trade_ord_spd&cost_P", room="TRADING", effect=Family(_parse_speed_partner, _apply_partner)),
    BaseSkill(id="trade_ord_limit&cost_P", room="TRADING", effect=Family(_parse_limit_partner, _apply_partner)),
    BaseSkill(id="trade_ord_spd&limit_tag", room="TRADING", effect=Family(_parse_limit_tag, _apply_limit_tag)),
    BaseSkill(id="trade_ord_spd_par", room="TRADING", effect=Family(_parse_group_par, _apply_group_par)),
    BaseSkill(id="trade_ord_spd&multiPar", room="TRADING", effect=Family(_parse_multi_par, _apply_multi_par)),
    BaseSkill(id="trade_ord_par&per", room="TRADING", effect=Family(_parse_work_places, _apply_work_places)),
    BaseSkill(id="trade_ord_spd_ext", room="TRADING", effect=Family(_parse_anywhere, _apply_anywhere)),
    BaseSkill(id="trade_ord_spd&par", room="TRADING", effect=Family(_parse_multi_par, _apply_multi_par)),
    BaseSkill(id="trade_ord_spd&tag", room="TRADING", effect=Family(_parse_facility_group, _apply_facility_group)),
    BaseSkill(id="trade_cost&bd2", room="TRADING", effect=Family(_parse_cost_bd, _apply_cost_bd)),
    BaseSkill(id="trade_ord_pepe", room="TRADING", effect=Family(_parse_special("cc.tra.pepe"), _apply_special)),
    BaseSkill(id="trade_ord_closure", room="TRADING", effect=Family(_parse_special("cc.tra.closure"), _apply_special)),
    BaseSkill(id="trade_ord_spd&wt", room="TRADING", effect=Family(_parse_gold_order, _apply_gold_order)),
    BaseSkill(id="trade_ord_law", room="TRADING", effect=Family(_parse_law, _apply_law)),
    BaseSkill(id="trade_ord_against", room="TRADING", effect=Family(_parse_against, _apply_against)),
    BaseSkill(id="trade_ord_long", room="TRADING", effect=Family(_parse_long, _apply_long)),
    BaseSkill(id="trade_ord_wt&cost", room="TRADING", effect=Family(_parse_quality, _apply_quality)),
    BaseSkill(id="trade_ord_spd&gold", room="TRADING", effect=Family(_parse_gold_lines, _apply_gold_lines)),
    BaseSkill(
        id="trade_ord_line_gold", room="TRADING",
        effect=Family(_parse_line_gold, _apply_line_gold),
        counters=(ResourceFamily(1, _parse_line_gold, _produce_line_gold),),
    ),
    BaseSkill(
        id="trade_ord_spd_bd_n2", room="TRADING",
        effect=Family(_parse_smoke, _apply_smoke), counters=(ResourceFamily(0, _parse_smoke, _produce_smoke),),
    ),
    BaseSkill(id="trade_ord_spd_bd", room="TRADING", effect=Family(_parse_counter_speed, _apply_counter_speed)),
    BaseSkill(id="trade_ord_spd&limit&bd", room="TRADING", effect=Family(_parse_pet, _apply_pet)),
    # K14 order. 市井之道 reads the others' efficiency before 低语 zeroes it, and 摊贩经济 reads the limit after the cut.
    BaseSkill(id="trade_ord_spd_variable", room="TRADING", post=PostFamily(_parse_variable, _apply_variable)),
    BaseSkill(id="trade_ord_spd_variable3", room="TRADING", post=PostFamily(_parse_variable3, _apply_variable3)),
    BaseSkill(id="trade_ord_spd_variable2", room="TRADING", post=PostFamily(_parse_variable2, _apply_variable2)),
    BaseSkill(id="trade_ord_limit_count", room="TRADING", post=PostFamily(_parse_limit_count, _apply_limit_count)),
    BaseSkill(id="trade_ord_limit_diff", room="TRADING", post=PostFamily(_parse_limit_diff, _apply_limit_diff)),
    BaseSkill(id="trade_ord_vodfox", room="TRADING", post=PostFamily(_parse_vodfox, _apply_vodfox)),
    BaseSkill(
        id="trade_ord_line_durin", room="TRADING",
        counters=(ResourceFamily(0, _parse_line_durin, _produce_line_durin),),
    ),
    BaseSkill(
        id="trade_ord_spd_bd_n1", room="TRADING",
        counters=(
            ResourceFamily(0, parse_perception, produce_perception),
            ResourceFamily(2, parse_perception, convert_perception),
        ),
    ),
)
