from . import meeting as text
from .base import BaseSkill, Family


def parse_speed(buff_id, buff):
    found = text.match(
        buff_id, rf"进驻回收站时，材料转化效率\+{text.NUMBER}%(?:，心情每小时消耗(-{text.VALUE}))?", buff,
    )
    return text.fraction(found[1]), text.morale(found[2])


def apply_speed(ctx, owner, buff_id, params):
    # 〔本地近似〕 the morale relief without "全体" is the holder's own.
    speed, cost = params
    return text.give(owner, speed, cost)


ENTRIES = (
    BaseSkill(id="recycle_spd&cost", room="RECYCLE", effect=Family(parse_speed, apply_speed)),
)
