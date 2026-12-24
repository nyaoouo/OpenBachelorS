import re
from dataclasses import dataclass

from ...const.filepath import BUILDING_DATA, GAMEDATA_CONST, ITEM_TABLE
from ...util.const_json_loader import const_json_loader
from .base import BASE_SKILLS, BaseSkill, Family, UnparsedBuff, _params, chars_named, family_of


MORALE = 360000  # ap units of one morale point
# Material classes are read from product names; 酮阵列 is the top tier of the 酮凝集 chain.
CLASS_EXTRAS = {"酮凝集": ("酮阵列",)}

_CLASSES = {"任意类材料": "all", "精英材料": "W_EVOLVE", "技巧概要": "W_SKILL", "基建材料": "W_BUILDING", "芯片": "W_ASC"}
_KIND = f"({'|'.join(_CLASSES)})"
_HEAD = f"进驻加工站加工{_KIND}时，"
_CHANCE = r"副产品的产出概率(?:额外)?提升(\d+)%"


@dataclass(frozen=True)
class Guarantee:
    bonus_id: str
    points: int  # morale points that buy one certain byproduct
    lowest: int  # costs, in morale points, whose failed crafts add to the count
    highest: int


@dataclass(frozen=True)
class CraftEffect:
    """What one skill does to crafting; chance bonuses are percentages of the recipe's base chance."""

    rate: tuple[tuple[str, float], ...] = ()  # (buffType or "all", percent)
    frate: tuple[tuple[str, float], ...] = ()  # (formula id, percent)
    ap_rate: tuple[tuple[int, float], ...] = ()  # (original apCost, percent)
    cost: tuple[str, dict] | None = None  # (field of the client's buff, its value)
    gold_free: tuple[str, ...] = ()  # buffTypes
    drop: tuple[str, str] | None = None  # (item rarity, the item every byproduct of that rarity becomes)
    recover_pace: int = 0  # failed crafts per recovery of one craft's morale
    guarantee: Guarantee | None = None


def _table(path, key):
    table = const_json_loader[path]
    len(table)  # loads a lazy table
    return table[key].json_obj


def _read(buff_id, text, pattern):
    """The groups of a pattern that covers the whole text once the markup is gone."""
    found = re.fullmatch(pattern, re.sub(r"<[^>]*>", "", text))
    if found is None:
        raise UnparsedBuff(f"{buff_id}: the text does not match {pattern}")
    return found.groups()


def _formula_ids(buff_id, keep):
    formulas = _table(BUILDING_DATA, "workshopFormulas")
    ids = tuple(formula_id for formula_id, formula in formulas.items() if keep(formula))
    if not ids:
        raise UnparsedBuff(f"{buff_id}: no recipe matches")
    return ids


def _materials(buff_id, target):
    """The elite recipes of "X类材料" (name contains X), "X材料" or "X或Y" (exact names)."""
    items = _table(ITEM_TABLE, "items")
    group = re.fullmatch(r"(.+)类材料", target)
    if group:
        tests = [lambda name: group[1] in name or name in CLASS_EXTRAS.get(group[1], ())]
    else:
        tests = [lambda name, exact=part: name == exact for part in target.removesuffix("材料").split("或")]
    ids = []
    for test in tests:
        ids.extend(_formula_ids(
            buff_id,
            lambda formula: formula["formulaType"] == "F_EVOLVE" and test(items[formula["itemId"]]["name"]),
        ))
    return tuple(ids)


def _cost_rule(field, kind, **values):
    return field, {"type": kind, **{key: int(value) * MORALE for key, value in values.items()}}


def _parse_chance(buff_id, buff):
    kind, percent = _read(buff_id, buff["description"], _HEAD + _CHANCE)
    return CraftEffect(rate=((_CLASSES[kind], int(percent)),))


def _parse_original_cost(buff_id, buff):
    cost, kind, percent = _read(
        buff_id, buff["description"], rf"进驻加工站加工原始心情消耗为(\d+)的{_KIND}时，{_CHANCE}",
    )
    buff_type, original = _CLASSES[kind], int(cost) * MORALE
    if buff_type == "all":
        return CraftEffect(ap_rate=((original, int(percent)),))
    # The client reads its by-cost table for every type only, so one class goes recipe by recipe.
    ids = _formula_ids(buff_id, lambda formula: formula["buffType"] == buff_type and formula["apCost"] == original)
    return CraftEffect(frate=tuple((formula_id, int(percent)) for formula_id in ids))


def _parse_device(buff_id, buff):
    target, percent = _read(buff_id, buff["description"], rf"进驻加工站加工(.+?)时，{_CHANCE}")
    return CraftEffect(frate=tuple((formula_id, int(percent)) for formula_id in _materials(buff_id, target)))


def _parse_cost(buff_id, buff):
    kind, limit, change = _read(
        buff_id, buff["description"], _HEAD + r"(?:心情消耗为(\d+)以上的配方|相应配方)全部([+-]\d+)心情消耗",
    )
    return CraftEffect(cost=_cost_rule("cost", _CLASSES[kind], limit=limit or 0, reduction=change))


def _parse_cost_of(buff_id, buff):
    kind, cost, change = _read(buff_id, buff["description"], _HEAD + r"心情消耗为(\d+)的配方全部([+-]\d+)心情消耗")
    field, value = _cost_rule("costRe", _CLASSES[kind], change=change)
    return CraftEffect(cost=(field, {**value, "from": int(cost) * MORALE}))


def _parse_cost_constant(buff_id, buff):
    kind, cost = _read(buff_id, buff["description"], _HEAD + r"相应配方的心情消耗恒定为(\d+)")
    return CraftEffect(cost=_cost_rule("costForce", _CLASSES[kind], cost=cost))


def _parse_cost_divide(buff_id, buff):
    kind, limit, denominator = _read(
        buff_id, buff["description"], _HEAD + r"心情消耗为(\d+)以上的配方全部除以(\d+)心情消耗",
    )
    field, value = _cost_rule("costDevide", _CLASSES[kind], limit=limit)
    return CraftEffect(cost=(field, {**value, "denominator": int(denominator)}))


def _parse_cost_and_chance(buff_id, buff):
    kind, percent, limit, change = _read(
        buff_id, buff["description"], _HEAD + _CHANCE + r"，同时心情消耗为(\d+)以上的配方全部([+-]\d+)心情消耗",
    )
    return CraftEffect(
        rate=((_CLASSES[kind], int(percent)),),
        cost=_cost_rule("cost", _CLASSES[kind], limit=limit, reduction=change),
    )


def _parse_cost_materials(buff_id, buff):
    target, cost, change, flat = _read(
        buff_id, buff["description"],
        r"进驻加工站加工(.+?)时，(?:心情消耗为(\d+)的配方全部([+-]\d+)心情消耗|全部心情消耗([+-]\d+))",
    )
    formulas = _table(BUILDING_DATA, "workshopFormulas")
    ids = [
        formula_id for formula_id in _materials(buff_id, target)
        if cost is None or formulas[formula_id]["apCost"] == int(cost) * MORALE
    ]
    if not ids:
        raise UnparsedBuff(f"{buff_id}: no recipe matches")
    return CraftEffect(cost=("costFormula", {"formulaIds": ids, "reduction": int(change or flat) * MORALE}))


def _parse_drop(buff_id, buff):
    tier, name = _read(buff_id, buff["description"], r"进驻加工站加工精英材料产出T(\d)品质的副产品时，副产品必定为(.+)")
    items = _table(ITEM_TABLE, "items")
    for formula in _table(BUILDING_DATA, "workshopFormulas").values():
        for entry in formula["extraOutcomeGroup"]:
            if items[entry["itemId"]]["name"] == name:
                return CraftEffect(drop=(f"TIER_{tier}", entry["itemId"]))
    raise UnparsedBuff(f"{buff_id}: no byproduct is named {name}")


def _parse_free(buff_id, buff):
    kind, = _read(buff_id, buff["description"], r"进驻加工站加工(精英材料|技巧概要|基建材料|芯片)时，减免龙门币消耗")
    return CraftEffect(gold_free=(_CLASSES[kind],))


def _parse_recovery(buff_id, buff):
    _, pace = _read(
        buff_id, buff["description"],
        _HEAD + r"每(\d+)次加工没有产出副产品，则恢复自身一次心情，恢复量为对应配方所需消耗的心情（加工结束后统一结算）",
    )
    return CraftEffect(recover_pace=int(pace))


def _parse_guarantee(buff_id, buff):
    points, name = _read(buff_id, buff["description"], r"进驻加工站时，累积(\d+)点(.+)必定产出一次副产品")
    term = re.search(r"<\$(cc\.[\w.]+)>", buff["description"])
    terms = _table(GAMEDATA_CONST, "termDescriptionDict")
    if term is None or term[1] not in terms:
        raise UnparsedBuff(f"{buff_id}: the term of {name} is missing")
    cost, below = _read(
        buff_id, terms[term[1]]["description"],
        rf"每当加工心情消耗(\d+)(以下)?的配方未产出副产品时，所消耗的每1点心情转化为1点{re.escape(name)}",
    )
    bonus_id = f"ws_{family_of(buff_id).removeprefix('workshop_formula_')}_{points}"
    return CraftEffect(guarantee=Guarantee(bonus_id, int(points), 0 if below else int(cost), int(cost)))


def _given(ctx, owner, buff_id, effect):
    return effect


def _resting(ctx, morale):
    """Dormitory operators whose morale is at most this many points."""
    return sum(staff.room_type == "DORMITORY" and staff.ap <= morale * MORALE for staff in ctx.staff)


def _parse_partner(buff_id, buff):
    kind, percent, name, extra = _read(
        buff_id, buff["description"], _HEAD + _CHANCE + r"(?:；如果(.+)进驻在宿舍，则额外提升(\d+)%)?",
    )
    partner = chars_named(name) if name else frozenset()
    if name and not partner:
        raise UnparsedBuff(f"{buff_id}: no operator is named {name}")
    return _CLASSES[kind], int(percent), partner, int(extra or 0)


def _apply_partner(ctx, owner, buff_id, params):
    buff_type, percent, partner, extra = params
    if any(staff.room_type == "DORMITORY" and staff.char_id in partner for staff in ctx.staff):
        percent += extra
    return CraftEffect(rate=((buff_type, percent),))


def _parse_dorm_chance(buff_id, buff):
    kind, per, morale, percent = _read(
        buff_id, buff["description"],
        _HEAD + r"宿舍内每有(\d+)名心情(\d+)以下的干员，副产品的产出概率提升(\d+)%",
    )
    return _CLASSES[kind], int(per), int(morale), int(percent)


def _apply_dorm_chance(ctx, owner, buff_id, params):
    buff_type, per, morale, percent = params
    return CraftEffect(rate=((buff_type, _resting(ctx, morale) // per * percent),))


def _parse_dorm_cost(buff_id, buff):
    kind, per, morale, cost, change = _read(
        buff_id, buff["description"],
        _HEAD + r"宿舍内每有(\d+)名心情(\d+)以下的干员时，心情消耗为(\d+)的配方心情消耗全部([+-]\d+)",
    )
    return _CLASSES[kind], int(per), int(morale), int(cost), int(change)


def _apply_dorm_cost(ctx, owner, buff_id, params):
    buff_type, per, morale, cost, change = params
    steps = _resting(ctx, morale) // per
    if not steps:
        return CraftEffect()
    field, value = _cost_rule("costRe", buff_type, change=change * steps)
    return CraftEffect(cost=(field, {**value, "from": cost * MORALE}))


def _parse_frost(buff_id, buff):
    values = _read(
        buff_id, buff["description"],
        _HEAD + _CHANCE + r"，每(\d+)点情报储备额外提升(\d+)%；如果乌萨斯特饮达到(\d+)瓶，则额外提升(\d+)%",
    )
    terms = re.findall(r"<\$(cc\.[\w.]+)>", buff["description"])
    if len(terms) != 2:
        raise UnparsedBuff(f"{buff_id}: two counter terms expected")
    return (_CLASSES[values[0]], *map(int, values[1:]), *terms)


def _apply_frost(ctx, owner, buff_id, params):
    buff_type, percent, per, gain, needed, extra, stock_term, drink_term = params
    percent += ctx.counters.get(stock_term, 0) / per * gain
    if ctx.counters.get(drink_term, 0) >= needed:
        percent += extra
    return CraftEffect(rate=((buff_type, percent),))


def craft_effects(ctx, slot_id):
    """The effects of the skills of the working operator in a workshop slot."""
    buffs = _table(BUILDING_DATA, "buffs")
    effects = []
    for staff in ctx.staff:
        if staff.slot_id != slot_id or not staff.working:
            continue
        for buff_id in staff.buff_ids:
            skill = BASE_SKILLS.get(family_of(buff_id))
            if skill is None or skill.craft is None:
                continue
            entry = skill.craft
            params, error = _params(entry, buff_id, buffs[buff_id])
            if error is None:
                effects.append(entry.apply(ctx, staff, buff_id, params))
    return tuple(effects)


ENTRIES = (
    BaseSkill(id="workshop_proc_probability", room="WORKSHOP", craft=Family(_parse_chance, _given)),
    BaseSkill(id="workshop_formula_probability", room="WORKSHOP", craft=Family(_parse_chance, _given)),
    BaseSkill(id="workshop_proc_probability&ext", room="WORKSHOP", craft=Family(_parse_partner, _apply_partner)),
    BaseSkill(id="workshop_proc_cost", room="WORKSHOP", craft=Family(_parse_original_cost, _given)),
    BaseSkill(id="workshop_formula_rub", room="WORKSHOP", craft=Family(_parse_original_cost, _given)),
    BaseSkill(id="workshop_formula_device", room="WORKSHOP", craft=Family(_parse_device, _given)),
    BaseSkill(id="workshop_formula_dorm", room="WORKSHOP", craft=Family(_parse_dorm_chance, _apply_dorm_chance)),
    BaseSkill(id="workshop_formula_frost", room="WORKSHOP", craft=Family(_parse_frost, _apply_frost)),
    BaseSkill(id="workshop_formula_cost", room="WORKSHOP", craft=Family(_parse_cost, _given)),
    BaseSkill(id="workshop_formula_cost2", room="WORKSHOP", craft=Family(_parse_cost_and_chance, _given)),
    BaseSkill(id="workshop_formula_cost3", room="WORKSHOP", craft=Family(_parse_cost_of, _given)),
    BaseSkill(id="workshop_formula_cost4", room="WORKSHOP", craft=Family(_parse_cost_constant, _given)),
    BaseSkill(id="workshop_formula_cost5", room="WORKSHOP", craft=Family(_parse_cost_materials, _given)),
    BaseSkill(id="workshop_formula_cost&dorm", room="WORKSHOP", craft=Family(_parse_dorm_cost, _apply_dorm_cost)),
    BaseSkill(id="workshop_formula_lolxh", room="WORKSHOP", craft=Family(_parse_cost_divide, _given)),
    BaseSkill(id="workshop_formula_free", room="WORKSHOP", craft=Family(_parse_free, _given)),
    BaseSkill(id="workshop_formula_drop", room="WORKSHOP", craft=Family(_parse_drop, _given)),
    BaseSkill(id="workshop_formula_recovery", room="WORKSHOP", craft=Family(_parse_recovery, _given)),
    BaseSkill(id="workshop_formula_bonus1", room="WORKSHOP", craft=Family(_parse_guarantee, _given)),
    BaseSkill(id="workshop_formula_bonus2", room="WORKSHOP", craft=Family(_parse_guarantee, _given)),
)
