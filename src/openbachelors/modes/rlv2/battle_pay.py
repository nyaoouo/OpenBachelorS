"""What a won battle of Integrated Strategies pays: experience, ingots and the rows of the reward page."""
import re
from functools import cache
from random import Random

from ...const.filepath import RLV2_DATA
from ...util.const_json_loader import const_json_loader
from . import THEMES, theme_of
from .relics import relic_fields
from ...util.run_random import weighted_sample


NORMAL, ELITE, BOSS = "cntBattleNormal", "cntBattleElite", "cntBattleBoss"
_FLOOR_STAGE = re.compile(r"ro\d+_[ne]_(\d+)_\d+")
_BOSS_STAGE = re.compile(r"ro\d+_b_\d+(_[a-e])?(_dlc1)?")
_VARIANT = re.compile(r"(_[a-c])?(_dlc1)?$")
PROFESSIONS = ("pioneer", "warrior", "tank", "sniper", "caster", "support", "medic", "special")
PROFESSION_TICKETS = dict.fromkeys(PROFESSIONS, 1)
# Boss relic drop from wiki.gg, used for all themes.
_BOSS_RELIC_RULE = (100, {"SUPER_RARE": 1}, 2)


def _pay_for(theme_id):
    pay = theme_of(theme_id).battle_pay
    if pay is None:
        raise KeyError(theme_id)
    return pay


@cache
def _stage_overrides():
    stages, boss_floors, ticket_options = {}, {}, {}
    for theme in THEMES:
        if theme.battle_pay is not None:
            stages.update(theme.battle_pay.stages)
            boss_floors.update(theme.battle_pay.boss_floors)
            ticket_options.update(theme.battle_pay.stage_ticket_options)
    return stages, boss_floors, ticket_options


@cache
def extra_drop_chances():
    return {
        pool: chance
        for theme in THEMES if theme.battle_pay is not None
        for pool, chance in theme.battle_pay.extra_drop_chances.items()
    }


def reward_kind(theme, stage_id, battle_type):
    """The kind of rows of a battle; a special stage with a sure relic counts as an emergency battle."""
    if stage_id is None:
        return battle_type
    stage = theme["stages"][stage_id]
    if stage["isBoss"] and _BOSS_STAGE.fullmatch(stage_id):
        return BOSS
    # LOCAL: the special bosses count as emergency battles.
    return ELITE if stage["isElite"] or stage["isBoss"] else NORMAL


def talent_experience_factor(theme_id, percent):
    """What the experience talents of a run multiply a battle's experience by."""
    return 1.1 ** (percent / 10) if _pay_for(theme_id).compound_talents else 1 + percent / 100


def _boss_floor(stage_id):
    floors = const_json_loader[RLV2_DATA]["stage_floor"]
    _, boss_floors, _ = _stage_overrides()
    if stage_id in boss_floors:
        return boss_floors[stage_id]
    return floors[stage_id] if stage_id in floors else 3


def stage_pay(theme_id, stage_id, kind):
    """(experience, ingots) of a stage, before any bonus."""
    if stage_id is not None:
        stages, _, _ = _stage_overrides()
        for key in (stage_id, _VARIANT.sub("", stage_id)):
            if key in stages:
                return stages[key]
        if match := _FLOOR_STAGE.fullmatch(stage_id.removesuffix("_dlc1")):
            return _pay_for(theme_id).floors[min(int(match[1]), 6) - 1][kind == ELITE]
    if kind == BOSS:
        floor = 3 if stage_id is None else _boss_floor(stage_id)
        if floor > 3:
            return _pay_for(theme_id).bosses[3 if floor > 5 else 2]
        match = None if stage_id is None else _BOSS_STAGE.fullmatch(stage_id)
        return _pay_for(theme_id).bosses[1 if match and match[1] else 0]
    # A stage without a floor pays as floor I.
    return _pay_for(theme_id).floors[0][kind == ELITE]


def ticket_options(theme_id, stage_id, kind):
    """How many tickets the row of a stage offers to pick from."""
    _, _, stage_options = _stage_overrides()
    if stage_id in stage_options:
        return stage_options[stage_id]
    match = None if stage_id is None else _FLOOR_STAGE.fullmatch(stage_id.removesuffix("_dlc1"))
    if match is None:
        return 1
    return _pay_for(theme_id).ticket_options[kind][min(int(match[1]), 6) - 1]


def default_ticket_weights(theme_id, kind):
    return _pay_for(theme_id).boss_tickets if kind == BOSS else PROFESSION_TICKETS


def _relic_sum(theme, inventory, key):
    return sum(int(fields["count"]["value"]) for fields in relic_fields(theme, inventory, key))


def ticket_changes(theme, inventory, mask):
    """{ticket: what a held relic turns it into} in "battle" rewards or "shop" shelves."""
    return {
        fields["from"]["valueStr"]: fields["to"]["valueStr"]
        for fields in relic_fields(theme, inventory, "change_reward") if mask in fields["mask"]["valueStr"].split(",")
    }


def ticket_rows(theme, theme_id, inventory, weights, options, seed, changes):
    """The tickets of each row: one row per entry of `weights`, and a further one where a relic draws it."""
    rows = list(weights)
    rng = Random(f"{seed}:further")
    if rows and any(
        rng.random() < fields["up"]["value"] for fields in relic_fields(theme, inventory, "battle_extra_recruit")
    ):
        rows.append(rows[0])
    count = options + _relic_sum(theme, inventory, "battle_extra_recruit_ticket")
    changes = {**changes, **ticket_changes(theme, inventory, "battle")}
    offered = []
    for number, row in enumerate(rows):
        kinds = weighted_sample(Random(f"{seed}:ticket:{number}"), row, count)
        items = (f"{theme_id}_recruit_ticket_{kind}" for kind in kinds)
        offered.append(list(dict.fromkeys(changes.get(item, item) for item in items)))
    return offered


def default_relic_rule(theme_id, kind):
    return _BOSS_RELIC_RULE if kind == BOSS else _pay_for(theme_id).relic_rows[kind]


def relic_row(theme, inventory, relics, rule, seed):
    """The relics to pick one from; empty when the battle drops none. `relics` holds (id, rarity) pairs."""
    percent, weights, count = rule
    rng = Random(f"{seed}:relic")
    if rng.randrange(100) >= percent:
        return []
    count += _relic_sum(theme, inventory, "battle_extra_relic")
    pools = {}
    for item_id, rarity in relics:
        pools.setdefault(rarity, []).append(item_id)
    picked = []
    while pools and len(picked) < count:
        # Any rarity serves once the wanted ones are used up.
        open_weights = {key: weights[key] for key in pools if key in weights} or dict.fromkeys(pools, 1)
        rarity = weighted_sample(rng, open_weights)[0]
        picked.append(pools[rarity].pop(rng.randrange(len(pools[rarity]))))
        if not pools[rarity]:
            del pools[rarity]
    return picked
