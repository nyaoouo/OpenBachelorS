from dataclasses import replace
from math import floor
from typing import NamedTuple

from ...const.filepath import BUILDING_DATA, CHARACTER_TABLE, UNIEQUIP_TABLE
from ...util.const_json_loader import const_json_loader
from .base import (
    BaseSkill,
    Contribution,
    Family,
    PostFamily,
    ResourceFamily,
    UnparsedBuff,
    extra_recruit_slots,
    facility_count,
    family_of,
)
from .control import _ap, _recover
from .remote import NUMBER, TERM, _group, _match, _named, _term


FULL_MORALE = 24
SWAP_FAMILY = "dorm_exchangeAp"
# The texts that several families share.
ENTER = "进驻宿舍时，"
ONE = rf"{ENTER}使该宿舍内(除自身以外)?心情未满的某个干员每小时恢复\+{NUMBER}（同种效果取最高）"
ALL = rf"{ENTER}该宿舍内所有干员的心情每小时恢复\+{NUMBER}"
HIGHEST = "（同种效果取最高）"
SUM_HIGHEST = "（叠加后的最终值同种效果取最高）"


class Single(NamedTuple):
    value: float  # ap/s on the target
    anyone: bool = False  # the owner may be her own target
    preferred: frozenset = frozenset()
    extra: float = 0.0  # on top when the target is preferred
    own: float = 0.0  # ap/s on the owner


def full_morale(staff):
    return staff.ap >= _ap(FULL_MORALE)


def seated(ctx, slot_id):
    return [staff for staff in ctx.staff if staff.slot_id == slot_id]


def _not_full(ctx, slot_id):
    return [staff for staff in seated(ctx, slot_id) if not full_morale(staff)]


def _peaks(ctx, owner, recover, *, others_only=False):
    """One "all" term per operator of the owner's dormitory; recover: staff -> ap/s."""
    return tuple(
        (staff.inst_id, "all", round(recover(staff), 6))
        for staff in seated(ctx, owner.slot_id) if not (others_only and staff.inst_id == owner.inst_id)
    )


def _everyone(ctx, owner, recover):
    return Contribution(peaks=_peaks(ctx, owner, lambda staff: recover))


def _raised(parts, givers, targets, extra):
    """The parts with the givers' "all" terms raised for the targets."""
    return tuple(
        (giver, buff_id, replace(part, peaks=tuple(
            (inst_id, kind, round(value + extra, 6) if kind == "all" and inst_id in targets else value)
            for inst_id, kind, value in part.peaks
        )) if giver.inst_id in givers else part)
        for giver, buff_id, part in parts
    )


def _level(ctx, owner):
    return ctx.rooms[owner.slot_id][1]


# own recovery

def parse_self(buff_id, buff):
    return _recover(_match(buff_id, rf"{ENTER}自身心情每小时恢复\+{NUMBER}", buff)[1])


def apply_self(ctx, owner, buff_id, recover):
    return Contribution(morale=((owner.inst_id, recover),))


def parse_self_company(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}自身心情每小时恢复\+{NUMBER}；如果该宿舍内有其他干员，则每人额外为自身心情每小时恢复\+{NUMBER}",
        buff,
    )
    return _recover(found[1]), _recover(found[2])


def apply_self_company(ctx, owner, buff_id, params):
    base, per = params
    others = len(seated(ctx, owner.slot_id)) - 1
    return apply_self(ctx, owner, buff_id, round(base + per * others, 6))


def parse_alone(buff_id, buff):
    found = _match(buff_id, rf"{ENTER}自身心情每小时恢复\+{NUMBER}，同时无法获得其他来源提供的心情恢复效果", buff)
    return _recover(found[1])


def apply_alone(ctx, owner, buff_id, recover):
    return Contribution(alone=((owner.inst_id, recover),))


# one target

def parse_single(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ONE}(?:，如果目标是(.+?)(?:成员和(.+?)|干员)?，则恢复效果额外\+{NUMBER})?"
        rf"(?:；同时自身心情每小时恢复\+{NUMBER})?",
        buff,
    )
    preferred = frozenset()
    for name in (found[3], found[4]):
        if name:  # a tagged name is a term's member list, an untagged one an operator
            preferred |= _group(buff_id, buff, name) if TERM.search(buff["description"]) else _named(buff_id, name)
    return Single(
        value=_recover(found[2]), anyone=not found[1], preferred=preferred,
        extra=_recover(found[5] or 0), own=_recover(found[6] or 0),
    )


def apply_single(ctx, owner, buff_id, rule):
    own = ((owner.inst_id, rule.own),) if rule.own else ()
    candidates = [
        staff for staff in _not_full(ctx, owner.slot_id) if rule.anyone or staff.inst_id != owner.inst_id
    ]
    if not candidates:
        return Contribution(morale=own)
    # The dormitory's target stays; 〔本地近似〕 a preferred operator only adds the extra when she is the target.
    lock = ctx.locks.get(owner.slot_id)
    target = next(
        (staff for staff in candidates if staff.inst_id == lock),
        min(candidates, key=lambda staff: (staff.ap, staff.index)),
    )
    value = rule.value + (rule.extra if target.char_id in rule.preferred else 0)
    return Contribution(single=(target.inst_id, round(value, 6)), morale=own)


def parse_shared(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}使心情未满的宿舍成员，平均分配到总计每小时心情恢复\+{NUMBER}的加成"
        r"（该技能对单名干员和多名干员生效时，同种效果分别取最高）",
        buff,
    )
    return _recover(found[1])


def apply_shared(ctx, owner, buff_id, total):
    targets = _not_full(ctx, owner.slot_id)
    if len(targets) == 1:
        return Contribution(single=(targets[0].inst_id, total))
    return Contribution(peaks=tuple((staff.inst_id, "all", round(total / len(targets), 6)) for staff in targets))


# everyone in the dormitory

def parse_all(buff_id, buff):
    return _recover(_match(buff_id, rf"{ALL}{HIGHEST}", buff)[1])


def apply_all(ctx, owner, buff_id, recover):
    return _everyone(ctx, owner, recover)


def parse_all_self(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}(?:自身心情每小时恢复([+-]\d+(?:\.\d+)?))?"
        rf"(?:，?该宿舍内(除自身以外)?所有干员的心情每小时恢复\+{NUMBER}{HIGHEST})?",
        buff,
    )
    if found[1] is None and found[3] is None:
        raise UnparsedBuff(f"{buff_id} gives no recovery")
    return _recover(found[1] or 0), _recover(found[3] or 0), bool(found[2])


def apply_all_self(ctx, owner, buff_id, params):
    own, recover, others_only = params
    return Contribution(
        morale=((owner.inst_id, own),) if own else (),
        peaks=_peaks(ctx, owner, lambda staff: recover, others_only=others_only) if recover else (),
    )


def parse_all_group_extra(buff_id, buff):
    found = _match(buff_id, rf"{ALL}，如果目标是(.+?)干员，则恢复效果额外\+{NUMBER}{HIGHEST}", buff)
    return _recover(found[1]), _group(buff_id, buff, found[2]), _recover(found[3])


def apply_all_group_extra(ctx, owner, buff_id, params):
    base, members, extra = params
    return Contribution(peaks=_peaks(ctx, owner, lambda staff: base + (extra if staff.char_id in members else 0)))


def parse_all_unfull(buff_id, buff):
    found = _match(
        buff_id, rf"{ALL}(?:；同时该宿舍每有(\d+)名心情未满的干员，则恢复效果额外\+{NUMBER})?{HIGHEST}", buff,
    )
    return _recover(found[1]), int(found[2] or 1), _recover(found[3] or 0)


def apply_all_unfull(ctx, owner, buff_id, params):
    base, step, per = params
    # 〔本地近似〕 the owner counts among the operators whose morale is not full.
    return _everyone(ctx, owner, base + per * (len(_not_full(ctx, owner.slot_id)) // step))


def parse_all_level(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ALL}(?:{HIGHEST}|，同时当前宿舍每级为恢复效果额外\+{NUMBER}{SUM_HIGHEST})",
        buff,
    )
    return _recover(found[1]), _recover(found[2] or 0)


def apply_all_level(ctx, owner, buff_id, params):
    base, per = params
    return _everyone(ctx, owner, base + per * _level(ctx, owner))


def parse_all_tired(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}(?:该宿舍内所有干员心情每小时恢复\+{NUMBER}，同时)?"
        rf"该宿舍内心情(\d+)以下的干员恢复效果额外\+{NUMBER}{HIGHEST}",
        buff,
    )
    return _recover(found[1] or 0), int(found[2]), _recover(found[3])


def apply_all_tired(ctx, slot_id, owner, buff_id, params, parts):
    base, upto, extra = params
    low = {staff.inst_id for staff in seated(ctx, slot_id) if staff.ap <= _ap(upto)}
    own = any(
        giver.inst_id == owner.inst_id and any(kind == "all" for _, kind, _ in part.peaks) for giver, _, part in parts
    )
    # 〔本地近似〕 an 额外 without a base of its own adds to what her other skill gives everyone.
    if not base and own:
        return _raised(parts, {owner.inst_id}, low, extra)
    peaks = _peaks(ctx, owner, lambda staff: base + (extra if staff.inst_id in low else 0))
    return parts + ((owner, buff_id, Contribution(peaks=peaks)),)


def parse_all_stations(buff_id, buff):
    found = _match(buff_id, rf"{ALL}，同时每有(\d+)间发电站，则恢复效果额外\+{NUMBER}{SUM_HIGHEST}", buff)
    return _recover(found[1]), int(found[2]), _recover(found[3])


def apply_all_stations(ctx, owner, buff_id, params):
    base, step, per = params
    return _everyone(ctx, owner, base + per * (facility_count(ctx, "POWER") // step))


def parse_all_recruit(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}该宿舍内所有干员心情每小时恢复\+{NUMBER}，"
        rf"同时每个招募位（不包含初始招募位）额外\+{NUMBER}恢复效果{SUM_HIGHEST}",
        buff,
    )
    return _recover(found[1]), _recover(found[2])


def apply_all_recruit(ctx, owner, buff_id, params):
    base, per = params
    return _everyone(ctx, owner, base + per * extra_recruit_slots(ctx))


def parse_all_counter(buff_id, buff):
    found = _match(
        buff_id, rf"{ALL}，每有(\d+)点(.+?)，该宿舍内所有干员的心情每小时恢复额外\+{NUMBER}{HIGHEST}", buff,
    )
    return _recover(found[1]), int(found[2]), _term(buff_id, buff, found[3]), _recover(found[4])


def apply_all_counter(ctx, owner, buff_id, params):
    base, step, term, per = params
    # 〔本地近似〕 每N点 steps by floor.
    return _everyone(ctx, owner, base + per * floor(ctx.counters.get(term, 0) / step))


def _headcount(buff_id, buff):
    found = _match(
        buff_id,
        rf"{ENTER}基建内（不包含副手及活动室使用者）每名(.+?)干员为该宿舍内所有干员心情每小时恢复速度\+{NUMBER}"
        r"（最多生效(\d+)名，且同种效果取最高）",
        buff,
    )
    return found[1], _recover(found[2]), int(found[3])


def parse_all_group_count(buff_id, buff):
    name, per, cap = _headcount(buff_id, buff)
    return _group(buff_id, buff, name), per, cap


def parse_all_branch_count(buff_id, buff):
    name, per, cap = _headcount(buff_id, buff)
    branches = const_json_loader[UNIEQUIP_TABLE]["subProfDict"].copy()
    ids = {branch_id for branch_id, branch in branches.items() if branch["subProfessionName"] == name}
    if not ids:
        raise UnparsedBuff(f"{buff_id}: {name} is not a branch")
    chars = const_json_loader[CHARACTER_TABLE]
    len(chars)  # loads a lazy table
    return frozenset(
        char_id for char_id, char in chars.json_obj.items() if char.get("subProfessionId") in ids
    ), per, cap


def apply_all_count(ctx, owner, buff_id, params):
    members, per, cap = params
    count = sum(staff.char_id in members and staff.room_type != "PRIVATE" for staff in ctx.staff)
    return _everyone(ctx, owner, per * min(cap, count))


def parse_boost(buff_id, buff):
    found = _match(buff_id, rf"{ENTER}(.+?)对该宿舍中(.+?)干员恢复效果额外\+{NUMBER}", buff)
    return _named(buff_id, found[1]), _group(buff_id, buff, found[2]), _recover(found[3])


def apply_boost(ctx, slot_id, owner, buff_id, params, parts):
    boosted, members, extra = params
    givers = {staff.inst_id for staff in seated(ctx, slot_id) if staff.char_id in boosted}
    targets = {staff.inst_id for staff in seated(ctx, slot_id) if staff.char_id in members}
    # 〔本地近似〕 raises the named operator's "all" terms for the group, herself included.
    return _raised(parts, givers, targets, extra)


# counters

def parse_single_bar(buff_id, buff):
    found = _match(buff_id, rf"{ONE}，同时当前宿舍每级提供(\d+)个(.+?)", buff)
    return Single(value=_recover(found[2]), anyone=not found[1]), _term(buff_id, buff, found[4]), int(found[3])


def apply_single_bar(ctx, owner, buff_id, params):
    return apply_single(ctx, owner, buff_id, params[0])


def parse_all_dream(buff_id, buff):
    found = _match(buff_id, rf"{ALL}{HIGHEST}，同时当前宿舍每级提供(\d+)层(.+?)", buff)
    return _recover(found[1]), _term(buff_id, buff, found[3]), int(found[2])


def apply_all_dream(ctx, owner, buff_id, params):
    return _everyone(ctx, owner, params[0])


def produce_beside(ctx, owner, buff_id, params):
    _, term, per_level = params
    return ((term, per_level * _level(ctx, owner)),)


def parse_dish(buff_id, buff):
    found = _match(buff_id, rf"{ENTER}当前宿舍每级提供(\d+)层(.+?)", buff)
    return _term(buff_id, buff, found[2]), int(found[1])


def produce_dish(ctx, owner, buff_id, params):
    term, per_level = params
    return ((term, per_level * _level(ctx, owner)),)


def parse_convert(buff_id, buff):
    found = _match(buff_id, rf"{ENTER}每(\d+)[个层](.+?)转化为(\d+)点(.+?)", buff)
    return _term(buff_id, buff, found[2]), int(found[1]), _term(buff_id, buff, found[4]), int(found[3])


def produce_convert(ctx, owner, buff_id, params):
    source, step, target, gain = params
    return ((target, floor(ctx.counters.get(source, 0) / step) * gain),)


def parse_occupants(buff_id, buff):
    found = _match(buff_id, rf"{ENTER}该宿舍内每有(\d+)名干员，(.+?)\+(\d+)", buff)
    return _term(buff_id, buff, found[2]), int(found[1]), int(found[3])


def produce_occupants(ctx, owner, buff_id, params):
    term, step, gain = params
    return ((term, len(seated(ctx, owner.slot_id)) // step * gain),)


# at seating

def parse_swap(buff_id, buff):
    _match(buff_id, rf"{ENTER}如果自身为满心情，则与当前宿舍前一位进驻的干员互换心情", buff)


def apply_swap(ctx, owner, buff_id, params):
    return Contribution()  # building.dormitory swaps when she takes the seat


def swaps_morale(staff):
    """Whether she holds a readable 患难之交."""
    buffs = const_json_loader[BUILDING_DATA]["buffs"]
    for buff_id in staff.buff_ids:
        if family_of(buff_id) == SWAP_FAMILY:
            try:
                parse_swap(buff_id, buffs[buff_id])
            except UnparsedBuff:
                continue  # the overview reports it
            return True
    return False


ENTRIES = (
    BaseSkill(id="dorm_rec_oneself", room="DORMITORY", effect=Family(parse_self, apply_self)),
    BaseSkill(id="dorm_rec_oneself2", room="DORMITORY", effect=Family(parse_self_company, apply_self_company)),
    BaseSkill(id="dorm_recExcludeOther", room="DORMITORY", effect=Family(parse_alone, apply_alone)),
    BaseSkill(id="dorm_rec_single", room="DORMITORY", effect=Family(parse_single, apply_single)),
    BaseSkill(id="dorm_rec_single_power", room="DORMITORY", effect=Family(parse_single, apply_single)),
    BaseSkill(id="dorm_rec_single_P", room="DORMITORY", effect=Family(parse_single, apply_single)),
    BaseSkill(id="dorm_rec_single&tag", room="DORMITORY", effect=Family(parse_single, apply_single)),
    BaseSkill(id="dorm_rec_single&oneself", room="DORMITORY", effect=Family(parse_single, apply_single)),
    BaseSkill(
        id="dorm_rec_bd_n1_n3", room="DORMITORY",
        effect=Family(parse_single_bar, apply_single_bar),
        counters=(ResourceFamily(0, parse_single_bar, produce_beside),),
    ),
    BaseSkill(id="dorm_rec_all&single", room="DORMITORY", effect=Family(parse_shared, apply_shared)),
    BaseSkill(id="dorm_rec_all", room="DORMITORY", effect=Family(parse_all, apply_all)),
    BaseSkill(id="dorm_rec_all&oneself", room="DORMITORY", effect=Family(parse_all_self, apply_all_self)),
    BaseSkill(id="dorm_rec_all&tag", room="DORMITORY", effect=Family(parse_all_group_extra, apply_all_group_extra)),
    BaseSkill(id="dorm_rec_all&unfull", room="DORMITORY", effect=Family(parse_all_unfull, apply_all_unfull)),
    BaseSkill(id="dorm_rec_all&lv", room="DORMITORY", effect=Family(parse_all_level, apply_all_level)),
    BaseSkill(id="dorm_powToRecAll", room="DORMITORY", effect=Family(parse_all_stations, apply_all_stations)),
    BaseSkill(id="dorm_hireToRecAll", room="DORMITORY", effect=Family(parse_all_recruit, apply_all_recruit)),
    BaseSkill(id="dorm_rec_all&bd", room="DORMITORY", effect=Family(parse_all_counter, apply_all_counter)),
    BaseSkill(id="dorm_rec_all&group", room="DORMITORY", effect=Family(parse_all_group_count, apply_all_count)),
    BaseSkill(id="dorm_rec_all&profession", room="DORMITORY", effect=Family(parse_all_branch_count, apply_all_count)),
    BaseSkill(
        id="dorm_rec_bd_n1_n2", room="DORMITORY",
        effect=Family(parse_all_dream, apply_all_dream), counters=(ResourceFamily(0, parse_all_dream, produce_beside),),
    ),
    BaseSkill(id=SWAP_FAMILY, room="DORMITORY", effect=Family(parse_swap, apply_swap)),
    BaseSkill(id="dorm_rec_all&tired", room="DORMITORY", post=PostFamily(parse_all_tired, apply_all_tired)),
    BaseSkill(id="dorm_rec_toone", room="DORMITORY", post=PostFamily(parse_boost, apply_boost)),
    BaseSkill(id="dorm_rec_bd_dungeon", room="DORMITORY", counters=(ResourceFamily(0, parse_dish, produce_dish),)),
    BaseSkill(id="dorm_bd_num", room="DORMITORY", counters=(ResourceFamily(0, parse_occupants, produce_occupants),)),
    # phase 1: reads 小节 and 梦境
    BaseSkill(id="dorm_rec_bd_n1", room="DORMITORY", counters=(ResourceFamily(1, parse_convert, produce_convert),)),
)
