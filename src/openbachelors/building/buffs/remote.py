import re
from dataclasses import replace
from math import floor
from typing import NamedTuple

from ...const.filepath import BUILDING_DATA, GAMEDATA_CONST
from ...util.const_json_loader import const_json_loader
from .base import (
    AP_PER_MORALE,
    BaseSkill,
    FORMULA_TYPES,
    Contribution,
    RemoteFamily,
    ResourceFamily,
    UnparsedBuff,
    chars_named,
    facility_count,
    family_of,
    room_result,
    term_members,
    term_names,
)


MARKUP = re.compile(r"<[@$][^<>]*>|</>")
TERM = re.compile(r"<\$(cc\.[\w.]+)>")
NUMBER = r"(\d+(?:\.\d+)?)"
# "所有…" effects of the control center: the room each wording reaches.
EVERY_ROOM = {"贸易站订单效率": "TRADING", "制造站生产力": "MANUFACTURE"}
EVERY = f"({'|'.join(EVERY_ROOM)})"
HIGHEST = "（同种效果取最高）"
# These read room_result, which runs them again, so the inner reading leaves them out.
REENTRANT = frozenset({"control_hire_spd", "control_mp_aegir2", "control_mp_cost_reset", "control_facCostReset"})
# 歌蕾蒂娅's 特殊叠加规则 (term cc.c.abyssal2_3): the zeroing skills block her bonus, which blocks 配合意识.
ZEROING_FAMILY, BLOCKED_FAMILY = "manu_prod_spd&power", "manu_prod_spd_variable2"
CLUE_FACTIONS = {"格拉斯哥帮": "GLASGOW"}  # the clue type each faction name stands for


class Group(NamedTuple):
    ids: frozenset
    speed: float
    limit: int = 0
    count: int = 1  # the members a post needs
    morale: float = 0.0  # ap/s on the owner, + == consumes less


class Passion(NamedTuple):
    term: str
    gain: int
    step: int = 1
    morale: float = 0.0
    speed: float = 0.0
    room: str = ""


def _match(buff_id, pattern, buff):
    found = re.fullmatch(pattern, MARKUP.sub("", buff["description"]))
    if found is None:
        raise UnparsedBuff(f"{buff_id} does not read as {pattern}")
    return found


def _fraction(value):
    return round(float(value) / 100, 6)


def _morale(printed):
    return round(-float(printed) * AP_PER_MORALE, 6) + 0.0


def _term_table():
    return const_json_loader[GAMEDATA_CONST]["termDescriptionDict"].json_obj


def _term(buff_id, buff, name):
    """The description's term tag that carries this name."""
    terms = _term_table()
    for term_id in TERM.findall(buff["description"]):
        if term_id in terms and terms[term_id]["termName"] == name:
            return term_id
    raise UnparsedBuff(f"{buff_id} does not tag {name}")


def _group(buff_id, buff, name):
    members = term_members(_term(buff_id, buff, name))
    if members is None:
        raise UnparsedBuff(f"{buff_id}: {name} is not a member list")
    return members


def _named(buff_id, name):
    found = chars_named(name)
    if not found:
        raise UnparsedBuff(f"{buff_id} names {name}, who is not in the character table")
    return found


def _slots(ctx, room_type):
    return [slot_id for slot_id, (kind, _) in ctx.rooms.items() if kind == room_type]


def _members(ctx, slot_id, ids, *, working=False):
    return sum(
        staff.char_id in ids and (staff.working or not working) for staff in ctx.staff if staff.slot_id == slot_id
    )


def _highest_everywhere(ctx, room_type, speed):
    return tuple((slot_id, Contribution(speed=speed, pooled=True)) for slot_id in _slots(ctx, room_type))


def _to_own(owner, **fields):
    return owner.slot_id, Contribution(**fields)


def _inner_room(ctx, slot_id):
    """A room's result without the families that read room results themselves."""
    staff = tuple(
        replace(one, buff_ids=tuple(buff_id for buff_id in one.buff_ids if family_of(buff_id) not in REENTRANT))
        for one in ctx.staff
    )
    return room_result(replace(ctx, staff=staff), slot_id)


def _holds(ctx, slot_id, family):
    return any(
        family_of(buff_id) == family
        for staff in ctx.staff if staff.slot_id == slot_id and staff.working for buff_id in staff.buff_ids
    )


# control center: every trading post or factory

def parse_every(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，所有{EVERY}\+{NUMBER}%{HIGHEST}", buff)
    return EVERY_ROOM[found[1]], _fraction(found[2])


def apply_every(ctx, owner, buff_id, params):
    return _highest_everywhere(ctx, *params)


def parse_crewmate(buff_id, buff):
    found = _match(buff_id, rf"当与(.+?)干员进驻控制中枢一起工作时，所有{EVERY}\+{NUMBER}%{HIGHEST}", buff)
    return _group(buff_id, buff, found[1]), EVERY_ROOM[found[2]], _fraction(found[3])


def apply_crewmate(ctx, owner, buff_id, params):
    members, room_type, speed = params
    # 〔本地近似〕 一起工作: a tired crewmate does not count
    working = any(
        staff.char_id in members and staff.working and staff.inst_id != owner.inst_id
        for staff in ctx.staff if staff.slot_id == owner.slot_id
    )
    return _highest_everywhere(ctx, room_type, speed) if working else ()


def parse_platforms(buff_id, buff):
    found = _match(
        buff_id, rf"进驻控制中枢时，如果有(\d+)台以上(.+?)进驻在发电站，则所有制造站生产力\+{NUMBER}%{HIGHEST}", buff,
    )
    return int(found[1]), _group(buff_id, buff, found[2]), _fraction(found[3])


def apply_platforms(ctx, owner, buff_id, params):
    needed, members, speed = params
    # PRTS 后勤技能的特殊联动 revid 439623: 超频 does not count a tired platform.
    count = sum(_members(ctx, slot_id, members, working=True) for slot_id in _slots(ctx, "POWER"))
    return _highest_everywhere(ctx, "MANUFACTURE", speed) if count >= needed else ()


# control center: operators seated in trading posts and factories

def parse_factory_group(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(?:自身心情每小时消耗\+{NUMBER}；)?每个进驻在制造站的(.+?)干员，?生产力\+{NUMBER}%",
        buff,
    )
    return Group(
        ids=_group(buff_id, buff, found[2]), speed=_fraction(found[3]),
        morale=_morale(found[1]) if found[1] else 0.0,
    )


def apply_factory_group(ctx, owner, buff_id, group):
    own = ((owner.slot_id, Contribution(morale=((owner.inst_id, group.morale),))),) if group.morale else ()
    # 〔本地近似〕 tired members count (PRTS 后勤技能的特殊联动 revid 439623: not one of its exceptions).
    return own + tuple(
        (slot_id, Contribution(speed=round(group.speed * count, 6)))
        for slot_id in _slots(ctx, "MANUFACTURE") if (count := _members(ctx, slot_id, group.ids))
    )


def parse_recipe_group(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，每个进驻在制造站的(.+?)干员，(.+?)类配方的生产力\+{NUMBER}%，(.+?)类配方的生产力-{NUMBER}%",
        buff,
    )
    if found[2] not in FORMULA_TYPES or found[4] not in FORMULA_TYPES:
        raise UnparsedBuff(f"{buff_id}: unknown formula class")
    speeds = {FORMULA_TYPES[found[2]]: _fraction(found[3]), FORMULA_TYPES[found[4]]: -_fraction(found[5])}
    return _group(buff_id, buff, found[1]), speeds


def apply_recipe_group(ctx, owner, buff_id, params):
    members, speeds = params
    # 〔本地近似〕 tired members count, as for the other factory groups.
    return tuple(
        (slot_id, Contribution(speed=round(speeds[ctx.formula[slot_id]] * count, 6)))
        for slot_id in _slots(ctx, "MANUFACTURE")
        if ctx.formula.get(slot_id) in speeds and (count := _members(ctx, slot_id, members))
    )


def parse_post_group(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，(?:每个进驻在贸易站的(.+?)干员|同一贸易站中，每有1名(.+?)干员)，"
        rf"订单获取效率([+-]\d+(?:\.\d+)?)%(?:，订单上限\+(\d+))?",
        buff,
    )
    return Group(
        ids=_group(buff_id, buff, found[1] or found[2]), speed=_fraction(found[3]), limit=int(found[4] or 0),
    )


def apply_post_group(ctx, owner, buff_id, group):
    # PRTS 后勤技能的特殊联动 revid 439623: 精密计算, 运筹好手 and 家族认可 do not count tired operators.
    return tuple(
        (slot_id, Contribution(speed=round(group.speed * count, 6), limit=group.limit * count))
        for slot_id in _slots(ctx, "TRADING") if (count := _members(ctx, slot_id, group.ids, working=True))
    )


def parse_full_post(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，每个存在(\d+)名(.+?)干员的贸易站，订单获取效率\+{NUMBER}%", buff)
    return Group(ids=_group(buff_id, buff, found[2]), speed=_fraction(found[3]), count=int(found[1]))


def apply_full_post(ctx, owner, buff_id, group):
    # 〔本地近似〕 tired members count (not one of the PRTS exceptions).
    return tuple(
        (slot_id, Contribution(speed=group.speed))
        for slot_id in _slots(ctx, "TRADING") if _members(ctx, slot_id, group.ids) >= group.count
    )


def parse_partner_post(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，当(.+?)入驻会客室时，会客室线索搜集速度\+{NUMBER}%；"
        r"当(.+?)入驻贸易站时，\3所在贸易站订单上限\+(\d+)",
        buff,
    )
    meeting = Group(ids=_named(buff_id, found[1]), speed=_fraction(found[2]))
    return meeting, Group(ids=_named(buff_id, found[3]), speed=0.0, limit=int(found[4]))


def apply_partner_post(ctx, owner, buff_id, params):
    meeting, post = params
    # 〔本地近似〕 a tired partner counts (not one of the PRTS exceptions).
    return tuple(
        (slot_id, Contribution(speed=meeting.speed))
        for slot_id in _slots(ctx, "MEETING") if _members(ctx, slot_id, meeting.ids)
    ) + tuple(
        (slot_id, Contribution(limit=post.limit))
        for slot_id in _slots(ctx, "TRADING") if _members(ctx, slot_id, post.ids)
    )


# control center: base resources

def parse_passion_trade(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(.+?)\+(\d+)；每有(\d+)点\1，自身心情每小时消耗\+{NUMBER}，所有贸易站订单效率\+{NUMBER}%{HIGHEST}",
        buff,
    )
    return Passion(
        term=_term(buff_id, buff, found[1]), gain=int(found[2]), step=int(found[3]),
        morale=_morale(found[4]), speed=_fraction(found[5]),
    )


def apply_passion_trade(ctx, owner, buff_id, passion):
    # 〔本地近似〕 每N点 steps by floor.
    steps = floor(ctx.counters.get(passion.term, 0) / passion.step)
    if not steps:
        return ()
    own = Contribution(morale=((owner.inst_id, round(passion.morale * steps, 6)),))
    return ((owner.slot_id, own), *_highest_everywhere(ctx, "TRADING", round(passion.speed * steps, 6)))


def parse_passion_side(buff_id, buff):
    """A producer whose other effect works on the meeting room or the office."""
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(.+?)\+(\d+)；(会客室线索搜集速度提升|人脉资源的联络速度)\+{NUMBER}%{HIGHEST}",
        buff,
    )
    return Passion(
        term=_term(buff_id, buff, found[1]), gain=int(found[2]), speed=_fraction(found[4]),
        room="MEETING" if found[3].startswith("会客室") else "HIRE",
    )


def apply_passion_side(ctx, owner, buff_id, passion):
    return _highest_everywhere(ctx, passion.room, passion.speed)


def parse_passion_dorm(buff_id, buff):
    found = _match(buff_id, r"进驻控制中枢时，宿舍内每有(\d+)名干员，(.+?)\+(\d+)", buff)
    return Passion(term=_term(buff_id, buff, found[2]), gain=int(found[3]), step=int(found[1]))


def produce_passion(ctx, owner, buff_id, passion):
    return ((passion.term, passion.gain),)


def produce_passion_dorm(ctx, owner, buff_id, passion):
    # 〔本地近似〕 every operator of every DORMITORY slot counts, as for 黑键 and 迷迭香.
    count = sum(staff.room_type == "DORMITORY" for staff in ctx.staff)
    return ((passion.term, floor(count / passion.step) * passion.gain),)


def parse_passion_gold(buff_id, buff):
    every = rf"所有生产(.+?)类配方的制造站生产力\+{NUMBER}%"
    found = _match(buff_id, rf"进驻控制中枢时，{every}，每有(\d+)点(.+?)，{every}", buff)
    if found[1] not in FORMULA_TYPES or found[1] != found[5]:
        raise UnparsedBuff(f"{buff_id}: unknown formula class")
    passion = Passion(term=_term(buff_id, buff, found[4]), gain=0, step=int(found[3]), speed=_fraction(found[6]))
    return FORMULA_TYPES[found[1]], _fraction(found[2]), passion


def apply_passion_gold(ctx, owner, buff_id, params):
    formula_type, base, passion = params
    speed = round(base + passion.speed * floor(ctx.counters.get(passion.term, 0) / passion.step), 6)
    return tuple(
        (slot_id, Contribution(speed=speed))
        for slot_id in _slots(ctx, "MANUFACTURE") if ctx.formula.get(slot_id) == formula_type
    )


# control center: 外势 and 实地

def parse_balance(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，若(.+?)大于等于(.+?)，所有贸易站订单效率\+{NUMBER}%；"
        rf"若\2大于\1，所有制造站生产力\+{NUMBER}%{HIGHEST}",
        buff,
    )
    terms = _term(buff_id, buff, found[1]), _term(buff_id, buff, found[2])
    return terms, _fraction(found[3]), _fraction(found[4])


def apply_balance(ctx, owner, buff_id, params):
    (outer, field), trading, manufacture = params
    if ctx.counters.get(outer, 0) >= ctx.counters.get(field, 0):
        return _highest_everywhere(ctx, "TRADING", trading)
    return _highest_everywhere(ctx, "MANUFACTURE", manufacture)


def parse_facility_counters(buff_id, buff):
    """The counting rule of both counters, which only the term texts carry."""
    terms = _term_table()
    rooms = const_json_loader[BUILDING_DATA]["rooms"].json_obj
    room_types = {room["name"]: room_type for room_type, room in rooms.items()}
    rules = []
    for term_id in dict.fromkeys(parse_balance(buff_id, buff)[0]):
        name = terms[term_id]["termName"]
        line = MARKUP.sub("", terms[term_id]["description"]).split("\n")[-1]
        found = re.fullmatch(rf"每有一间(.+?)，{re.escape(name)}\+(\d+)", line)
        if found is None or any(room not in room_types for room in found[1].split("、")):
            raise UnparsedBuff(f"{buff_id}: the counting rule of {name} cannot be read")
        rules.append((term_id, frozenset(room_types[room] for room in found[1].split("、")), int(found[2])))
    return tuple(rules)


def produce_facility_counters(ctx, owner, buff_id, rules):
    # 〔本地近似〕 every built (state 2) slot counts, staffed or not.
    return tuple(
        (term_id, amount * sum(facility_count(ctx, room_type) for room_type in types))
        for term_id, types, amount in rules
    )


# control center: the meeting room

def parse_clue_speed(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，会客室线索搜集速度\+{NUMBER}%{HIGHEST}", buff)
    return _fraction(found[1])


def apply_clue_speed(ctx, owner, buff_id, speed):
    return _highest_everywhere(ctx, "MEETING", speed)


def parse_clue_headcount(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，基建内（不包含副手及活动室使用者）每有1名(.+?)干员，"
        rf"会客室线索搜集速度\+{NUMBER}%（最多\+{NUMBER}%，同种效果取最高）；"
        rf"当与(.+?)干员进驻控制中枢一起工作时，自身心情每小时消耗\+{NUMBER}",
        buff,
    )
    return (
        _group(buff_id, buff, found[1]), _fraction(found[2]), _fraction(found[3]),
        _group(buff_id, buff, found[4]), _morale(found[5]),
    )


def apply_clue_headcount(ctx, owner, buff_id, params):
    members, per, cap, partners, drain = params
    # 〔本地近似〕 the holder and tired members count.
    count = sum(staff.char_id in members and staff.room_type != "PRIVATE" for staff in ctx.staff)
    together = any(
        staff.char_id in partners and staff.working and staff.inst_id != owner.inst_id
        for staff in ctx.staff if staff.slot_id == owner.slot_id
    )
    own = (_to_own(owner, morale=((owner.inst_id, drain),)),) if together else ()
    return own + _highest_everywhere(ctx, "MEETING", round(min(cap, per * count), 6))


def parse_clue_crew(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，自身心情每小时消耗\+{NUMBER}，每个进驻在会客室的(.+?)干员，线索搜集速度\+{NUMBER}%",
        buff,
    )
    return Group(ids=_group(buff_id, buff, found[2]), speed=_fraction(found[3]), morale=_morale(found[1]))


def apply_clue_crew(ctx, owner, buff_id, group):
    return (_to_own(owner, morale=((owner.inst_id, group.morale),)),) + tuple(
        (slot_id, Contribution(speed=round(group.speed * count, 6)))
        for slot_id in _slots(ctx, "MEETING") if (count := _members(ctx, slot_id, group.ids))
    )


def parse_clue_partner(buff_id, buff):
    found = _match(
        buff_id,
        rf"当与(.+?)一起进驻控制中枢时，\1心情每小时消耗\+{NUMBER}，会客室线索搜集速度额外提升\+{NUMBER}%{HIGHEST}",
        buff,
    )
    return Group(ids=_named(buff_id, found[1]), speed=_fraction(found[3]), morale=_morale(found[2]))


def apply_clue_partner(ctx, owner, buff_id, group):
    partners = [staff for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.char_id in group.ids]
    if not partners:
        return ()
    drain = tuple((staff.inst_id, group.morale) for staff in partners)
    # 〔本地近似〕 the 额外 speed stays in the meeting pool.
    return (_to_own(owner, morale=drain), *_highest_everywhere(ctx, "MEETING", group.speed))


def _clue_tokens(ctx, kind, amount):
    return tuple((slot_id, Contribution(clues=((kind, amount),))) for slot_id in _slots(ctx, "MEETING"))


def parse_clue_boost(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，(小幅提升|提升)会客室内干员所属派系的线索倾向效果"
        rf"(?:，但控制中枢内所有干员的心情每小时消耗\+{NUMBER})?",
        buff,
    )
    # 〔本地近似〕 提升 adds 1, 小幅提升 adds 0.5.
    return 1.0 if found[1] == "提升" else 0.5, _morale(found[2]) if found[2] else 0.0


def apply_clue_boost(ctx, owner, buff_id, params):
    boost, drain = params
    own = (_to_own(owner, room_morale=drain),) if drain else ()
    return own + _clue_tokens(ctx, "boost", boost)


def parse_clue_faction(buff_id, buff):
    found = _match(buff_id, r"进驻控制中枢时，会客室更容易获得(.+?)线索（工作时长影响概率）", buff)
    if found[1] not in CLUE_FACTIONS:
        raise UnparsedBuff(f"{buff_id}: unknown clue faction")
    return CLUE_FACTIONS[found[1]]


def apply_clue_faction(ctx, owner, buff_id, clue_type):
    # 〔本地近似〕 the weight grows per whole hour seated and is full after 20.
    weight = min(1.0, floor((ctx.timestamp - owner.assigned_at) / 3600) / 20)
    return _clue_tokens(ctx, f"team:{clue_type}", weight) if weight > 0 else ()


def parse_clue_missing(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，更容易获得线索板上尚未拥有的线索，但控制中枢内除自身以外的其余干员心情每小时消耗"
        rf"\+{NUMBER}",
        buff,
    )
    return _morale(found[1])


def apply_clue_missing(ctx, owner, buff_id, drain):
    others = tuple(
        (staff.inst_id, drain)
        for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.inst_id != owner.inst_id
    )
    return (_to_own(owner, morale=others), *_clue_tokens(ctx, "missing", 1.0))


# control center: the office and the training room

def parse_hire_every(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，人力办公室联络速度\+{NUMBER}%{HIGHEST}", buff)
    return _fraction(found[1])


def apply_hire_every(ctx, owner, buff_id, speed):
    return _highest_everywhere(ctx, "HIRE", speed)


def parse_hire_floor(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，人力办公室联络速度小于{NUMBER}%时（其中包含基础联络速度{NUMBER}%），"
        rf"则联络速度额外\+{NUMBER}%（该加成全局效果唯一，不受其它加成影响）",
        buff,
    )
    return _fraction(found[1]), _fraction(found[3])


def apply_hire_floor(ctx, owner, buff_id, params):
    below, speed = params
    basic = const_json_loader[BUILDING_DATA]["hireData"]["basicSpeedBuff"]
    given = []
    for slot_id in _slots(ctx, "HIRE"):
        working = sum(staff.working for staff in ctx.staff if staff.slot_id == slot_id)
        if round(basic * working + _inner_room(ctx, slot_id).speed, 6) < below:
            given.append((slot_id, Contribution(speed=speed)))
    return tuple(given)


def parse_train_every(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，如训练室有干员在进行技能专精，则该干员的专精技能训练速度\+{NUMBER}%{HIGHEST}",
        buff,
    )
    return _fraction(found[1])


def apply_train_every(ctx, owner, buff_id, speed):
    return tuple(
        (slot_id, Contribution(speed=speed, pooled=True))
        for slot_id in _slots(ctx, "TRAINING") if ctx.running.get(slot_id)
    )


# control center: dormitories

def _dorm_peaks(ctx, recover, members=None):
    return tuple(
        (staff.slot_id, Contribution(peaks=((staff.inst_id, "control-dorm", recover),)))
        for staff in ctx.staff
        if staff.room_type == "DORMITORY" and (members is None or staff.char_id in members)
    )


def parse_dorm_every(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，所有宿舍内所有干员的心情每小时恢复\+{NUMBER}{HIGHEST}", buff)
    return round(float(found[1]) * AP_PER_MORALE, 6)


def apply_dorm_every(ctx, owner, buff_id, recover):
    return _dorm_peaks(ctx, recover)


def parse_dorm_tag(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，所有宿舍内(.+?)的心情每小时恢复\+{NUMBER}{HIGHEST}", buff)
    return _group(buff_id, buff, found[1]), round(float(found[2]) * AP_PER_MORALE, 6)


def apply_dorm_tag(ctx, owner, buff_id, params):
    members, recover = params
    return _dorm_peaks(ctx, recover, members)


def parse_dorm_partner(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，所有宿舍内所有干员的心情每小时恢复\+{NUMBER}{HIGHEST}；"
        rf"当与(.+?)一起进驻控制中枢时，\2的心情每小时恢复\+{NUMBER}",
        buff,
    )
    return (
        round(float(found[1]) * AP_PER_MORALE, 6), _named(buff_id, found[2]),
        round(float(found[3]) * AP_PER_MORALE, 6),
    )


def apply_dorm_partner(ctx, owner, buff_id, params):
    recover, ids, extra = params
    partners = tuple(
        (staff.inst_id, extra) for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.char_id in ids
    )
    own = (_to_own(owner, morale=partners),) if partners else ()
    return own + _dorm_peaks(ctx, recover)


# control center: recovery of the working staff elsewhere (term cc.c.sui2_1: per operator the largest of the three)

def _term_rooms(buff_id, buff, name):
    """The room types a facility-list term names."""
    lines = _term_table()[_term(buff_id, buff, name)]["description"].split("\n")
    rooms = const_json_loader[BUILDING_DATA]["rooms"].json_obj
    room_types = {room["name"]: room_type for room_type, room in rooms.items()}
    room_types["人力办公室"] = "HIRE"  # the terms' name for the office
    names = lines[-1].split("、")
    if len(lines) != 2 or any(one not in room_types for one in names):
        raise UnparsedBuff(f"{buff_id}: {name} is not a room list")
    return frozenset(room_types[one] for one in names)


def _others(ctx, recovery):
    """One "others" peak per working operator of a running room; recovery: room type -> ap/s."""
    return tuple(
        (staff.slot_id, Contribution(peaks=((staff.inst_id, "others", recovery[staff.room_type]),)))
        for staff in ctx.staff
        if staff.working and recovery.get(staff.room_type) and ctx.running.get(staff.slot_id, True)
    )


def parse_lonely(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(部分设施)内处于工作状态的干员心情每小时恢复\+{NUMBER}；"
        r"同时控制中枢内(部分技能)可以为(其他设施)内处于工作状态的干员额外提供心情恢复",
        buff,
    )
    skills = term_names(_term(buff_id, buff, found[3]))
    if skills is None:
        raise UnparsedBuff(f"{buff_id}: {found[3]} is not a skill list")
    return (
        _term_rooms(buff_id, buff, found[1]), round(float(found[2]) * AP_PER_MORALE, 6),
        frozenset(skills), _term_rooms(buff_id, buff, found[4]),
    )


def apply_lonely(ctx, owner, buff_id, params):
    base_rooms, base, skills, extra_rooms = params
    buffs = const_json_loader[BUILDING_DATA]["buffs"]
    holders = sum(
        any(buffs[held]["buffName"] in skills for held in staff.buff_ids)
        for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.working
    )
    # PRTS note on 公事公办: each of the 部分技能 adds 0.05.
    extra = round(0.05 * AP_PER_MORALE * holders, 6)
    return _others(ctx, {
        room_type: (base if room_type in base_rooms else 0) + (extra if room_type in extra_rooms else 0)
        for room_type in base_rooms | extra_rooms
    })


def parse_lit(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(其他设施)内处于工作状态的干员心情每小时恢复\+{NUMBER}；"
        rf"同时每有(\d+)点(.+?)，则额外\+{NUMBER}，（与控制中枢加成有特殊比较规则）",
        buff,
    )
    return (
        _term_rooms(buff_id, buff, found[1]), round(float(found[2]) * AP_PER_MORALE, 6), int(found[3]),
        _term(buff_id, buff, found[4]), round(float(found[5]) * AP_PER_MORALE, 6),
    )


def apply_lit(ctx, owner, buff_id, params):
    rooms, base, step, term, per = params
    # 〔本地近似〕 每N点 steps by floor.
    recover = round(base + per * floor(ctx.counters.get(term, 0) / step), 6)
    return _others(ctx, dict.fromkeys(rooms, recover))


def parse_banner(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，(其他设施)内处于工作状态的干员心情每小时恢复\+{NUMBER}，"
        rf"当(.+?)进驻中枢时额外\+{NUMBER}（与控制中枢加成有特殊比较规则）",
        buff,
    )
    return (
        _term_rooms(buff_id, buff, found[1]), round(float(found[2]) * AP_PER_MORALE, 6),
        _named(buff_id, found[3]), round(float(found[4]) * AP_PER_MORALE, 6),
    )


def apply_banner(ctx, owner, buff_id, params):
    rooms, base, ids, extra = params
    recover = round(base + (extra if _members(ctx, owner.slot_id, ids) else 0), 6)
    return _others(ctx, dict.fromkeys(rooms, recover))


# control center: own morale terms cancelled

def parse_reset_self(buff_id, buff):
    found = _match(buff_id, r"当与(.+?)一起进驻控制中枢时，消除自身心情消耗的影响", buff)
    return _named(buff_id, found[1])


def parse_reset_group(buff_id, buff):
    found = _match(buff_id, r"进驻控制中枢时，消除当前控制中枢内所有(.+?)干员自身心情消耗的影响", buff)
    return _group(buff_id, buff, found[1])


def _reset(ctx, owner, targets):
    """Gives back what each target's own skills take from her; the base and room-wide drain stay."""
    # 〔本地近似〕 自身心情消耗的影响 = the extra drain of the target's own skills.
    result = _inner_room(ctx, owner.slot_id)
    given = []
    for target in targets:
        lost = sum(
            delta for holder, _, part in result.parts if holder == target.inst_id
            for inst_id, delta in part.morale if inst_id == target.inst_id and delta < 0
        )
        if lost:
            given.append((target.inst_id, round(-lost, 6)))
    return (_to_own(owner, morale=tuple(given)),) if given else ()


def apply_reset_self(ctx, owner, buff_id, ids):
    return _reset(ctx, owner, [owner] if _members(ctx, owner.slot_id, ids) else [])


def apply_reset_group(ctx, owner, buff_id, ids):
    return _reset(ctx, owner, [
        staff for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.char_id in ids
    ])


# control center: 深海猎人 in the factories

def parse_abyssal(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，控制中枢内所有干员的心情每小时恢复\+{NUMBER}；"
        r"基建内（不包含副手及活动室使用者）(.+?)干员获得特殊加成（与部分技能有特殊叠加规则）",
        buff,
    )
    members = _group(buff_id, buff, found[2])
    rule = MARKUP.sub("", _term_table()[_term(buff_id, buff, "特殊加成")]["description"])
    numbers = re.fullmatch(
        rf"每有1个(.+?)干员进驻制造站，则控制中枢给每个进驻\1的制造站提供{NUMBER}%生产力，"
        rf"最多给单个制造站提供{NUMBER}%生产力", rule,
    )
    if numbers is None or numbers[1] != found[2]:
        raise UnparsedBuff(f"{buff_id}: 特殊加成 cannot be read")
    return round(float(found[1]) * AP_PER_MORALE, 6), members, _fraction(numbers[2]), _fraction(numbers[3])


def apply_abyssal(ctx, owner, buff_id, params):
    recover, members, per, cap = params
    # 〔本地近似〕 N counts the members of all factories, tired ones included.
    counts = {slot_id: _members(ctx, slot_id, members) for slot_id in _slots(ctx, "MANUFACTURE")}
    speed = round(min(cap, per * sum(counts.values())), 6)
    given = [_to_own(owner, room_morale=recover)]
    for slot_id, count in counts.items():
        if not count or _holds(ctx, slot_id, ZEROING_FAMILY):
            continue
        blocked = 0.0
        if _holds(ctx, slot_id, BLOCKED_FAMILY):
            blocked = sum(
                part.speed for _, held, part in _inner_room(ctx, slot_id).parts
                if family_of(held) == BLOCKED_FAMILY
            )
        given.append((slot_id, Contribution(speed=round(speed - blocked, 6))))
    return tuple(given)


# power stations

def parse_factory_partner(buff_id, buff):
    found = _match(buff_id, rf"进驻发电站时，(.+?)所在的制造站生产力\+{NUMBER}%", buff)
    return Group(ids=_named(buff_id, found[1]), speed=_fraction(found[2]))


def apply_factory_partner(ctx, owner, buff_id, group):
    # PRTS 后勤技能的特殊联动 revid 439623: “滴滴，启动！” does not count a tired partner.
    return tuple(
        (slot_id, Contribution(speed=group.speed))
        for slot_id in _slots(ctx, "MANUFACTURE") if _members(ctx, slot_id, group.ids, working=True)
    )


def parse_drone_partner(buff_id, buff):
    found = _match(
        buff_id, rf"进驻发电站时，无人机充能速度\+{NUMBER}%，如果(.+?)进驻在制造站，则无人机充能速度额外\+{NUMBER}%", buff,
    )
    return _fraction(found[1]), _named(buff_id, found[2]), _fraction(found[3])


def apply_drone_partner(ctx, owner, buff_id, params):
    base, ids, extra = params
    present = any(_members(ctx, slot_id, ids) for slot_id in _slots(ctx, "MANUFACTURE"))
    return ((owner.slot_id, Contribution(speed=round(base + (extra if present else 0), 6))),)


ENTRIES = (
    BaseSkill(id="control_tra_spd", room="CONTROL", remote=RemoteFamily(parse_every, apply_every)),
    BaseSkill(id="control_prod_spd", room="CONTROL", remote=RemoteFamily(parse_every, apply_every)),
    BaseSkill(id="control_token_tra_spd", room="CONTROL", remote=RemoteFamily(parse_crewmate, apply_crewmate)),
    BaseSkill(id="control_token_prod_spd", room="CONTROL", remote=RemoteFamily(parse_platforms, apply_platforms)),
    BaseSkill(id="control_token_prod_spd2", room="CONTROL", remote=RemoteFamily(parse_crewmate, apply_crewmate)),
    BaseSkill(id="control_token_prod_spd3", room="CONTROL", remote=RemoteFamily(parse_crewmate, apply_crewmate)),
    BaseSkill(
        id="control_prod_fraction", room="CONTROL", remote=RemoteFamily(parse_factory_group, apply_factory_group),
    ),
    BaseSkill(id="control_bd_spd", room="CONTROL", remote=RemoteFamily(parse_factory_group, apply_factory_group)),
    BaseSkill(id="control_mp_psk", room="CONTROL", remote=RemoteFamily(parse_recipe_group, apply_recipe_group)),
    BaseSkill(id="control_tra_limit&spd", room="CONTROL", remote=RemoteFamily(parse_post_group, apply_post_group)),
    BaseSkill(id="control_tra_limit&spd2", room="CONTROL", remote=RemoteFamily(parse_post_group, apply_post_group)),
    BaseSkill(id="control_tra_limit&spd3", room="CONTROL", remote=RemoteFamily(parse_full_post, apply_full_post)),
    BaseSkill(id="control_meeting&ord", room="CONTROL", remote=RemoteFamily(parse_partner_post, apply_partner_post)),
    BaseSkill(
        id="control_mp_bd&trade", room="CONTROL",
        counters=(ResourceFamily(0, parse_passion_trade, produce_passion),),
        remote=RemoteFamily(parse_passion_trade, apply_passion_trade),
    ),
    BaseSkill(id="control_prod_bd_spd", room="CONTROL", remote=RemoteFamily(parse_passion_gold, apply_passion_gold)),
    BaseSkill(
        id="control_prod_tra_spd", room="CONTROL",
        counters=(ResourceFamily(1, parse_facility_counters, produce_facility_counters),),  # reads rooms:*
        remote=RemoteFamily(parse_balance, apply_balance),
    ),
    BaseSkill(
        id="control_meeting_spd&bd", room="CONTROL",
        counters=(ResourceFamily(0, parse_passion_side, produce_passion),),
        remote=RemoteFamily(parse_passion_side, apply_passion_side),
    ),
    BaseSkill(
        id="control_hire_spd&bd", room="CONTROL",
        counters=(ResourceFamily(0, parse_passion_side, produce_passion),),
        remote=RemoteFamily(parse_passion_side, apply_passion_side),
    ),
    BaseSkill(id="control_upMeetingSpeed", room="CONTROL", remote=RemoteFamily(parse_clue_speed, apply_clue_speed)),
    BaseSkill(
        id="control_meeting&mp_cost", room="CONTROL", remote=RemoteFamily(parse_clue_headcount, apply_clue_headcount),
    ),
    BaseSkill(id="control_meeting_bd", room="CONTROL", remote=RemoteFamily(parse_clue_crew, apply_clue_crew)),
    BaseSkill(id="control_mp&meet_spd", room="CONTROL", remote=RemoteFamily(parse_clue_partner, apply_clue_partner)),
    BaseSkill(id="control_clue_cost", room="CONTROL", remote=RemoteFamily(parse_clue_boost, apply_clue_boost)),
    BaseSkill(id="control_clue_faction", room="CONTROL", remote=RemoteFamily(parse_clue_faction, apply_clue_faction)),
    BaseSkill(
        id="control_clue_cost&faction", room="CONTROL", remote=RemoteFamily(parse_clue_missing, apply_clue_missing),
    ),
    BaseSkill(id="control_hire_spd_all", room="CONTROL", remote=RemoteFamily(parse_hire_every, apply_hire_every)),
    BaseSkill(id="control_hire_spd", room="CONTROL", remote=RemoteFamily(parse_hire_floor, apply_hire_floor)),
    BaseSkill(id="control_train_spd", room="CONTROL", remote=RemoteFamily(parse_train_every, apply_train_every)),
    BaseSkill(id="control_dorm_rec", room="CONTROL", remote=RemoteFamily(parse_dorm_every, apply_dorm_every)),
    BaseSkill(id="control_dorm_rec_tag", room="CONTROL", remote=RemoteFamily(parse_dorm_tag, apply_dorm_tag)),
    BaseSkill(id="control_dorm_rec2", room="CONTROL", remote=RemoteFamily(parse_dorm_partner, apply_dorm_partner)),
    BaseSkill(id="control_mp_lonely", room="CONTROL", remote=RemoteFamily(parse_lonely, apply_lonely)),
    BaseSkill(id="control_mp_bd_cost_expand", room="CONTROL", remote=RemoteFamily(parse_lit, apply_lit)),
    BaseSkill(id="control_mp_expand_double", room="CONTROL", remote=RemoteFamily(parse_banner, apply_banner)),
    BaseSkill(id="control_mp_cost_reset", room="CONTROL", remote=RemoteFamily(parse_reset_self, apply_reset_self)),
    BaseSkill(id="control_facCostReset", room="CONTROL", remote=RemoteFamily(parse_reset_group, apply_reset_group)),
    BaseSkill(id="control_mp_aegir2", room="CONTROL", remote=RemoteFamily(parse_abyssal, apply_abyssal)),
    BaseSkill(id="power_prod_spd_P", room="POWER", remote=RemoteFamily(parse_factory_partner, apply_factory_partner)),
    BaseSkill(id="power_rec_spd_P2", room="POWER", remote=RemoteFamily(parse_drone_partner, apply_drone_partner)),
    BaseSkill(
        id="control_dorm_bd", room="CONTROL", counters=(ResourceFamily(0, parse_passion_dorm, produce_passion_dorm),),
    ),
)
