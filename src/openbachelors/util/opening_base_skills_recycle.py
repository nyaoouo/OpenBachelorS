from . import opening_base_skills_meeting as text
from .opening_base_skills import Family


def parse_speed(buff_id, buff):
    found = text.match(
        buff_id, rf"进驻回收站时，材料转化效率\+{text.NUMBER}%(?:，心情每小时消耗(-{text.VALUE}))?", buff,
    )
    return text.fraction(found[1]), text.morale(found[2])


def apply_speed(ctx, owner, buff_id, params):
    # 〔本地近似〕 the morale relief without "全体" is the holder's own.
    speed, cost = params
    return text.give(owner, speed, cost)


FAMILIES: dict[str, Family] = {"recycle_spd&cost": Family(parse_speed, apply_speed)}
