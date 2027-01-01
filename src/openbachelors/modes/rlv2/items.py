import re
from functools import cache, partial

from ...const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...util import run_random
from ...util.run_random import random
from ..run_economy import economy
from . import THEMES, theme_of
from .battle_pay import (
    default_relic_rule, default_ticket_weights, relic_row, reward_kind, stage_pay, ticket_options, ticket_rows,
)
from .effects import RELIC_EFFECTS, RELICS, RelicEffect
from .relic_draw import draw_relics
from .relic_unlock import run_unlocked
from .relics import level_rewards, raised_battle_earning
from .meta import roguelike_experience_gain
from .recruit import is_obtainable, ticket_traits
from .progress import ordinary_map
from .squads import squad_buff_fields


STARTING_PROFESSIONS = {
    "recruit_group_1": ("pioneer", "sniper", "special"),
    "recruit_group_2": ("tank", "caster", "sniper"),
    "recruit_group_3": ("warrior", "support", "medic"),
    "recruit_group_4": ("pioneer", "support", "special"),
    "recruit_group_5": ("tank", "caster", "medic"),
}
RANDOM_RECRUIT_GROUP = "recruit_group_random"
FRONTLINE = ("pioneer", "warrior", "tank", "special")
RANGED = ("sniper", "caster", "medic", "support")
DIRECT_RESOURCES = {
    "GOLD": "gold",
    "SHIELD": "shield",
    "SQUAD_CAPACITY": "capacity",
}
TICKET_KINDS = ("RECRUIT_TICKET", "UPGRADE_TICKET")
# Item types only the theme managers can credit.
THEME_CURRENCIES = ("CHAOS_PURIFY", "DICE_POINT", "FRAGMENT", "KEY_POINT", "SAN_POINT", "VISION")
PICKUP_KINDS = ("GOLD", "HP", "HPMAX", "POPULATION", "SHIELD", "SQUAD_CAPACITY")
# Relics of endings and of other relics never drop at random.
SPECIAL_RELIC = re.compile(r"_relic_(artifact|boss|encounter|final)_")
MIN_UNSOLD_GOLD = 10
CLIENT_APPLIED_TYPES = ("RELIC", "BAND")


def starting_roguelike_property(init, max_level):
    return {
        "exp": 0, "level": 1, "maxLevel": max_level,
        "hp": {"current": init["initialHp"], "max": init["initialMaxHp"] or init["initialHp"]},
        "gold": init["initialGold"], "shield": init["initialShield"],
        "capacity": init["initialSquadCapacity"],
        "population": {"cost": 0, "max": init["initialPopulation"]},
        "conPerfectBattle": 0, "hpShowState": "NORMAL",
    }


@cache
def _event_relics(theme_id):
    """Relics that an event or the opening choice hands out by name."""
    choices = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]["choices"]
    return {relic.id for relic in RELICS if relic.handed_out}.union(
        row["displayData"]["itemId"] for _, row in choices if row["displayData"]["itemId"] is not None
    )


def gold_relic(theme, item_id):
    """Shops never sell the relics that are nothing but gold."""
    gold = 0
    for _, buff in theme["relics"][item_id]["buffs"]:
        fields = {row["key"]: row for _, row in buff["blackboard"]}
        if buff["key"] == "immediate_reward" and fields["id"]["valueStr"] == theme["gameConst"]["goldItemId"]:
            gold += fields["count"]["value"]
    return gold >= MIN_UNSOLD_GOLD


def _usable_ticket(theme, ticket_id, troop):
    # Only callers that can open a granted ticket pass the current troop.
    if troop is None:
        return False
    if ticket_id not in theme["recruitTickets"]:
        return True
    _, temporary, _ = ticket_traits(theme, ticket_id)
    if not temporary:
        return True

    from ...util.player_data import player_data_template

    ticket = theme["recruitTickets"][ticket_id]
    professions = ticket["professionList"].copy()
    rarities = ticket["rarityList"].copy()
    recruited = {card["charId"] for _, card in troop["chars"]}
    characters = const_json_loader[CHARACTER_TABLE]
    for _, card in player_data_template["troop"]["chars"]:
        char_id = card["charId"]
        if char_id in recruited or not is_obtainable(char_id):
            continue
        if characters[char_id]["profession"] in professions and characters[char_id]["rarity"] in rarities:
            return True
    return False


def _exclude_grade_variants(theme, grade, excluded):
    for _, group in theme["difficultyUpgradeRelicGroups"]:
        variants = {row["relicId"]: row["equivalentGrade"] for _, row in group["relicData"]}
        eligible = [item_id for item_id, minimum in variants.items() if grade >= minimum]
        if eligible and excluded.isdisjoint(variants):
            # Exactly one tier may drop, and owning any tier exhausts the group.
            del variants[max(eligible, key=variants.__getitem__)]
        excluded.update(variants)


def _supported_relic_effect(theme, buff, troop):
    fields = {row["key"]: row for _, row in buff["blackboard"]}
    effect = RELIC_EFFECTS.get(buff["key"])
    if effect is None or not effect.pooled:
        return False
    return effect.droppable is None or effect.droppable(theme, fields, troop)


def _theme_for_resource(resource):
    return next((entry for entry in THEMES if resource.startswith(f"{entry.id}_")), None)


def _reward_drops(theme, fields, troop, *, tickets=False):
    """Whether a run can credit what a reward gives; only a pickup can also hand out a ticket."""
    resource, items = fields["id"]["valueStr"], theme["items"]
    if tickets and resource in theme_of(theme["gameConst"]["goldItemId"].removesuffix("_gold")).gift_pools:
        return True
    if fields.keys() != {"id", "count"} or resource not in items or fields["count"]["value"] == 0:
        return False
    kind = items[resource]["type"]
    if kind in PICKUP_KINDS or kind in THEME_CURRENCIES:
        return True
    if kind in ("MAX_WEIGHT", "STASH_RECRUIT_LIMIT"):
        entry = _theme_for_resource(resource)
        return entry is not None and resource in entry.extra_pickup_items
    return tickets and kind in TICKET_KINDS and _usable_ticket(theme, resource, troop)


def available_run_relics(theme, inventory, *, troop=None, grade=None, first_floor_shop=False, run_progress=None):
    excluded = {relic["id"] for _, relic in inventory["relic"]}
    gold_id = theme["gameConst"]["goldItemId"]
    theme_id = gold_id.removesuffix("_gold")
    excluded |= _event_relics(theme_id)
    if grade is not None and "difficultyUpgradeRelicGroups" in theme:
        _exclude_grade_variants(theme, grade, excluded)
    unlocked, route_relics = run_unlocked(), False
    if grade is not None and run_progress is not None and gold_id != theme_id:
        relic_pool = theme_of(theme_id).relic_pool
        if relic_pool is not None:
            recorded, route_relics = relic_pool(run_progress)
            unlocked |= recorded
    marked = tuple(RELICS)
    served = {relic.id for relic in marked if relic.on_route} if route_relics else ()
    first_floor_only = () if first_floor_shop else {relic.id for relic in marked if relic.first_floor}
    definitions = theme["relics"]
    return [
        (item_id, item["rarity"])
        for item_id, item in theme["items"]
        if item["type"] == "RELIC" and item["subType"] == "NONE"
        and (item["unlockCondDesc"] in ("", None) or item_id in unlocked)
        and "_relic_" in item_id and (item_id in served or not SPECIAL_RELIC.search(item_id))
        and item_id not in first_floor_only
        and item_id not in excluded
        and item_id in definitions and len(definitions[item_id]["buffs"])
        and (
            item_id in served
            or all(_supported_relic_effect(theme, buff, troop) for _, buff in definitions[item_id]["buffs"])
        )
    ]


def apply_run_resource(prop, kind, count, *, hp_cap=True):
    if kind in DIRECT_RESOURCES:
        field = DIRECT_RESOURCES[kind]
        prop[field] = max(0, prop[field] + count)
    elif kind == "HP":
        hp = prop["hp"]
        if hp_cap:
            hp["current"] = max(1, min(hp["max"], hp["current"] + count))
        else:
            hp["current"] = max(1, hp["current"] + count)
            hp["max"] = max(hp["max"], hp["current"])
    elif kind == "HPMAX":
        hp = prop["hp"]
        hp["max"] = max(1, hp["max"] + count)
        hp["current"] = max(1, min(hp["max"], hp["current"] + count))
    elif kind == "POPULATION":
        pop = prop["population"]
        pop["max"] = max(pop["cost"], pop["max"] + count)


def _turn_life_into_shield(theme, prop, buff, is_band):
    items = theme["items"]
    fields = {item["key"]: item for _, item in buff["blackboard"]}
    kinds = [items[fields[key]["valueStr"]]["type"] for key in ("id_a", "id_b")]
    if kinds in (["HP", "SHIELD"], ["HPMAX", "SHIELD"]):
        hp = prop["hp"]
        prop["shield"] += hp["max" if kinds[0] == "HPMAX" else "current"] - 1
        hp["current"] = 1
        if kinds[0] == "HPMAX":
            hp["max"] = 1
    return ()


def _reward_parts(theme, buff):
    """(item id, count) of a buff which gives items, None when it names none the theme has."""
    fields = {item["key"]: item for _, item in buff["blackboard"]}
    resource = fields["id"]["valueStr"] if "id" in fields else None
    if resource not in theme["items"] or "count" not in fields:
        return None
    return resource, int(fields["count"]["value"])


def _pick_up_reward(theme, prop, buff, is_band):
    if (reward := _reward_parts(theme, buff)) is None:
        return ()
    resource, count = reward
    kind = theme["items"][resource]["type"]
    if is_band and kind == "RELIC":
        return [resource] * count
    entry = _theme_for_resource(resource) if kind == "HP" else None
    apply_run_resource(prop, kind, count, hp_cap=entry is None or entry.manager.life_capped)
    return ()


def _pick_up_cover(theme, prop, buff, is_band):
    """The life a squad or relic names replaces the life of the run."""
    if (reward := _reward_parts(theme, buff)) is None:
        return ()
    resource, count = reward
    if theme["items"][resource]["type"] == "HP":
        hp = prop["hp"]
        hp["current"] = max(1, min(hp["max"], count))
    return ()


def apply_immediate_relic(theme, prop, item_id):
    relics = theme["relics"]
    if item_id not in relics:
        return []
    items = theme["items"]
    is_band = item_id in items and items[item_id]["type"] == "BAND"
    granted_relics = []
    for _, buff in relics[item_id]["buffs"]:
        effect = RELIC_EFFECTS.get(buff["key"])
        if effect is not None and effect.picked_up is not None:
            granted_relics.extend(effect.picked_up(theme, prop, buff, is_band))
    return granted_relics


def immediate_theme_currencies(theme, item_id):
    """(item id, count) of the theme currencies a relic grants on pickup; squads hand out their own."""
    relics, items = theme["relics"], theme["items"]
    if item_id not in relics or item_id not in items or items[item_id]["type"] != "RELIC":
        return
    for _, buff in relics[item_id]["buffs"]:
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        if buff["key"] == "immediate_reward" and fields["id"]["valueStr"] in items:
            if items[fields["id"]["valueStr"]]["type"] in (*THEME_CURRENCIES, "MAX_WEIGHT"):
                yield fields["id"]["valueStr"], int(fields["count"]["value"])


def immediate_costs(theme, item_id):
    """(item id, count) a relic takes on pickup; the route which hands out an own_route relic charges it itself."""
    relics, items, relic = theme["relics"], theme["items"], RELICS.get(item_id)
    if item_id not in relics or item_id not in items or items[item_id]["type"] != "RELIC":
        return
    if relic is not None and relic.own_route:
        return
    for _, buff in relics[item_id]["buffs"]:
        if buff["key"] == "immediate_cost" and (cost := _reward_parts(theme, buff)) is not None:
            yield cost


def immediate_reward_tickets(theme, item_id):
    """Recruit and upgrade ticket IDs a relic grants on pickup, one entry per ticket."""
    relics, items = theme["relics"], theme["items"]
    if item_id not in relics:
        return []
    tickets = []
    for _, buff in relics[item_id]["buffs"]:
        if buff["key"] != "immediate_reward":
            continue
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        resource = fields["id"]["valueStr"] if "id" in fields else None
        if resource in items and items[resource]["type"] in TICKET_KINDS and "count" in fields:
            tickets.extend([resource] * int(fields["count"]["value"]))
    return tickets


def run_relic_buffs(theme, inventory):
    """Battle buffs of held items. The client applies the buffs of RELIC and BAND items itself."""
    relics, items = theme["relics"], theme["items"]
    return [
        buff.copy()
        for _, item in inventory["relic"]
        if item["id"] in relics and not (item["id"] in items and items[item["id"]]["type"] in CLIENT_APPLIED_TYPES)
        for _, buff in relics[item["id"]]["buffs"]
        if (effect := RELIC_EFFECTS.get(buff["key"])) is not None and effect.sent
    ]


def _bag_carries_life(theme, current):
    """True when a coin in the Yan copper bag grants temporary life while it sits there."""
    module = current["module"]
    if module is None or "copper" not in module:
        return False
    coins = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][current["game"]["theme"]]["copper"]["copperData"]
    relics = theme["relics"]
    return any(
        buff["key"] == "level_life_point_add"
        for _, coin in module["copper"]["bag"] if coin["id"] in coins
        for _, buff_id in coins[coin["id"]]["buffItemIdList"] if buff_id in relics
        for _, buff in relics[buff_id]["buffs"]
    )


def life_after_battle(theme, current, battle, remaining):
    """Life and shield after a battle, whose reported life is the sum of both. Temporary life is spent first."""
    prop = current["player"]["property"]
    life, shield = prop["hp"]["current"], prop["shield"]
    if remaining is None:
        return remaining, shield
    relics = theme["relics"]
    carries = (
        current["buff"]["tmpHP"] > 0
        or any(buff["key"] == "level_life_point_add" for _, buff in battle["unKeepBuff"])
        or any(
            buff["key"] == "level_life_point_add"
            for _, item in current["inventory"]["relic"] if item["id"] in relics
            for _, buff in relics[item["id"]]["buffs"]
        )
        or _bag_carries_life(theme, current)
    )
    if carries:
        remaining = min(remaining, life + shield)
    shield = min(shield, max(0, remaining - life))
    return remaining - shield, shield


def _battle_seed(player_data, current, stage_id):
    """The key of the draws of one battle: the seed of the run, the place and the stage."""
    from .game import RUN_PROGRESS

    progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {}) if player_data is not None else {}
    player = current["player"]
    cursor = player["cursor"] if "cursor" in player else None
    place = ""
    if cursor is not None and cursor["position"] is not None:
        place = f"{cursor['zone']}:{cursor['position']['x']},{cursor['position']['y']}"
    return f"{progress.get('map_seed')}:{place}:{stage_id}"


def battle_rewards(
    player_data, theme, current, battle_type, *, levels=None, experience=None, prepare_earn=None, stage_id=None,
    resident_rewards=None, drops=(), ticket_weights=None, ticket_changes=None, relic_rule=None,
):
    """Prepare any route's earn adjustment from (game, inventory, stage_id) before paying battle rewards."""
    game, inventory = current["game"], current["inventory"]
    kind = reward_kind(theme, stage_id, battle_type)
    default_experience, amount = resident_rewards or stage_pay(stage_id, kind)
    adjust_earn = prepare_earn(game, inventory, stage_id) if prepare_earn is not None else None
    if experience is None:
        experience = roguelike_experience_gain(player_data, default_experience)
    else:
        experience = raised_battle_earning(theme, inventory, f"{game['theme']}_exp", experience)
    gold_amount = raised_battle_earning(theme, inventory, theme["gameConst"]["goldItemId"], amount)
    if adjust_earn is not None:
        experience, gold_amount = adjust_earn(experience, gold_amount)
    prop = current["player"]["property"]
    levels = levels or theme["detailConst"]["playerLevelTable"]
    level = prop["level"]
    xp = prop["exp"] + experience
    earn = {"populationMax": 0, "squadCapacity": 0, "maxHpUp": 0}
    while level < prop["maxLevel"]:
        upgrade = levels[str(level + 1)]
        if xp < upgrade["exp"]:
            break
        level += 1
        xp -= upgrade["exp"]
        earn["populationMax"] += upgrade["populationUp"]
        earn["squadCapacity"] += upgrade["squadCapacityUp"]
        earn["maxHpUp"] += upgrade["maxHpUp"]
    for item_id, count in level_rewards(theme, inventory, prop["level"], level):
        apply_run_resource(prop, theme["items"][item_id]["type"], count)
    prop["level"] = level
    prop["exp"] = xp if level < prop["maxLevel"] else 0
    prop["population"]["max"] += earn["populationMax"]
    prop["capacity"] += earn["squadCapacity"]
    if earn["maxHpUp"]:
        apply_run_resource(prop, "HPMAX", earn["maxHpUp"])

    gold = {
        "sub": 0, "id": theme["gameConst"]["goldItemId"],
        "count": gold_amount,
    }
    groups = [{"index": 0, "items": [gold], "done": False}]
    troop = current["troop"] if "troop" in current else None
    grade = game["modeGrade"]
    run_progress = None
    if player_data is not None and theme_of(game["theme"]).relic_pool is not None and ordinary_map(game):
        from .game import RUN_PROGRESS

        run_progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    seed = _battle_seed(player_data, current, stage_id)
    # A stage with its own pay has no relic row unless the route gives it a rule.
    if relic_rule is None and resident_rewards is None:
        relic_rule = default_relic_rule(kind)
    relics = []
    if relic_rule is not None:
        pool = available_run_relics(theme, inventory, troop=troop, grade=grade, run_progress=run_progress)
        relics = relic_row(theme, inventory, pool, relic_rule, seed)
    if ticket_weights is None:
        ticket_weights = (default_ticket_weights(kind),)
    tickets = ticket_rows(
        theme, game["theme"], inventory, ticket_weights, ticket_options(stage_id, kind),
        seed, ticket_changes or {},
    )
    for offered in (*tickets, relics, *drops):
        if not offered:
            continue
        items = [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(offered)]
        groups.append({"index": len(groups), "items": items, "done": False})
    earn.update(damage=0, hp=0, shield=0, exp=experience)
    return {"earn": earn, "rewards": groups, "show": "1", "state": 0, "isPerfect": 1}


def extra_battle_relic(theme, current, groups):
    pool_id = next((fields["id"]["valueStr"] for fields in squad_buff_fields(theme, current, "drop_extra_pool")), None)
    chance = economy("extra_drop.chance").get(pool_id)
    if chance is None or random() >= chance:
        return None
    shown = {item["id"] for group in groups for item in group["items"]}
    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    pool = [relic for relic in relics if relic[0] not in shown]
    picked = draw_relics(run_random, pool, weights=economy("free.relic_rarity"))
    return picked[0][0] if picked else None


def unsupported_relic_effects(theme_id, theme):
    """{effect key: ids} of the relics of the theme which an effect keeps out of its random pools."""
    # Any character stands for a troop, so that a ticket counts as usable.
    troop, kept_out = {"chars": ()}, {}
    elsewhere = _event_relics(theme_id) | {relic.id for relic in RELICS if relic.on_route}
    for item_id, item in theme["items"]:
        if (
            item["type"] != "RELIC" or item["subType"] != "NONE" or item_id not in theme["relics"]
            or "_relic_" not in item_id or SPECIAL_RELIC.search(item_id) or item_id in elsewhere
        ):
            continue
        for _, buff in theme["relics"][item_id]["buffs"]:
            if not _supported_relic_effect(theme, buff, troop):
                kept_out.setdefault(buff["key"], set()).add(item_id)
    return kept_out


EFFECTS = (
    RelicEffect(id="immediate_reward", droppable=partial(_reward_drops, tickets=True), picked_up=_pick_up_reward),
    RelicEffect(id="immediate_cost", droppable=_reward_drops),
    RelicEffect(id="battle_extra_reward", droppable=_reward_drops),
    RelicEffect(id="gain_on_perfect", droppable=_reward_drops),
    RelicEffect(id="item_cover_set", picked_up=_pick_up_cover),
    RelicEffect(id="count_a_to_b", picked_up=_turn_life_into_shield),
)
