from typing import NamedTuple

from ...const.filepath import BUILDING_DATA, CHARACTER_TABLE
from ...util.const_json_loader import const_json_loader
from .base import (
    AP_PER_MORALE, BaseSkill, Contribution, Family, ResourceFamily, UnparsedBuff, term_members,
)
from .remote import (
    NUMBER, _group, _match, _members, _morale, _named, _slots, _term, _term_table,
)


class Gain(NamedTuple):
    term: str
    amount: int
    drain: float = 0.0  # ap/s on the owner, + == consumes less
    room: float = 0.0  # ap/s on the whole control center
    above: float | None = None  # the owner's morale must be above this
    upto: float | None = None  # the owner's morale must be this or below


def _recover(printed):
    return round(float(printed) * AP_PER_MORALE, 6)


def _ap(morale):
    return morale * const_json_loader[BUILDING_DATA]["manpowerDisplayFactor"]


def _own(owner, drain):
    return Contribution(morale=((owner.inst_id, drain),)) if drain else Contribution()


def _crew(ctx, owner, ids):
    """The control center operators of a list, tired ones included."""
    return [staff for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.char_id in ids]


def _alter_operators():
    table = const_json_loader[CHARACTER_TABLE]
    len(table)  # loads a lazy table
    return frozenset(char_id for char_id, char in table.json_obj.items() if char.get("isSpChar"))


# morale of the control center

def parse_room(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，控制中枢内所有干员的心情每小时恢复\+{NUMBER}", buff)
    return _recover(found[1])


def apply_room(ctx, owner, buff_id, recover):
    return Contribution(room_morale=recover)


def parse_pair(buff_id, buff):
    found = _match(buff_id, rf"当与(.+?)一起进驻控制中枢时，自身和\1心情每小时恢复\+{NUMBER}", buff)
    return _named(buff_id, found[1]), _recover(found[2])


def apply_pair(ctx, owner, buff_id, params):
    ids, recover = params
    partners = _crew(ctx, owner, ids)
    if not partners:
        return Contribution()
    return Contribution(morale=tuple((staff.inst_id, recover) for staff in (owner, *partners)))


def parse_duo(buff_id, buff):
    found = _match(buff_id, rf"当与(.+?)进驻控制中枢一起工作时，控制中枢内所有干员心情每小时恢复\+{NUMBER}", buff)
    return _named(buff_id, found[1]), _recover(found[2])


def apply_duo(ctx, owner, buff_id, params):
    ids, recover = params
    # PRTS 后勤技能的特殊联动 revid 439623: 浮生得闲 does not count a tired partner.
    return Contribution(room_morale=recover if _members(ctx, owner.slot_id, ids, working=True) else 0.0)


def parse_faction_share(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，控制中枢内每个(.+?)干员可使该派系干员额外恢复心情，"
        rf"同时每人可使控制中枢内所有干员的心情每小时恢复\+{NUMBER}",
        buff,
    )
    return _group(buff_id, buff, found[1]), _recover(found[2])


def apply_faction_share(ctx, owner, buff_id, params):
    ids, own = params
    members = _crew(ctx, owner, ids)
    # PRTS note on 坚毅随和: everybody gets 0.05 per member, the printed value goes to the members themselves.
    share = round(own * len(members), 6)
    # 〔本地近似〕 each member gets the printed value once per member.
    return Contribution(
        room_morale=_recover(0.05) * len(members), morale=tuple((staff.inst_id, share) for staff in members),
    )


def parse_faction_room(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，控制中枢内每个(.+?)干员可使控制中枢内所有干员的心情每小时恢复"
        rf"\+{NUMBER}",
        buff,
    )
    # The 异格 term lists no names: the character table flags them.
    ids = _alter_operators() if found[1] == "异格" else _group(buff_id, buff, found[1])
    return ids, _recover(found[2])


def apply_faction_room(ctx, owner, buff_id, params):
    ids, recover = params
    return Contribution(room_morale=round(recover * len(_crew(ctx, owner, ids)), 6))


def parse_aegir(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，每有1个(.+?)干员进驻在宿舍以外的设施，则自身心情每小时消耗\+{NUMBER}；"
        rf"反之则自身心情每小时恢复\+{NUMBER}，如果进驻在宿舍内的\1干员为满心情，则额外\+{NUMBER}",
        buff,
    )
    return _group(buff_id, buff, found[1]), _morale(found[2]), _recover(found[3]), _recover(found[4])


def apply_aegir(ctx, owner, buff_id, params):
    ids, drain, recover, full = params
    # 〔本地近似〕 one term per member outside and one per member inside a dormitory, without a cap.
    total = 0
    for staff in ctx.staff:
        if staff.char_id not in ids or staff.room_type == "PRIVATE":
            continue
        if staff.room_type != "DORMITORY":
            total += drain
        else:
            total += recover + (full if staff.ap >= _ap(24) else 0)
    return _own(owner, round(total, 6))


# control center: counters, with the holder's own morale terms

def parse_recover_below(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，控制中枢内所有干员的心情每小时恢复\+{NUMBER}；当自身心情处于(\d+)以下时，(.+?)\+(\d+)",
        buff,
    )
    return Gain(
        term=_term(buff_id, buff, found[3]), amount=int(found[4]), room=_recover(found[1]), upto=int(found[2]),
    )


def parse_drain_gain(buff_id, buff):
    found = _match(
        buff_id, rf"进驻控制中枢时，自身心情每小时消耗\+{NUMBER}(?:；当自身心情大于(\d+)时)?，(.+?)\+(\d+)", buff,
    )
    return Gain(
        term=_term(buff_id, buff, found[3]), amount=int(found[4]), drain=_morale(found[1]),
        above=int(found[2]) if found[2] else None,
    )


def apply_gain(ctx, owner, buff_id, gain):
    return Contribution(room_morale=gain.room, morale=((owner.inst_id, gain.drain),) if gain.drain else ())


def produce_gain(ctx, owner, buff_id, gain):
    if gain.above is not None and owner.ap <= _ap(gain.above):
        return ()
    if gain.upto is not None and owner.ap > _ap(gain.upto):
        return ()
    return ((gain.term, gain.amount),)


def parse_two_ways(buff_id, buff):
    found = _match(
        buff_id,
        r"进驻控制中枢时，当自身心情大于(\d+)时，(.+?)\+(\d+)；当自身心情处于\1以下时，(.+?)\+(\d+)",
        buff,
    )
    threshold = int(found[1])
    return (
        Gain(term=_term(buff_id, buff, found[2]), amount=int(found[3]), above=threshold),
        Gain(term=_term(buff_id, buff, found[4]), amount=int(found[5]), upto=threshold),
    )


def produce_two_ways(ctx, owner, buff_id, gains):
    return tuple(entry for gain in gains for entry in produce_gain(ctx, owner, buff_id, gain))


def parse_counter_drain(buff_id, buff):
    found = _match(buff_id, rf"进驻控制中枢时，(.+?)处于(\d+)点及以上时，自身心情每小时消耗\+{NUMBER}", buff)
    # This text leaves the counter untagged, so the term table gives its id.
    terms = [term_id for term_id, term in _term_table().items() if term["termName"] == found[1]]
    if len(terms) != 1:
        raise UnparsedBuff(f"{buff_id}: {found[1]} is not one term")
    return terms[0], int(found[2]), _morale(found[3])


def apply_counter_drain(ctx, owner, buff_id, params):
    term, needed, drain = params
    return _own(owner, drain if ctx.counters.get(term, 0) >= needed else 0.0)


def parse_sui(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻控制中枢时，自身心情每小时消耗\+{NUMBER}；每个(.+?)干员进驻在宿舍和活动室以外的设施则"
        r"(.+?)\+(\d+)（最多(\d+)名）",
        buff,
    )
    gain = Gain(term=_term(buff_id, buff, found[3]), amount=int(found[4]), drain=_morale(found[1]))
    return gain, _group(buff_id, buff, found[2]), int(found[5])


def apply_sui(ctx, owner, buff_id, params):
    return _own(owner, params[0].drain)


def produce_sui(ctx, owner, buff_id, params):
    gain, ids, cap = params
    # 〔本地近似〕 the holder and tired members count.
    count = sum(staff.char_id in ids and staff.room_type not in ("DORMITORY", "PRIVATE") for staff in ctx.staff)
    return ((gain.term, gain.amount * min(count, cap)),)


def parse_headcount(buff_id, buff):
    found = _match(buff_id, r"进驻控制中枢时，控制中枢内每有1名(.+?)干员，则(.+?)\+(\d+)", buff)
    return Gain(term=_term(buff_id, buff, found[2]), amount=int(found[3])), _group(buff_id, buff, found[1])


def produce_headcount(ctx, owner, buff_id, params):
    gain, ids = params
    return ((gain.term, gain.amount * len(_crew(ctx, owner, ids))),)


def parse_virtual_stations(buff_id, buff):
    found = _match(
        buff_id, r"进驻控制中枢时，如果(.+?)进驻在发电站，发电站额外\+(\d+)（仅影响设施数量）", buff,
    )
    return _named(buff_id, found[1]), int(found[2])


def produce_virtual_stations(ctx, owner, buff_id, params):
    ids, amount = params
    # 〔本地近似〕 a tired Lancet-2 counts.
    present = any(_members(ctx, slot_id, ids) for slot_id in _slots(ctx, "POWER"))
    return (("rooms:POWER", amount),) if present else ()


ENTRIES = (
    BaseSkill(id="control_mp_cost", room="CONTROL", effect=Family(parse_room, apply_room)),
    BaseSkill(id="control_mp_cost_double", room="CONTROL", effect=Family(parse_pair, apply_pair)),
    BaseSkill(id="control_allCost_condChar", room="CONTROL", effect=Family(parse_duo, apply_duo)),
    BaseSkill(id="control_mp_cost&faction2", room="CONTROL", effect=Family(parse_faction_share, apply_faction_share)),
    BaseSkill(id="control_mp_cost&faction", room="CONTROL", effect=Family(parse_faction_room, apply_faction_room)),
    BaseSkill(id="control_mp_aegir1", room="CONTROL", effect=Family(parse_aegir, apply_aegir)),
    BaseSkill(
        id="control_mp_cost&bd1", room="CONTROL",
        effect=Family(parse_recover_below, apply_gain),
        counters=(ResourceFamily(0, parse_recover_below, produce_gain),),
    ),
    BaseSkill(
        id="control_mp_cost&bd2", room="CONTROL",
        effect=Family(parse_drain_gain, apply_gain), counters=(ResourceFamily(0, parse_drain_gain, produce_gain),),
    ),
    BaseSkill(id="control_mp_cost&bd3", room="CONTROL", effect=Family(parse_counter_drain, apply_counter_drain)),
    BaseSkill(
        id="control_mp_cost&bd_up", room="CONTROL",
        effect=Family(parse_sui, apply_sui), counters=(ResourceFamily(0, parse_sui, produce_sui),),
    ),
    BaseSkill(id="control_costToBD", room="CONTROL", counters=(ResourceFamily(0, parse_two_ways, produce_two_ways),)),
    BaseSkill(id="control_mp_bd", room="CONTROL", counters=(ResourceFamily(0, parse_headcount, produce_headcount),)),
    BaseSkill(id="control_mp_bd2", room="CONTROL", counters=(ResourceFamily(0, parse_headcount, produce_headcount),)),
    BaseSkill(
        id="control_pow_bot", room="CONTROL",
        counters=(ResourceFamily(0, parse_virtual_stations, produce_virtual_stations),),
    ),
)
