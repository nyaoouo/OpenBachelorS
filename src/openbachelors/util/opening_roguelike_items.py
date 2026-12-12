from random import sample

from ..const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_challenge import opening_challenge_battle_gold
from .opening_roguelike_meta import opening_roguelike_experience_gain
from .opening_roguelike_recruit import opening_obtainable, opening_ticket_traits
from .opening_roguelike_sarkaz_lotus import sarkaz_lotus_battle_rewards
from .opening_roguelike_yan_memory import YAN_RECORDING, YAN_SCOPE, yan_memory_battle_earn


STARTING_PROFESSIONS = {
    "recruit_group_1": ("pioneer", "sniper", "special"),
    "recruit_group_2": ("tank", "caster", "sniper"),
    "recruit_group_3": ("warrior", "support", "medic"),
    "recruit_group_4": ("pioneer", "support", "special"),
    "recruit_group_5": ("tank", "caster", "medic"),
    "recruit_group_c4": ("sniper", "sniper", "caster", "caster"),
    "recruit_group_c5": ("warrior", "warrior", "tank", "tank"),
}
DIRECT_RESOURCES = {
    "GOLD": "gold",
    "SHIELD": "shield",
    "SQUAD_CAPACITY": "capacity",
}
TICKET_KINDS = ("RECRUIT_TICKET", "UPGRADE_TICKET")
BATTLE_BUFFS = {
    "char_ability_new", "char_attribute_add", "char_attribute_mul", "char_skill",
    "global_buff_normal", "global_buff_stack", "level_char_limit_add",
    "squad_attribute_add", "squad_attribute_mul", "zone_into_buff",
}
CLIENT_APPLIED_TYPES = ("RELIC", "BAND")


def starting_roguelike_property(init, levels):
    return {
        "exp": 0, "level": 1, "maxLevel": len(levels),
        "hp": {"current": init["initialHp"], "max": init["initialMaxHp"] or init["initialHp"]},
        "gold": init["initialGold"], "shield": init["initialShield"],
        "capacity": init["initialSquadCapacity"],
        "population": {"cost": 0, "max": init["initialPopulation"]},
        "conPerfectBattle": 0, "hpShowState": "NORMAL",
    }


def _blackflow_temporary_relic(theme, item_id, troop):
    # Only callers that can open a granted ticket pass the current troop.
    if troop is None or not item_id.startswith("rogue_6_relic_") or len(theme["relics"][item_id]["buffs"]) != 1:
        return False
    tickets = immediate_reward_tickets(theme, item_id)
    if len(tickets) != 1 or tickets[0] not in theme["recruitTickets"]:
        return False
    ticket_id = tickets[0]
    _, temporary, _ = opening_ticket_traits(theme, ticket_id)
    if not temporary:
        return False

    from .player_data import player_data_template

    ticket = theme["recruitTickets"][ticket_id]
    professions = ticket["professionList"].copy()
    rarities = ticket["rarityList"].copy()
    recruited = {card["charId"] for _, card in troop["chars"]}
    characters = const_json_loader[CHARACTER_TABLE]
    for _, card in player_data_template["troop"]["chars"]:
        char_id = card["charId"]
        if char_id in recruited or not opening_obtainable(char_id):
            continue
        if characters[char_id]["profession"] in professions and characters[char_id]["rarity"] in rarities:
            return True
    return False


def _exclude_blackflow_variants(theme, grade, excluded):
    for _, group in theme["difficultyUpgradeRelicGroups"]:
        variants = {row["relicId"]: row["equivalentGrade"] for _, row in group["relicData"]}
        eligible = [item_id for item_id, minimum in variants.items() if grade >= minimum]
        if eligible and excluded.isdisjoint(variants):
            # Exactly one tier may drop, and owning any tier exhausts the group.
            del variants[max(eligible, key=variants.__getitem__)]
        excluded.update(variants)


def _blackflow_direct_reward(theme, item_id, buff):
    if not item_id.startswith("rogue_6_relic_legacy_") or buff["key"] != "immediate_reward":
        return False
    fields = {row["key"]: row for _, row in buff["blackboard"]}
    if fields.keys() != {"id", "count"} or fields["count"]["value"] <= 0:
        return False
    resource = fields["id"]["valueStr"]
    items = theme["items"]
    return resource in items and items[resource]["type"] in ("HP", "HPMAX", "POPULATION", "SQUAD_CAPACITY", "SHIELD")


def available_run_relics(theme, inventory, *, troop=None, grade=None):
    excluded = {relic["id"] for _, relic in inventory["relic"]}
    blackflow = grade is not None and theme["gameConst"]["goldItemId"] == "rogue_6_gold"
    if blackflow:
        _exclude_blackflow_variants(theme, grade, excluded)
    definitions = theme["relics"]
    return [
        (item_id, item["rarity"])
        for item_id, item in theme["items"]
        if item["type"] == "RELIC" and item["subType"] == "NONE"
        and item["unlockCondDesc"] in ("", None) and item_id not in excluded
        and item_id in definitions and len(definitions[item_id]["buffs"])
        and (
            all(
                buff["key"] in BATTLE_BUFFS or (blackflow and _blackflow_direct_reward(theme, item_id, buff))
                for _, buff in definitions[item_id]["buffs"]
            )
            or _blackflow_temporary_relic(theme, item_id, troop)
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


def apply_immediate_relic(theme, prop, item_id):
    relics = theme["relics"]
    if item_id not in relics:
        return []
    items = theme["items"]
    is_band = item_id in items and items[item_id]["type"] == "BAND"
    granted_relics = []
    for _, buff in relics[item_id]["buffs"]:
        effect = buff["key"]
        if effect != "immediate_reward" and not (is_band and effect == "item_cover_set"):
            continue
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        resource = fields["id"]["valueStr"] if "id" in fields else None
        if resource not in items or "count" not in fields:
            continue
        kind = items[resource]["type"]
        count = int(fields["count"]["value"])
        if effect == "item_cover_set":
            if kind == "HP":
                hp = prop["hp"]
                hp["current"] = max(1, min(hp["max"], count))
        elif is_band and kind == "RELIC":
            granted_relics.extend([resource] * count)
        else:
            apply_run_resource(prop, kind, count)
    return granted_relics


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
        if buff["key"] in BATTLE_BUFFS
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
    """Run life after a battle. Temporary life is spent first, so it never raises the run's life."""
    if remaining is None:
        return remaining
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
    return min(remaining, current["player"]["property"]["hp"]["current"]) if carries else remaining


def opening_battle_rewards(
    player_data, theme, current, battle_type, *, levels=None, experience=None, lotus_petal=False, stage_id=None,
):
    amount, default_experience = {
        "cntBattleNormal": (4, 8),
        "cntBattleElite": (6, 12),
        "cntBattleBoss": (8, 16),
    }[battle_type]
    game = current["game"]
    held_ids = ()
    if (
        stage_id is not None and game["theme"] == "rogue_5" and game["mode"] == "NORMAL"
        and ("predefined" not in game or game["predefined"] is None)
    ):
        held_ids = tuple(item["id"] for _, item in current["inventory"]["relic"])
    if YAN_SCOPE in held_ids and stage_id == YAN_RECORDING:
        amount, default_experience = 8, 70
    if experience is None:
        experience = opening_roguelike_experience_gain(player_data, default_experience)
    experience, gold_amount = sarkaz_lotus_battle_rewards(
        has_petal=lotus_petal, experience=experience, gold=opening_challenge_battle_gold(theme, current, amount),
    )
    if YAN_SCOPE in held_ids:
        experience, gold_amount = yan_memory_battle_earn(exp=experience, gold=gold_amount, held_ids=held_ids)
    prop = current["player"]["property"]
    levels = levels or theme["detailConst"]["playerLevelTable"]
    level = prop["level"]
    xp = prop["exp"] + experience
    earn = {"populationMax": 0, "squadCapacity": 0, "maxHpUp": 0}
    while level < prop["maxLevel"]:
        upgrade = levels[str(level + 1)]
        required = upgrade["exp"] - levels[str(level)]["exp"]
        if xp < required:
            break
        level += 1
        xp -= required
        earn["populationMax"] += upgrade["populationUp"]
        earn["squadCapacity"] += upgrade["squadCapacityUp"]
        earn["maxHpUp"] += upgrade["maxHpUp"]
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
    grade = None
    if player_data is not None and game["theme"] == "rogue_6" and game["mode"] == "NORMAL":
        from .opening_roguelike import RUN_PROGRESS

        run = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2:
            grade = game["modeGrade"]
    relics = available_run_relics(theme, current["inventory"], troop=troop, grade=grade)
    if relics:
        choices = [
            {"sub": sub, "id": item_id, "count": 1}
            for sub, (item_id, _) in enumerate(sample(relics, min(2, len(relics))))
        ]
        groups.append({"index": 1, "items": choices, "done": False})
    earn.update(damage=0, hp=0, shield=0, exp=experience)
    return {"earn": earn, "rewards": groups, "show": "1", "state": 0, "isPerfect": 1}
