import re
from functools import cache

from ..const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_blackflow import BLACKFLOW_RULES, BLACKFLOW_SILVER_SEAL, BLACKFLOW_SILVER_SEAL_UNLOCKED
from .opening_roguelike_held_relics import level_rewards, raised_battle_earning, relic_fields
from .opening_roguelike_meta import opening_roguelike_experience_gain
from .opening_roguelike_recruit import opening_obtainable, opening_ticket_traits
from .opening_roguelike_sarkaz_lotus import sarkaz_lotus_battle_rewards
from .opening_roguelike_yan_memory import YAN_RECORDING, YAN_SCOPE, yan_memory_battle_earn
from .run_random import sample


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
# Further effects which the client's RoguelikeBattleManager applies by itself for a held relic.
RELIC_BATTLE_BUFFS = BATTLE_BUFFS | {
    "char_ability_new_at_root", "char_attribute_final_scaler", "char_random_target_attribute",
    "char_random_target_attribute_random_multi", "char_skill_cost_mul", "char_specific_target_attribute_cost",
    "char_squad_attribute_add", "char_squad_attribute_mul", "deck_card_buff", "enemy_attribute_add",
    "enemy_attribute_mul", "global_buff_override_blackboard", "global_buff_stack_base_one",
    "global_buff_with_condition", "level_init_cost_add", "level_init_cost_add_by_squad", "level_max_cost_add",
    "misc_insert_token_card", "misc_random_insert_token_card", "misc_shuffle_deck_cost",
}
# The client multiplies these by a resource of the run or by the layer the server keeps for the relic.
RELIC_LAYER_BUFFS = {
    "global_buff_layer", "layer_char_attribute_add", "layer_char_attribute_final_scaler", "layer_char_attribute_mul",
    "layer_char_random_target_attribute", "level_init_cost_add_by_layer",
}
# Effects the server applies for a held relic.
RELIC_SERVER_BUFFS = {
    "add_node_refresh_count", "battle_extra_relic", "condition_node_into_reward", "count_a_to_b", "direct_upgrade",
    "inspiration_extra_reward", "layer_after_battle_data", "layer_after_battle_node", "layer_after_perfect_battle",
    "layer_copper_owned", "layer_inspiration", "layer_item_cost", "layer_relic_owned", "next_recruit_upgrade_char_buff",
    "node_into_reward", "player_level_rewards", "recruit_cost", "shop_discount", "shop_discount_item",
    "shop_discount_rarity", "up_reward",
}
# Item types only the theme managers can credit.
THEME_CURRENCIES = ("CHAOS_PURIFY", "DICE_POINT", "FRAGMENT", "SAN_POINT", "VISION")
PICKUP_KINDS = ("GOLD", "HP", "HPMAX", "POPULATION", "SHIELD", "SQUAD_CAPACITY")
# Relics of endings and of other relics never drop at random; EVENT_RELICS have no choice row of their own.
SPECIAL_RELIC = re.compile(r"_relic_(artifact|boss|encounter|final)_")
EVENT_RELICS = {"rogue_5_relic_richg_1", "rogue_6_relic_cargo_13"}
# PRTS: these eight 典训 and the permission card lie only on the shelf of the first floor.
FIRST_FLOOR_RELIC = re.compile(r"^rogue_5_relic_legacy_[1-9]$")
MIN_UNSOLD_GOLD = 10
CLIENT_APPLIED_TYPES = ("RELIC", "BAND")
BLACKFLOW_BANK_CUP = "rogue_6_relic_legacy_60"
BLACKFLOW_BANK_CUP_UNLOCKED = "blackflowBankCupUnlocked"
BLACKFLOW_GROUND_ARMOR = "rogue_6_relic_legacy_14"
BLACKFLOW_GROUND_ARMOR_UNLOCKED = "groundArmorUnlocked"
BLACKFLOW_BAND_RELICS_UNLOCKED = "bandRelicsUnlocked"
BLACKFLOW_BAND_RELICS = {
    "rogue_6_band_8": "rogue_6_relic_legacy_17",
    "rogue_6_band_12": "rogue_6_relic_legacy_20",
    "rogue_6_band_11": "rogue_6_relic_legacy_56",
    "rogue_6_band_9": "rogue_6_relic_legacy_101",
    "rogue_6_band_10": "rogue_6_relic_hand_7",
}


BLACKFLOW_UNLOCKED_RELICS = "unlockedRelics"
# unlockCondDesc of the locked relics whose condition the server records; PRTS shows the ones printed as ？？？.
BLACKFLOW_UNLOCKS = {
    ("ending", "ro6_ending_1"): ("fight_23",),
    ("ending", "ro6_ending_2"): ("legacy_11", "cargo_5", "cargo_6"),
    ("ending", "ro6_ending_3"): ("fight_10",),
    ("clears", 1): ("fight_3", "fight_4", "fight_5", "fight_6"),
    ("clears", 2): ("fight_12",),
    ("clears", 3): ("legacy_93",),
    ("clears", 4): ("fight_16", "fight_17"),
    ("clears", 5): ("legacy_104", "fight_20"),
    ("clears", 6): ("legacy_82", "legacy_90"),
    ("clears", 7): ("legacy_119", "legacy_120", "legacy_121"),
    ("clears", 8): ("legacy_52",),
    ("clears", 9): ("legacy_137", "legacy_138", "legacy_139", "legacy_140"),
    ("clears", 10): ("artifact_1", "artifact_6"),
    ("wins", 20): ("legacy_125",),
    ("wins", 40): ("legacy_126",),
    ("wins", 60): ("legacy_127",),
    # Two wins over one general, in any version of his battle: 汉科, 德莱昂, 埃尔伯特.
    ("boss", "ro6_b_1"): ("fight_9",),
    ("boss", "ro6_b_2"): ("legacy_97",),
    ("boss", "ro6_b_3"): ("legacy_4",),
    ("zone", "zone_1"): ("legacy_110",),
}
# Relics which only an ordinary Blackflow run serves, the artifacts which drop at random among them.
BLACKFLOW_ROUTE_RELICS = frozenset(
    f"rogue_6_relic_{suffix}"
    for suffix in (
        "cargo_1", "cargo_2", "cargo_4", "cargo_5", "cargo_6", "cargo_7", "cargo_8", "cargo_9", "cargo_15",
        "cargo_16", "cargo_18", "cargo_21", "assign_15", "fight_20", "artifact_1", "artifact_3", "artifact_6",
        "artifact_7",
    )
)


BLACKFLOW_SMALL_GIFT = "rogue_6_relic_legacy_50"
BLACKFLOW_SMALL_GIFT_PRICE = 12
BLACKFLOW_SMALL_GIFT_DRAW_COUNT = 3
BLACKFLOW_SMALL_GIFT_UNLOCKED = "smallGiftUnlocked"
BLACKFLOW_SMALL_GIFT_POOL = tuple(
    f"rogue_6_relic_{suffix}"
    for suffix in (
        "legacy_2", "legacy_5", "legacy_8", "legacy_12", "legacy_15", "legacy_18", "legacy_33",
        "legacy_61", "legacy_64", "legacy_68", "legacy_70", "legacy_72", "legacy_76", "legacy_78",
        "legacy_84", "legacy_87", "legacy_92", "legacy_107", "legacy_114", "legacy_128", "legacy_130",
        "fight_16", "fight_17", "fight_27",
    )
)
BLACKFLOW_SMALL_GIFT_ENDING_RELICS = {"rogue_6_relic_fight_16", "rogue_6_relic_fight_17"}


def starting_roguelike_property(init, levels):
    return {
        "exp": 0, "level": 1, "maxLevel": len(levels),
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
    return EVENT_RELICS.union(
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
    _, temporary, _ = opening_ticket_traits(theme, ticket_id)
    if not temporary:
        return True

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
    if buff["key"] == "layer_relic_owned" and fields["sub_type"]["valueStr"] == "SECRET":
        # No run hands out the relics of the hidden zones.
        return False
    if buff["key"] not in ("immediate_reward", "battle_extra_reward", "gain_on_perfect"):
        return buff["key"] in RELIC_BATTLE_BUFFS | RELIC_LAYER_BUFFS | RELIC_SERVER_BUFFS
    resource, items = fields["id"]["valueStr"], theme["items"]
    if fields.keys() != {"id", "count"} or resource not in items or fields["count"]["value"] == 0:
        return False
    kind = items[resource]["type"]
    if kind in PICKUP_KINDS or kind in THEME_CURRENCIES:
        return True
    if kind == "MAX_WEIGHT":
        return resource == "rogue_4_max_weight"
    return kind in TICKET_KINDS and buff["key"] == "immediate_reward" and _usable_ticket(theme, resource, troop)


def _blackflow_band_completed_ending(theme, record, band):
    endings = record.get("bandCnt", {}).get(band, {})
    return any(ending in endings and type(endings[ending]) is int and endings[ending] > 0
               for ending, _ in theme["endings"])


def blackflow_ground_armor_eligible(theme, record):
    return _blackflow_band_completed_ending(theme, record, "rogue_6_band_13")


def blackflow_band_relics_eligible(theme, record):
    return [item_id for band, item_id in BLACKFLOW_BAND_RELICS.items()
            if _blackflow_band_completed_ending(theme, record, band)]


def blackflow_unlocked_relics(theme, record, zones):
    """Locked relics whose condition the account's Blackflow history meets; `zones` are the floors passed."""
    normal = record.get("endingCnt", {}).get("NORMAL", {})
    endings = {ending: normal[ending] for ending, _ in theme["endings"] if ending in normal and normal[ending] > 0}
    stages = record.get("stageCnt", {})
    clears, wins = sum(endings.values()), sum(stages.values())
    met = {
        "ending": endings.__contains__,
        "clears": lambda count: clears >= count,
        "wins": lambda count: wins >= count,
        "boss": lambda boss: sum(n for stage, n in stages.items() if f"{stage}_".startswith(f"{boss}_")) >= 2,
        "zone": lambda zone: clears > 0 or zone in zones,
    }
    return sorted(
        f"rogue_6_relic_{suffix}"
        for (kind, value), suffixes in BLACKFLOW_UNLOCKS.items() if met[kind](value)
        for suffix in suffixes
    )


def blackflow_pool_options(run):
    """The arguments of available_run_relics which the progress of a Blackflow run carries."""
    if (rules := run.get(BLACKFLOW_RULES)) is None:
        return {}
    return {
        "bank_cup_unlocked": run.get(BLACKFLOW_BANK_CUP_UNLOCKED, False),
        "ground_armor_unlocked": rules.get(BLACKFLOW_GROUND_ARMOR_UNLOCKED, False),
        "band_relics_unlocked": rules.get(BLACKFLOW_BAND_RELICS_UNLOCKED, ()),
        "silver_seal_unlocked": rules.get(BLACKFLOW_SILVER_SEAL_UNLOCKED, False),
        "unlocked": rules.get(BLACKFLOW_UNLOCKED_RELICS, ()),
        # Only new ordinary runs record their unlocks, so older runs keep their pool.
        "route_relics": BLACKFLOW_UNLOCKED_RELICS in rules,
    }


def blackflow_small_gift_unlock(theme, record):
    if not _blackflow_band_completed_ending(theme, record, "rogue_6_band_21"):
        return None
    normal = record.get("endingCnt", {}).get("NORMAL", {})
    count = sum(normal[ending] for ending, _ in theme["endings"]
                if ending in normal and type(normal[ending]) is int and normal[ending] > 0)
    return 2 if count >= 4 else 1


def blackflow_small_gift_candidates(theme, inventory, unlock, *, excluded=()):
    if unlock not in (1, 2) or theme["gameConst"]["goldItemId"] != "rogue_6_gold":
        return ()
    unavailable = {row["id"] for _, row in inventory["relic"]}.union(excluded)
    items = theme["items"]
    return tuple(
        item_id for item_id in BLACKFLOW_SMALL_GIFT_POOL
        if item_id not in unavailable and item_id in items and item_id in theme["relics"]
        and items[item_id]["type"] == "RELIC" and items[item_id]["subType"] == "NONE"
        and (
            items[item_id]["unlockCondDesc"] in ("", None)
            or (unlock == 2 and item_id in BLACKFLOW_SMALL_GIFT_ENDING_RELICS)
        )
    )


def available_run_relics(
    theme, inventory, *, troop=None, grade=None, bank_cup_unlocked=False, ground_armor_unlocked=False,
    band_relics_unlocked=(), silver_seal_unlocked=False, first_floor_shop=False, unlocked=(), route_relics=False,
):
    excluded = {relic["id"] for _, relic in inventory["relic"]}
    excluded |= _event_relics(theme["gameConst"]["goldItemId"].removesuffix("_gold"))
    blackflow = grade is not None and theme["gameConst"]["goldItemId"] == "rogue_6_gold"
    if grade is not None and "difficultyUpgradeRelicGroups" in theme:
        _exclude_grade_variants(theme, grade, excluded)
    bank_relic = BLACKFLOW_BANK_CUP if blackflow and bank_cup_unlocked else None
    unlocked_armor = BLACKFLOW_GROUND_ARMOR if blackflow and ground_armor_unlocked else None
    unlocked_silver = BLACKFLOW_SILVER_SEAL if blackflow and silver_seal_unlocked else None
    unlocked_band_relics = BLACKFLOW_BAND_RELICS.values() if blackflow else ()
    unlocked = unlocked if blackflow else ()
    served = BLACKFLOW_ROUTE_RELICS if blackflow and route_relics else ()
    definitions = theme["relics"]
    return [
        (item_id, item["rarity"])
        for item_id, item in theme["items"]
        if item["type"] == "RELIC" and item["subType"] == "NONE"
        and (
            item["unlockCondDesc"] in ("", None)
            or item_id in (bank_relic, unlocked_armor, unlocked_silver) or item_id in unlocked
            or (item_id in unlocked_band_relics and item_id in band_relics_unlocked)
        )
        and "_relic_" in item_id and (item_id in served or not SPECIAL_RELIC.search(item_id))
        and (first_floor_shop or not FIRST_FLOOR_RELIC.match(item_id))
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


def _turn_life_into_shield(prop, items, buff):
    fields = {item["key"]: item for _, item in buff["blackboard"]}
    kinds = [items[fields[key]["valueStr"]]["type"] for key in ("id_a", "id_b")]
    if kinds == ["HP", "SHIELD"]:
        prop["shield"] += prop["hp"]["current"] - 1
        prop["hp"]["current"] = 1


def apply_immediate_relic(theme, prop, item_id):
    relics = theme["relics"]
    if item_id not in relics:
        return []
    items = theme["items"]
    is_band = item_id in items and items[item_id]["type"] == "BAND"
    granted_relics = []
    for _, buff in relics[item_id]["buffs"]:
        effect = buff["key"]
        if effect == "count_a_to_b":
            _turn_life_into_shield(prop, items, buff)
            continue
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
            apply_run_resource(prop, kind, count, hp_cap=not resource.startswith("rogue_1_"))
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


def opening_battle_rewards(
    player_data, theme, current, battle_type, *, levels=None, experience=None, lotus_petal=False, stage_id=None,
    resident_rewards=None, drops=(),
):
    amount, default_experience = {
        "cntBattleNormal": (4, 8),
        "cntBattleElite": (6, 12),
        "cntBattleBoss": (8, 16),
    }[battle_type]
    if resident_rewards is not None:
        default_experience, amount = resident_rewards
    game, inventory = current["game"], current["inventory"]
    held_ids = ()
    if (
        stage_id is not None and game["theme"] == "rogue_5" and game["mode"] == "NORMAL"
        and ("predefined" not in game or game["predefined"] is None)
    ):
        held_ids = tuple(item["id"] for _, item in inventory["relic"])
    if YAN_SCOPE in held_ids and stage_id == YAN_RECORDING:
        amount, default_experience = 8, 70
    if experience is None:
        experience = opening_roguelike_experience_gain(player_data, default_experience)
    else:
        experience = raised_battle_earning(theme, inventory, f"{game['theme']}_exp", experience)
    experience, gold_amount = sarkaz_lotus_battle_rewards(
        has_petal=lotus_petal, experience=experience,
        gold=raised_battle_earning(theme, inventory, theme["gameConst"]["goldItemId"], amount),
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
    options = {}
    if player_data is not None and game["theme"] == "rogue_6" and game["mode"] == "NORMAL":
        from .opening_roguelike import RUN_PROGRESS

        options = blackflow_pool_options(player_data.extra_save.save_obj.get(RUN_PROGRESS, {}))
    relics = ()
    if resident_rewards is None:
        relics = available_run_relics(theme, inventory, troop=troop, grade=grade, **options)
    if relics:
        offered = 2 + sum(
            int(fields["count"]["value"]) for fields in relic_fields(theme, inventory, "battle_extra_relic")
        )
        choices = [
            {"sub": sub, "id": item_id, "count": 1}
            for sub, (item_id, _) in enumerate(sample(relics, min(offered, len(relics))))
        ]
        groups.append({"index": 1, "items": choices, "done": False})
    for offered in drops:
        items = [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(offered)]
        groups.append({"index": len(groups), "items": items, "done": False})
    earn.update(damage=0, hp=0, shield=0, exp=experience)
    return {"earn": earn, "rewards": groups, "show": "1", "state": 0, "isPerfect": 1}
