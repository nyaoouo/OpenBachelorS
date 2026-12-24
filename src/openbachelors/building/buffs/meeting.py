import re
from math import floor

from ...const.filepath import GAMEDATA_CONST
from ...util.const_json_loader import const_json_loader
from .base import (
    AP_PER_MORALE, BaseSkill, Contribution, Family, UnparsedBuff, chars_named, extra_recruit_slots, term_members,
)


MARKUP = re.compile(r"<[@$][^<>]*>|</>")
TERM = re.compile(r"<\$(cc\.[\w.]+)>")
VALUE = r"\d+(?:\.\d+)?"
NUMBER = rf"({VALUE})"
# The faction names the clue skill texts use.
CLUE_NAMES = {
    "莱茵生命": "RHINE", "企鹅物流": "PENGUIN", "黑钢国际": "BLACKSTEEL", "乌萨斯学生自治团": "URSUS",
    "格拉斯哥帮": "GLASGOW", "喀兰贸易": "KJERAG", "罗德岛制药": "RHODES",
}
# 〔本地近似〕 a clue tendency grows by whole hours to 1 over 20 h seated, the base time of one clue.
TENDENCY_HOURS = 20
SPEED = rf"线索搜集速度提升{NUMBER}%"
EXTRA = rf"线索搜集速度额外提升{NUMBER}%"
MISSING = "更容易获得线索板上尚未拥有的线索"
SOLE = "进驻会客室时，如果会客室内只有自身处于工作状态时"


# helpers, shared with the office and recycle modules

def match(buff_id, pattern, buff):
    found = re.fullmatch(pattern, MARKUP.sub("", buff["description"]))
    if found is None:
        raise UnparsedBuff(f"{buff_id} does not read as {pattern}")
    return found


def fraction(value):
    return round(float(value or 0) / 100, 6)


def morale(printed):
    """The ap/s of a printed "心情每小时消耗" term, + == consumes less."""
    return round(-float(printed or 0) * AP_PER_MORALE, 6) + 0.0


def term_id(buff_id, buff, name):
    """The description's term tag that carries this name."""
    terms = const_json_loader[GAMEDATA_CONST]["termDescriptionDict"].json_obj
    for tag in TERM.findall(buff["description"]):
        if tag in terms and terms[tag]["termName"] == name:
            return tag
    raise UnparsedBuff(f"{buff_id} does not tag {name}")


def group(buff_id, buff, name):
    members = term_members(term_id(buff_id, buff, name))
    if members is None:
        raise UnparsedBuff(f"{buff_id}: {name} is not a member list")
    return members


def named(buff_id, name):
    found = chars_named(name)
    if not found:
        raise UnparsedBuff(f"{buff_id} names {name}, who is not in the character table")
    return found


def clue_type(buff_id, name):
    if name not in CLUE_NAMES:
        raise UnparsedBuff(f"{buff_id} names the unknown clue faction {name}")
    return CLUE_NAMES[name]


def tendency(owner, timestamp):
    hours = max(0, timestamp - owner.assigned_at) // 3600
    return min(1.0, hours / TENDENCY_HOURS)


def give(owner, speed=0.0, cost=0.0, clues=()):
    return Contribution(speed=round(speed, 6), morale=((owner.inst_id, cost),) if cost else (), clues=clues)


def _others(ctx, owner):
    return [staff for staff in ctx.staff if staff.slot_id == owner.slot_id and staff.inst_id != owner.inst_id]


def _sole(ctx, owner):
    return not any(staff.working for staff in _others(ctx, owner))


def _partnered(ctx, owner, ids):
    # 〔本地近似〕 一起工作: a tired partner does not count.
    return any(staff.working and staff.char_id in ids for staff in _others(ctx, owner))


# speed and morale

def parse_speed(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，{SPEED}(?:，心情每小时消耗([+-]{VALUE}))?", buff)
    return fraction(found[1]), morale(found[2])


def apply_speed(ctx, owner, buff_id, params):
    speed, cost = params
    return give(owner, speed, cost)


def parse_group_partner(buff_id, buff):
    found = match(
        buff_id,
        rf"进驻会客室时，{SPEED}(?:，与其他(.+?)干员进驻会客室一起工作时，{EXTRA}(?:，自身心情每小时消耗(\+{VALUE}))?)?",
        buff,
    )
    ids = group(buff_id, buff, found[2]) if found[2] else frozenset()
    return fraction(found[1]), ids, fraction(found[3]), morale(found[4])


def parse_named_partner(buff_id, buff):
    found = match(
        buff_id,
        rf"进驻会客室时(?:，{SPEED})?，当与(.+?)进驻会客室一起工作时(?:，{EXTRA})?"
        rf"(?:，自身心情每小时消耗(\+{VALUE}))?(，且?{MISSING})?",
        buff,
    )
    if not (found[3] or found[5]):
        raise UnparsedBuff(f"{buff_id} gives nothing with {found[2]}")
    clues = (("missing", 1),) if found[5] else ()
    return fraction(found[1]), named(buff_id, found[2]), fraction(found[3]), morale(found[4]), clues


def apply_group_partner(ctx, owner, buff_id, params):
    speed, ids, extra, cost = params
    if not _partnered(ctx, owner, ids):
        return give(owner, speed)
    return give(owner, speed + extra, cost)


def apply_named_partner(ctx, owner, buff_id, params):
    speed, ids, extra, cost, clues = params
    if not _partnered(ctx, owner, ids):
        return give(owner, speed)
    return give(owner, speed + extra, cost, clues)


def parse_sole(buff_id, buff):
    found = match(buff_id, rf"{SOLE}，{SPEED}(?:，心情每小时消耗(\+{VALUE}))?", buff)
    return fraction(found[1]), morale(found[2])


def apply_sole(ctx, owner, buff_id, params):
    speed, cost = params
    return give(owner, speed, cost) if _sole(ctx, owner) else Contribution()


def parse_company(buff_id, buff):
    found = match(buff_id, rf"与其他干员进驻会客室一起工作时，{SPEED}，心情每小时消耗(\+{VALUE})", buff)
    return fraction(found[1]), morale(found[2])


def apply_company(ctx, owner, buff_id, params):
    speed, cost = params
    return Contribution() if _sole(ctx, owner) else give(owner, speed, cost)


def parse_exchange(buff_id, buff):
    return fraction(match(buff_id, rf"进驻会客室时，处于线索交流时{SPEED}", buff)[1])


def apply_exchange(ctx, owner, buff_id, speed):
    return give(owner, speed) if ctx.exchange else Contribution()


def parse_dorm_partner(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，如果(.+?)进驻在宿舍，则{EXTRA}", buff)
    return named(buff_id, found[1]), fraction(found[2])


def apply_dorm_partner(ctx, owner, buff_id, params):
    ids, speed = params
    present = any(staff.room_type == "DORMITORY" and staff.char_id in ids for staff in ctx.staff)
    return give(owner, speed) if present else Contribution()


def parse_counted(buff_id, buff):
    found = match(
        buff_id,
        rf"进驻会客室时(?:，{SPEED}，同时)?，?每(?:拥有)?(\d+)点(.+?)(?:，线索搜集速度)?额外提升{NUMBER}%",
        buff,
    )
    return fraction(found[1]), int(found[2]), term_id(buff_id, buff, found[3]), fraction(found[4])


def apply_counted(ctx, owner, buff_id, params):
    base, step, term, rate = params
    count = ctx.counters.get(term, 0)
    # 〔本地近似〕 每N点 steps by floor, 每1点 is linear.
    return give(owner, base + rate * (count if step == 1 else floor(count / step)))


def parse_growth(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，{SPEED}，此后每小时提升{NUMBER}%，最终达到{NUMBER}%", buff)
    return fraction(found[1]), fraction(found[2]), fraction(found[3])


def apply_growth(ctx, owner, buff_id, params):
    start, step, final = params
    hours = max(0, ctx.timestamp - owner.assigned_at) // 3600
    return give(owner, min(final, start + step * hours))


def parse_recruit_slots(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，每个招募位（不包含初始招募位）提升{NUMBER}%线索搜集速度", buff)
    return fraction(found[1])


def apply_recruit_slots(ctx, owner, buff_id, rate):
    return give(owner, rate * extra_recruit_slots(ctx))


# clue tendencies

def parse_team(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，更容易获得(.+?)线索（工作时长影响概率）", buff)
    return 0.0, clue_type(buff_id, found[1])


def parse_speed_team(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，{SPEED}(?:，且更容易获得(.+?)线索（工作时长影响概率）)?", buff)
    return fraction(found[1]), clue_type(buff_id, found[2]) if found[2] else None


def apply_team(ctx, owner, buff_id, params):
    speed, team = params
    clues = ((f"team:{team}", tendency(owner, ctx.timestamp)),) if team else ()
    return give(owner, speed, clues=clues)


def parse_flag(buff_id, buff):
    found = match(
        buff_id, r"进驻会客室后，每当新搜集到的线索不是(.+?)时，则额外增加\1线索的出现概率（工作时长影响概率）", buff,
    )
    return clue_type(buff_id, found[1])


def apply_flag(ctx, owner, buff_id, flag):
    # The meeting room's sync puts the clues missed by each holder into the counters.
    misses = ctx.counters.get(f"flag_misses:{owner.inst_id}", 0)
    return give(owner, clues=((f"flag:{flag}", round(tendency(owner, ctx.timestamp) * misses, 6)),))


def parse_boost(buff_id, buff):
    match(buff_id, r"进驻会客室时，提升会客室内另一干员所属派系的线索倾向效果（如会客室没有另一干员则不提升）", buff)


def apply_boost(ctx, owner, buff_id, params):
    return give(owner, clues=(("boost", 1),)) if _others(ctx, owner) else Contribution()


def parse_missing(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时(?:，{SPEED}，且|，){MISSING}", buff)
    return fraction(found[1])


def apply_missing(ctx, owner, buff_id, speed):
    return give(owner, speed, clues=(("missing", 1),))


def parse_missing_control(buff_id, buff):
    found = match(buff_id, rf"进驻会客室时，{MISSING}，若(.+?)进驻控制中枢，则{SPEED}", buff)
    return named(buff_id, found[1]), fraction(found[2])


def apply_missing_control(ctx, owner, buff_id, params):
    ids, speed = params
    present = any(staff.room_type == "CONTROL" and staff.char_id in ids for staff in ctx.staff)
    return give(owner, speed if present else 0.0, clues=(("missing", 1),))


def parse_missing_exchange(buff_id, buff):
    match(buff_id, rf"进驻会客室时，处于线索交流时{MISSING}", buff)


def apply_missing_exchange(ctx, owner, buff_id, params):
    return give(owner, clues=(("missing", 1),)) if ctx.exchange else Contribution()


def parse_owned(buff_id, buff):
    match(buff_id, r"进驻会客室时，更容易获得线索板上已经拥有的线索", buff)


def apply_owned(ctx, owner, buff_id, params):
    return give(owner, clues=(("owned", 1),))


def parse_mustget(buff_id, buff):
    """The guaranteed faction and the morale the sole worker has to spend for it."""
    found = match(buff_id, rf"{SOLE}，连续消耗超过{NUMBER}点心情下一次必定获得(.+?)的线索", buff)
    return clue_type(buff_id, found[2]), float(found[1])


def apply_mustget(ctx, owner, buff_id, params):
    return give(owner, clues=((f"must:{params[0]}", 1),)) if _sole(ctx, owner) else Contribution()


ENTRIES = (
    BaseSkill(id="meet_spd", room="MEETING", effect=Family(parse_speed, apply_speed)),
    BaseSkill(id="meet_spd&cost", room="MEETING", effect=Family(parse_speed, apply_speed)),
    BaseSkill(id="meet_spd&sami", room="MEETING", effect=Family(parse_group_partner, apply_group_partner)),
    BaseSkill(id="meet_spd&bd", room="MEETING", effect=Family(parse_named_partner, apply_named_partner)),
    BaseSkill(id="meet_spd_condChar", room="MEETING", effect=Family(parse_sole, apply_sole)),
    BaseSkill(id="meet_spd&cost_condChar", room="MEETING", effect=Family(parse_sole, apply_sole)),
    BaseSkill(id="meet_spd&cost_char", room="MEETING", effect=Family(parse_company, apply_company)),
    BaseSkill(id="meet_spd&exchange", room="MEETING", effect=Family(parse_exchange, apply_exchange)),
    BaseSkill(id="meet_spd_ext&P", room="MEETING", effect=Family(parse_dorm_partner, apply_dorm_partner)),
    BaseSkill(id="meet_spd_bd", room="MEETING", effect=Family(parse_counted, apply_counted)),
    BaseSkill(id="meet_spd_hast", room="MEETING", effect=Family(parse_growth, apply_growth)),
    BaseSkill(id="meet_spd&clue", room="MEETING", effect=Family(parse_recruit_slots, apply_recruit_slots)),
    BaseSkill(id="meet_team", room="MEETING", effect=Family(parse_team, apply_team)),
    BaseSkill(id="meet_spd&team", room="MEETING", effect=Family(parse_speed_team, apply_team)),
    BaseSkill(id="meet_flag", room="MEETING", effect=Family(parse_flag, apply_flag)),
    BaseSkill(id="meet_team&char", room="MEETING", effect=Family(parse_boost, apply_boost)),
    BaseSkill(id="meet_spd_notOwned", room="MEETING", effect=Family(parse_missing, apply_missing)),
    BaseSkill(id="meet_spd_notOwned_P", room="MEETING", effect=Family(parse_missing_control, apply_missing_control)),
    BaseSkill(
        id="meet_spd_notOwned&exchange", room="MEETING", effect=Family(parse_missing_exchange, apply_missing_exchange),
    ),
    BaseSkill(id="meet_spd_Owned", room="MEETING", effect=Family(parse_owned, apply_owned)),
    BaseSkill(id="meet_spd&condChar_mustget", room="MEETING", effect=Family(parse_mustget, apply_mustget)),
)
