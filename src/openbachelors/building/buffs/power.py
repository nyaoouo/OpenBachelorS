from math import floor

from ...const.filepath import BUILDING_DATA
from ...util.const_json_loader import const_json_loader
from .base import BaseSkill, Contribution, Family, ResourceFamily
from .remote import NUMBER, _fraction, _group, _match, _morale, _named


DRONE_CAP = "drones:max"  # the counter sync_opening_power adds: the drone cap of the base
NAMED_PLACES = {"控制中枢": "CONTROL", "训练室协助位": "TRAINING"}


def _speed(speed):
    return Contribution(speed=round(speed, 6))


def _other_stations(ctx, owner, ids, *, working=False):
    """Whether an operator of the list is in another power station."""
    return any(
        staff.char_id in ids and (staff.working or not working)
        for staff in ctx.staff if staff.room_type == "POWER" and staff.slot_id != owner.slot_id
    )


def parse_flat(buff_id, buff):
    return _fraction(_match(buff_id, rf"进驻发电站时，无人机充能速度\+{NUMBER}%", buff)[1])


def apply_flat(ctx, owner, buff_id, speed):
    return _speed(speed)


def parse_rest(buff_id, buff):
    found = _match(buff_id, rf"进驻发电站时，心情每小时消耗([+-]\d+(?:\.\d+)?)", buff)
    return _morale(found[1])


def apply_rest(ctx, owner, buff_id, morale):
    return Contribution(morale=((owner.inst_id, morale),))


def parse_drones(buff_id, buff):
    found = _match(buff_id, rf"进驻发电站时，每(\d+)架无人机上限\+{NUMBER}%无人机充能速度（最多\+{NUMBER}%）", buff)
    return int(found[1]), _fraction(found[2]), _fraction(found[3])


def apply_drones(ctx, owner, buff_id, params):
    step, per, cap = params
    # 〔本地近似〕 每N架 steps by floor, on the current drone cap.
    return _speed(min(cap, per * floor(ctx.counters.get(DRONE_CAP, 0) / step)))


def parse_named(buff_id, buff):
    found = _match(
        buff_id, rf"进驻发电站时，如果(.+?)进驻在({'|'.join(NAMED_PLACES)})，则无人机充能速度\+{NUMBER}%", buff,
    )
    return _named(buff_id, found[1]), NAMED_PLACES[found[2]], _fraction(found[3])


def apply_named(ctx, owner, buff_id, params):
    ids, room_type, speed = params
    # 〔本地近似〕 tired or idle, the named operator counts; 协助位 is the first training seat.
    present = any(
        staff.char_id in ids and staff.room_type == room_type and (room_type != "TRAINING" or staff.index == 0)
        for staff in ctx.staff
    )
    return _speed(speed if present else 0.0)


def parse_company(buff_id, buff):
    found = _match(buff_id, rf"进驻发电站时，如果其他(.+?)(?:干员)?进驻在发电站，则无人机充能速度\+{NUMBER}%", buff)
    return _group(buff_id, buff, found[1]), _fraction(found[2])


def apply_company(ctx, owner, buff_id, params):
    ids, speed = params
    return _speed(speed if _other_stations(ctx, owner, ids) else 0.0)


def parse_rhine(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻发电站时，无人机充能速度\+{NUMBER}%，基建内（不包含副手及活动室使用者）"
        rf"每有1名除自身以外的(.+?)干员（最多(\d+)名），充能速度额外\+{NUMBER}%",
        buff,
    )
    return _fraction(found[1]), _group(buff_id, buff, found[2]), int(found[3]), _fraction(found[4])


def apply_rhine(ctx, owner, buff_id, params):
    base, ids, cap, per = params
    threshold = const_json_loader[BUILDING_DATA]["tiredApThreshold"]
    # PRTS 后勤技能的特殊联动 revid 439623: 生态科主任 does not count tired operators.
    count = sum(
        staff.char_id in ids and staff.ap > threshold and staff.room_type != "PRIVATE" and staff.inst_id != owner.inst_id
        for staff in ctx.staff
    )
    return _speed(base + per * min(cap, count))


def parse_growth(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻发电站时，无人机充能速度首小时\+{NUMBER}%，此后每小时\+{NUMBER}%，最终达到\+{NUMBER}%", buff,
    )
    return tuple(_fraction(found[index]) for index in (1, 2, 3))


def apply_growth(ctx, owner, buff_id, params):
    first, step, cap = params
    # 〔本地近似〕 steps per whole hour since seating.
    hours = max(0, ctx.timestamp - owner.assigned_at) // 3600
    return _speed(min(cap, first + step * hours))


def parse_dorm_level(buff_id, buff):
    return _fraction(_match(buff_id, rf"进驻发电站时，每间宿舍每级为充能速度额外\+{NUMBER}%", buff)[1])


def apply_dorm_level(ctx, owner, buff_id, per):
    return _speed(per * sum(level for room_type, level in ctx.rooms.values() if room_type == "DORMITORY"))


def parse_virtual(buff_id, buff):
    found = _match(
        buff_id, r"进驻发电站时，如果其他发电站内没有进驻(.+?)，则发电站额外\+(\d+)\(仅影响设施数量\)", buff,
    )
    return _group(buff_id, buff, found[1]), int(found[2])


def produce_virtual(ctx, owner, buff_id, params):
    ids, amount = params
    # PRTS 后勤技能的特殊联动 revid 439623: 晨曦 does not count tired platforms.
    return () if _other_stations(ctx, owner, ids, working=True) else (("rooms:POWER", amount),)


ENTRIES = (
    BaseSkill(id="power_rec_spd", room="POWER", effect=Family(parse_flat, apply_flat)),
    BaseSkill(id="power_rec_spd&cost", room="POWER", effect=Family(parse_rest, apply_rest)),
    BaseSkill(id="power_rec_drone", room="POWER", effect=Family(parse_drones, apply_drones)),
    BaseSkill(id="power_rec_spd_P", room="POWER", effect=Family(parse_named, apply_named)),
    BaseSkill(id="power_rec_spd_ext&faction", room="POWER", effect=Family(parse_company, apply_company)),
    BaseSkill(id="power_rec_spd_ext&tag", room="POWER", effect=Family(parse_company, apply_company)),
    BaseSkill(id="power_rec_rhine", room="POWER", effect=Family(parse_rhine, apply_rhine)),
    BaseSkill(id="power_rec_spd&addition", room="POWER", effect=Family(parse_growth, apply_growth)),
    BaseSkill(id="power_rec_spd&dorm&lv", room="POWER", effect=Family(parse_dorm_level, apply_dorm_level)),
    BaseSkill(id="power_count", room="POWER", counters=(ResourceFamily(0, parse_virtual, produce_virtual),)),
)
