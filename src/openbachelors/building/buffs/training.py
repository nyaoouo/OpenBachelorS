import re
from math import floor
from typing import NamedTuple

from ...const.filepath import BUILDING_DATA, GAMEDATA_CONST, UNIEQUIP_TABLE
from ...util.const_json_loader import const_json_loader
from .base import BASE_SKILLS, BaseSkill, Contribution, Family, UnparsedBuff, _params, family_of
from .remote import MARKUP, NUMBER, _fraction, _group, _match, _morale


PROFESSIONS = {
    "先锋": "PIONEER", "近卫": "WARRIOR", "重装": "TANK", "狙击": "SNIPER",
    "术师": "CASTER", "医疗": "MEDIC", "辅助": "SUPPORT", "特种": "SPECIAL",
}
MENTAL_TRAINING = "train_spd_reduceTime"
ACCUMULATION = "train_spd_bd&reduceTime"
_PROFESSION = f"({'|'.join(PROFESSIONS)})"
_HEAD = "进驻训练室协助位时，"
_DRAIN = rf"心情每小时消耗\+{NUMBER}"
_EVERY_STATIONED = r"基建内（不包含副手及活动室使用者）每名(.+?)干员为当前干员的专精技能训练速度"


class Direct(NamedTuple):
    professions: frozenset | None  # None: every trainee
    speed: float
    level: int | None = None  # the mastery the extra speed asks for
    level_speed: float = 0.0
    branches: frozenset = frozenset()
    branch_speed: float = 0.0
    drain: float = 0.0  # ap/s on the owner, + == consumes less


class Stationed(NamedTuple):
    ids: frozenset
    speed: float
    cap: int
    drain: float


class MentalTraining(NamedTuple):
    seconds: int  # unbroken assistance that earns the effect
    left: float  # the share of the trainee's next plan that remains


class Accumulation(NamedTuple):
    professions: frozenset
    level: int  # the mastery a full counter completes at once
    points: tuple[int, ...]  # gained by a fully assisted plan of mastery 1, 2, 3


def _branches(buff_id, names):
    """The subProfessionIds behind branch names."""
    branches = const_json_loader[UNIEQUIP_TABLE]["subProfDict"].json_obj
    ids = {branch["subProfessionName"]: branch_id for branch_id, branch in branches.items()}
    names = re.split("[或、]", names)
    if any(name not in ids for name in names):
        raise UnparsedBuff(f"{buff_id} names an unknown branch")
    return frozenset(ids[name] for name in names)


def parse_direct(buff_id, buff):
    found = _match(
        buff_id,
        rf"{_HEAD}(?:{_PROFESSION}(?:与{_PROFESSION})?)?干员的专精技能训练速度\+{NUMBER}%"
        rf"(?:，如果本次训练专精技能至(\d)级，则训练速度额外\+{NUMBER}%"
        rf"|，如果训练位干员分支为(.+?)，则训练速度额外\+{NUMBER}%)?"
        rf"(?:，{_DRAIN})?",
        buff,
    )
    first, second, speed, level, level_speed, branches, branch_speed, drain = found.groups()
    return Direct(
        frozenset(PROFESSIONS[name] for name in (first, second) if name) or None,
        _fraction(speed),
        int(level) if level else None,
        _fraction(level_speed or 0),
        _branches(buff_id, branches) if branches else frozenset(),
        _fraction(branch_speed or 0),
        _morale(drain or 0),
    )


def parse_branches(buff_id, buff):
    found = _match(buff_id, rf"{_HEAD}如果训练位干员分支为(.+?)，则专精技能训练速度额外\+{NUMBER}%", buff)
    return Direct(frozenset(), 0.0, branches=_branches(buff_id, found[1]), branch_speed=_fraction(found[2]))


def _training(ctx, owner, speed=0.0, drain=0.0):
    """A contribution only a running plan gets."""
    if ctx.plan is None:
        return Contribution()
    return Contribution(speed=speed, morale=((owner.inst_id, drain),) if drain else ())


def apply_direct(ctx, owner, buff_id, params):
    plan = ctx.plan
    speed = 0.0
    if plan is not None:
        if params.professions is None or plan.profession in params.professions:
            speed += params.speed
            if plan.level == params.level:
                speed += params.level_speed
        if plan.branch in params.branches:
            speed += params.branch_speed
    return _training(ctx, owner, speed, params.drain)


def parse_level(buff_id, buff):
    found = _match(buff_id, rf"{_HEAD}如果本次训练专精技能至(\d)级，专精技能训练速度\+{NUMBER}%", buff)
    return int(found[1]), _fraction(found[2])


def apply_level(ctx, owner, buff_id, params):
    level, speed = params
    return _training(ctx, owner, speed if ctx.plan is not None and ctx.plan.level == level else 0.0)


def parse_counter(buff_id, buff):
    found = _match(buff_id, rf"{_HEAD}{_DRAIN}，每(\d+)点(.+?)\+{NUMBER}%专精技能训练速度", buff)
    terms = const_json_loader[GAMEDATA_CONST]["termDescriptionDict"].json_obj
    term_id = next(
        (term for term in re.findall(r"<\$(cc\.[\w.]+)>", buff["description"])
         if term in terms and terms[term]["termName"] == found[3]),
        None,
    )
    if term_id is None:
        raise UnparsedBuff(f"{buff_id} does not tag {found[3]}")
    return _morale(found[1]), term_id, int(found[2]), _fraction(found[4])


def apply_counter(ctx, owner, buff_id, params):
    drain, term_id, step, speed = params
    steps = ctx.counters.get(term_id, 0) / step
    # 每1点 is linear; a larger step counts whole steps only.
    return _training(ctx, owner, speed * (steps if step == 1 else floor(steps)), drain)


def parse_stationed(buff_id, buff):
    found = _match(buff_id, rf"{_HEAD}(?:{_DRAIN}，)?{_EVERY_STATIONED}\+{NUMBER}%（最多生效(\d+)名）", buff)
    return Stationed(_group(buff_id, buff, found[2]), _fraction(found[3]), int(found[4]), _morale(found[1] or 0))


def apply_stationed(ctx, owner, buff_id, params):
    # PRTS 后勤技能的特殊联动 revid 439623: a tired operator counts.
    count = sum(staff.char_id in params.ids and staff.room_type != "PRIVATE" for staff in ctx.staff)
    return _training(ctx, owner, params.speed * min(params.cap, count), params.drain)


def parse_cost(buff_id, buff):
    found = _match(buff_id, rf"进驻训练室协助{_PROFESSION}干员训练专精技能至(\d)级时，{_DRAIN}", buff)
    return PROFESSIONS[found[1]], int(found[2]), _morale(found[3])


def apply_cost(ctx, owner, buff_id, params):
    profession, level, drain = params
    matches = ctx.plan is not None and ctx.plan.profession == profession and ctx.plan.level == level
    return _training(ctx, owner, drain=drain if matches else 0.0)


def parse_mental_training(buff_id, buff):
    found = _match(
        buff_id,
        rf"进驻训练室单次协助一名干员训练时长达{NUMBER}小时，则该名干员下次训练所需时间-{NUMBER}%"
        r"（任意一方离开训练室时，效果消失）",
        buff,
    )
    return MentalTraining(int(float(found[1]) * 3600), 1 - _fraction(found[2]))


def parse_accumulation(buff_id, buff):
    found = _match(
        buff_id,
        rf"{_HEAD}每完整协助完成1次专精训练，累计一定(.+?)。\1达到上限时，下一次开始协助{_PROFESSION}干员"
        r"训练专精技能至(\d)级将立即完成，并消耗已有\1",
        buff,
    )
    terms = const_json_loader[GAMEDATA_CONST]["termDescriptionDict"].json_obj
    gains = next(
        (re.fullmatch(
            r"协助专精训练至1级时累计(\d+)点、2级时累计(\d+)点、3级时累计(\d+)点，累计上限为\d+点"
            r"（协助者心情为0时，无法累计或消耗）",
            MARKUP.sub("", term["description"]),
        ) for term in terms.values() if term["termName"] == found[1]),
        None,
    )
    if gains is None:
        raise UnparsedBuff(f"{buff_id}: the term {found[1]} does not give the points")
    return Accumulation(
        frozenset({PROFESSIONS[found[2]]}), int(found[3]), tuple(int(value) for value in gains.groups()),
    )


def apply_on_event(ctx, owner, buff_id, params):
    return Contribution()  # building.facilities applies it when a plan starts and ends


def held_skill(buff_ids, family):
    """The values of the readable skill of a family among these, else None."""
    for buff_id in buff_ids:
        if family_of(buff_id) == family:
            buff = const_json_loader[BUILDING_DATA]["buffs"].json_obj[buff_id]
            params, error = _params(BASE_SKILLS.get(family).effect, buff_id, buff)
            if error is None:
                return params
    return None


ENTRIES = (
    *(
        BaseSkill(id=family, room="TRAINING", effect=Family(parse_direct, apply_direct))
        for family in (
            "train_spd", "train_spd&profession", "train_spd&profession2", "train_spd&profession3",
            "train_spd_doubleProf", "train_spd_doubleProf2", "train_spd_doubleProf3",
        )
    ),
    BaseSkill(id="train_spd_branches", room="TRAINING", effect=Family(parse_branches, apply_direct)),
    BaseSkill(id="train_spd&level", room="TRAINING", effect=Family(parse_level, apply_level)),
    BaseSkill(id="train_spd_bd", room="TRAINING", effect=Family(parse_counter, apply_counter)),
    *(
        BaseSkill(id=family, room="TRAINING", effect=Family(parse_stationed, apply_stationed))
        for family in ("train_spd_power", "train_spd_power_down", "train_spd_tag")
    ),
    BaseSkill(id="train_cost&profession", room="TRAINING", effect=Family(parse_cost, apply_cost)),
    BaseSkill(id=MENTAL_TRAINING, room="TRAINING", effect=Family(parse_mental_training, apply_on_event)),
    BaseSkill(id=ACCUMULATION, room="TRAINING", effect=Family(parse_accumulation, apply_on_event)),
)
