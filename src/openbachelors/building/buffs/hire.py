from . import meeting as text
from .base import (
    BaseSkill, Contribution, Family, RemoteFamily, ResourceFamily, UnparsedBuff, extra_recruit_slots, family_of,
)


VALUE = r"\d+(?:\.\d+)?"
NUMBER = rf"({VALUE})"
OFFICE = "进驻人力办公室时"
SPEED = rf"{OFFICE}，人脉资源的联络速度\+{NUMBER}%"
PER_SLOT = "每个招募位（不包含初始招募位）"


def parse_speed(buff_id, buff):
    found = text.match(buff_id, rf"{SPEED}(?:，心情每小时消耗([+-]{VALUE}))?", buff)
    return text.fraction(found[1]), text.morale(found[2])


def apply_speed(ctx, owner, buff_id, params):
    speed, cost = params
    return text.give(owner, speed, cost)


def parse_slot_relief(buff_id, buff):
    found = text.match(buff_id, rf"{SPEED}(?:，同时{PER_SLOT}使心情每小时消耗(-{NUMBER}))?", buff)
    return text.fraction(found[1]), text.morale(found[2])


def apply_slot_relief(ctx, owner, buff_id, params):
    speed, per_slot = params
    return text.give(owner, speed, round(per_slot * extra_recruit_slots(ctx), 6))


def parse_slot_speed(buff_id, buff):
    return text.fraction(text.match(buff_id, rf"{OFFICE}，{PER_SLOT}\+{NUMBER}%人脉资源的联络速度", buff)[1])


def apply_slot_speed(ctx, owner, buff_id, rate):
    return text.give(owner, rate * extra_recruit_slots(ctx))


def parse_partner(buff_id, buff):
    found = text.match(
        buff_id,
        rf"{SPEED}，心情每小时消耗(-{NUMBER})(?:，如果(.+?)进驻在控制中枢，则人脉资源的联络速度额外\+{NUMBER}%)?",
        buff,
    )
    ids = text.named(buff_id, found[4]) if found[4] else frozenset()
    return text.fraction(found[1]), text.morale(found[2]), ids, text.fraction(found[5])


def apply_partner(ctx, owner, buff_id, params):
    speed, cost, ids, extra = params
    present = any(staff.room_type == "CONTROL" and staff.char_id in ids for staff in ctx.staff)
    return text.give(owner, speed + (extra if present else 0), cost)


def parse_clue_speed(buff_id, buff):
    found = text.match(buff_id, rf"{SPEED}(?:，同时{PER_SLOT}额外\+{NUMBER}%会客室线索搜集速度)?", buff)
    return text.fraction(found[1]), text.fraction(found[2])


def apply_office_speed(ctx, owner, buff_id, params):
    return text.give(owner, params[0])


def apply_clue_speed(ctx, owner, buff_id, params):
    speed = round(params[1] * extra_recruit_slots(ctx), 6)
    if not speed:
        return ()
    return tuple(
        (slot_id, Contribution(speed=speed)) for slot_id, (kind, _) in ctx.rooms.items() if kind == "MEETING"
    )


def parse_tendency(buff_id, buff):
    found = text.match(
        buff_id, rf"{SPEED}，每产生1次联络次数，增加(.+?)线索的概率（工作时长和招募位影响概率）", buff,
    )
    return text.fraction(found[1]), text.clue_type(buff_id, found[2])


def refresh_clue_weights(ctx, slot_id, buffs, timestamp):
    """(clue type, weight) that one recruit refresh gained at this time adds."""
    for staff in ctx.staff:
        if staff.slot_id != slot_id or not staff.working:
            continue
        for buff_id in staff.buff_ids:
            if family_of(buff_id) != "hire_spd&clue2":
                continue
            try:
                _, clue_type = parse_tendency(buff_id, buffs[buff_id])
            except UnparsedBuff:
                continue
            # 〔本地近似〕 a refresh adds t × (1 + extra recruit slots) / 3.
            yield clue_type, text.tendency(staff, timestamp) * (1 + extra_recruit_slots(ctx)) / 3


def parse_dorm_level(buff_id, buff):
    found = text.match(buff_id, rf"{SPEED}，每间宿舍每级额外\+{NUMBER}%人脉资源的联络速度", buff)
    return text.fraction(found[1]), text.fraction(found[2])


def apply_dorm_level(ctx, owner, buff_id, params):
    base, rate = params
    levels = sum(level for kind, level in ctx.rooms.values() if kind == "DORMITORY")
    return text.give(owner, base + rate * levels)


def parse_resources(buff_id, buff):
    found = text.match(
        buff_id,
        rf"{SPEED}，每1点(.+?)额外\+{NUMBER}%联络速度，每1瓶(.+?)额外\+{NUMBER}%联络速度",
        buff,
    )
    rates = tuple(
        (text.term_id(buff_id, buff, name), text.fraction(rate))
        for name, rate in ((found[2], found[3]), (found[4], found[5]))
    )
    return text.fraction(found[1]), rates


def apply_resources(ctx, owner, buff_id, params):
    base, rates = params
    return text.give(owner, base + sum(rate * ctx.counters.get(term, 0) for term, rate in rates))


def parse_elite(buff_id, buff):
    found = text.match(
        buff_id,
        rf"{SPEED}，基建内（不包含副手及活动室）每有一间进驻(.+?)的设施，联络速度额外\+{NUMBER}%（最多(\d+)间）",
        buff,
    )
    return text.fraction(found[1]), text.group(buff_id, buff, found[2]), text.fraction(found[3]), int(found[4])


def apply_elite(ctx, owner, buff_id, params):
    base, ids, rate, cap = params
    # 〔本地近似〕 every staffed facility counts, the office itself and tired elites included.
    count = len({staff.slot_id for staff in ctx.staff if staff.char_id in ids and staff.room_type != "PRIVATE"})
    return text.give(owner, base + rate * min(count, cap))


def parse_slot_resource(buff_id, buff):
    # The table's 人间烟火 text has a stray "<" before the name.
    found = text.match(buff_id, rf"{OFFICE}(?:，人脉资源的联络速度\+{NUMBER}%，同时)?，?{PER_SLOT}\+(\d+)点<?(.+)", buff)
    return text.fraction(found[1]), int(found[2]), text.term_id(buff_id, buff, found[3])


def produce_slot_resource(ctx, owner, buff_id, params):
    _, gain, term = params
    return ((term, gain * extra_recruit_slots(ctx)),)


def parse_conversion(buff_id, buff):
    found = text.match(
        buff_id, rf"{OFFICE}，每(\d+)点(.+?)转化为(\d+)点(.+?)，心情耗尽时清空所有\2和自身累积的\4", buff,
    )
    return text.term_id(buff_id, buff, found[2]), int(found[1]), text.term_id(buff_id, buff, found[4]), int(found[3])


def apply_nothing(ctx, owner, buff_id, params):
    return Contribution()


def produce_conversion(ctx, owner, buff_id, params):
    # 〔本地近似〕 a live sum: a tired holder converts nothing and no stored amount is kept.
    source, per, target, gain = params
    return ((target, ctx.counters.get(source, 0) // per * gain),)


ENTRIES = (
    BaseSkill(id="hire_spd", room="HIRE", effect=Family(parse_speed, apply_speed)),
    BaseSkill(id="hire_spd_cost", room="HIRE", effect=Family(parse_speed, apply_speed)),
    BaseSkill(id="hire_spd_cost&clue", room="HIRE", effect=Family(parse_slot_relief, apply_slot_relief)),
    BaseSkill(id="hire_spd_cost&extra", room="HIRE", effect=Family(parse_slot_speed, apply_slot_speed)),
    BaseSkill(id="hire_spd_cost&char", room="HIRE", effect=Family(parse_partner, apply_partner)),
    BaseSkill(
        id="hire_spd&clue", room="HIRE",
        effect=Family(parse_clue_speed, apply_office_speed), remote=RemoteFamily(parse_clue_speed, apply_clue_speed),
    ),
    BaseSkill(id="hire_spd&clue2", room="HIRE", effect=Family(parse_tendency, apply_office_speed)),
    BaseSkill(id="hire_spd_dorm&lv", room="HIRE", effect=Family(parse_dorm_level, apply_dorm_level)),
    BaseSkill(id="hire_spd_blitz", room="HIRE", effect=Family(parse_resources, apply_resources)),
    BaseSkill(id="hire_spd_tag", room="HIRE", effect=Family(parse_elite, apply_elite)),
    BaseSkill(
        id="hire_spd_bd_n1_n1", room="HIRE",
        effect=Family(parse_slot_resource, apply_office_speed),
        counters=(ResourceFamily(0, parse_slot_resource, produce_slot_resource),),
    ),
    BaseSkill(
        id="hire_spd_bd_n1", room="HIRE",
        effect=Family(parse_conversion, apply_nothing),
        counters=(ResourceFamily(1, parse_conversion, produce_conversion),),
    ),
)
