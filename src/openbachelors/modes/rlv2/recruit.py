from re import search

from ...const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, RLV2_DATA, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...special_operator import is_special_operator
from ...util.helper import get_char_num_id
from ...util import run_random as random
from ...util.run_random import choice
from ..run_economy import economy, economy_values
from . import theme_of
from .relics import relic_fields


RECRUIT_COST = (0, 0, 0, 2, 3, 6)
UPGRADE_COST = (0, 0, 0, 1, 2, 3)
LATER_RECRUIT_COST = (0, 0, 0, 0, 2, 6)
LATER_UPGRADE_COST = (0, 0, 0, 1, 1, 3)
COST_RULES = {
    "recruit_cost": (False, "profession", "profession"),
    "upgrade_cost": (True, "profession", "profession"),
    "recruit_cost_sub_profession": (False, "sub_profession", "subProfessionId"),
    "upgrade_cost_sub_profession": (True, "sub_profession", "subProfessionId"),
}
INITIAL_TICKET_POOLS = {
    "pool_init_recruit_random_sp": "_sp",
    "pool_init_recruit_random_vip": "_vip",
}
TEMPORARY_TICKET_KINDS = ("TEMP_TICKET", "SINGLE_RAND_FREE")
ALL_DIRECT_TICKET = r"_double_\d+_vip$"
VETERAN_TICKET = r"_discount(_candle)?$"
HELD_COST_KEYS = (
    "recruit_cost", "upgrade_cost", "recruit_cost_zone", "upgrade_cost_zone", "recruit_cost_once",
    "recruit_cost_char", "upgrade_cost_char",
)
ALL_RARITIES = tuple(f"TIER_{tier}" for tier in range(1, 7))
ALL_PROFESSIONS = ("PIONEER", "WARRIOR", "TANK", "SNIPER", "CASTER", "SUPPORT", "MEDIC", "SPECIAL")
REDUCED_CANDLE_COST_GRADE = 17
REDUCED_CANDLE_COST_DELTA = -1


def base_recruit_hope(theme_id, rarity, *, upgrade):
    own = theme_of(theme_id)
    if not upgrade and own.recruit_costs:
        costs = own.recruit_costs
    elif own.later_costs:
        costs = LATER_UPGRADE_COST if upgrade else LATER_RECRUIT_COST
    else:
        costs = UPGRADE_COST if upgrade else RECRUIT_COST
    return costs[int(rarity.rpartition("_")[-1]) - 1]


def difficulty_grade(theme, game):
    return next(
        (row["equivalentGrade"] for _, row in theme["difficulties"]
         if row["modeDifficulty"] == game["mode"] and row["grade"] == game["modeGrade"]),
        0,
    )


def initial_recruit(current, ticket):
    """True for a ticket from the initial recruit group used while the initial recruit step is pending."""
    return (
        "from" in ticket and ticket["from"] == "initial"
        and any(event["type"] == "GAME_INIT_RECRUIT" for _, event in current["player"]["pending"])
    )


def difficulty_hope(theme, current, rarity, *, initial):
    grade = difficulty_grade(theme, current["game"])
    zone = current["player"]["cursor"]["zone"]
    floor = zone - 999 if zone >= 1000 else 1
    return sum(
        delta for minimum, rarities, delta, condition in theme_of(current["game"]["theme"]).hope_rules
        if grade >= minimum and rarity in rarities
        and (condition != "from_floor_4" or floor >= 4)
        and (condition != "non_initial" or not initial)
    )


def promotion_hope(game):
    """What the investigation of the run adds to the hope of a promotion."""
    if game["mode"] != "CHALLENGE":
        return 0
    rules = theme_of(game["theme"]).investigations.get(game["predefined"])
    return rules.promotion_hope if rules is not None else 0


def squad_buffs(theme, item_ids, keys, *, kinds=("BAND",)):
    items, relics = theme["items"], theme["relics"]
    for item_id in dict.fromkeys(item_ids):
        if item_id not in items or items[item_id]["type"] not in kinds or item_id not in relics:
            continue
        for index, buff in relics[item_id]["buffs"]:
            key = buff["key"]
            if key in keys:
                values = {
                    param["key"]: param["valueStr"] if param["valueStr"] is not None else param["value"]
                    for _, param in buff["blackboard"]
                }
                yield item_id, index, key, values


def squad_recruit_hope_rules(theme, inventory):
    item_ids = (item["id"] for _, item in inventory["relic"])
    rules = []
    for _, _, key, values in squad_buffs(theme, item_ids, COST_RULES):
        upgrade, selector, field = COST_RULES[key]
        rules.append((upgrade, values["rarity"].split(","), field, values[selector].split(","), int(values["delta"])))
    return rules


def cursor_zone_id(current):
    zone = str(current["player"]["cursor"]["zone"])
    zones = current["map"]["zones"] if "map" in current else {}
    return zones[zone]["id"] if zone in zones else "zone_1"


def held_recruit_hope_rules(theme, current):
    """Price rules of held non-squad collectibles in the shape of squad_recruit_hope_rules."""
    relics, items = theme["relics"], theme["items"]
    zone_id = cursor_zone_id(current)
    rules = []
    for item_id in dict.fromkeys(
        held["id"] for _, held in current["inventory"]["relic"] if "spent" not in held or not held["spent"]
    ):
        if item_id not in relics or item_id in items and items[item_id]["type"] == "BAND":
            continue
        for _, buff in relics[item_id]["buffs"]:
            key = buff["key"]
            if key not in HELD_COST_KEYS:
                continue
            values = {
                param["key"]: param["valueStr"] if param["valueStr"] is not None else param["value"]
                for _, param in buff["blackboard"]
            }
            upgrade = key.startswith("upgrade_")
            if "zone_list" in values and zone_id not in values["zone_list"].split(","):
                continue
            if key.endswith("_char"):
                rules.append((upgrade, ALL_RARITIES, "charId", values["char_id_list"].split(","), int(values["delta"])))
            elif key == "recruit_cost_once":
                rules.append((False, ALL_RARITIES, "profession", ALL_PROFESSIONS, int(values["delta"])))
            else:
                rules.append((
                    upgrade, values["rarity"].split(","), "profession", values["profession"].split(","),
                    int(values["delta"]),
                ))
    return rules


def spend_recruit_once_relics(theme, current):
    """Mark held `recruit_cost_once` collectibles as used up after the recruit they raised."""
    relics = theme["relics"]
    for slot, held in current["inventory"]["relic"]:
        if held["id"] not in relics or ("spent" in held and held["spent"]):
            continue
        if any(buff["key"] == "recruit_cost_once" for _, buff in relics[held["id"]]["buffs"]):
            mark_relic_spent(current, slot)


def mark_relic_spent(current, slot):
    inventory = current["inventory"]["relic"]
    entry = inventory[slot].copy()
    entry["spent"] = True
    inventory[slot] = entry


def initial_ticket_pools(theme, item_ids):
    """(tickets to draw from, how many) of each squad among the items which adds to the initial tickets."""
    tickets = theme["recruitTickets"]
    for item_id, _, _, values in squad_buffs(theme, item_ids, ("initial_recruit_reward",)):
        ticket_id = values["id"]
        suffix = INITIAL_TICKET_POOLS.get(ticket_id)
        if suffix:
            theme_id = item_id.split("_band_", 1)[0]
            candidates = [
                key for key, ticket in tickets if len(ticket["professionList"]) == 1
                and key == f"{theme_id}_recruit_ticket_{ticket['professionList'][0].lower()}{suffix}"
            ]
        else:
            candidates = [ticket_id] if ticket_id in tickets else []
        if candidates:
            yield candidates, int(values["count"])


def squad_initial_tickets(theme, item_ids):
    for candidates, count in initial_ticket_pools(theme, item_ids):
        for _ in range(count):
            yield choice(candidates)


def squad_shop_members(theme, item_id, destination, available_professions, temporary_available):
    tickets = theme["recruitTickets"]
    theme_id = item_id.split("_band_", 1)[0]
    if destination == "pool_recruit_temp_01":
        members = [f"{theme_id}_recruit_ticket_temp_6"] if temporary_available else []
    elif destination.removeprefix("pool_recruit_double_") in ("5", "6", "7", "8"):
        pair = next(
            (values["profession"].split(",")
             for _, _, _, values in squad_buffs(theme, (item_id,), ("limited_direct_upgrade",))),
            [],
        )
        members = [
            f"{theme_id}_recruit_ticket_{profession.lower()}" for profession in pair
            if profession.lower() in available_professions
        ]
    elif destination.startswith("pool_recruit_double_"):
        member = f"{theme_id}_recruit_ticket_{destination.removeprefix('pool_recruit_')}"
        listed = tickets[member]["professionList"].copy() if member in tickets else []
        members = [member] if any(profession.lower() in available_professions for profession in listed) else []
    else:
        members = []
    return [member for member in members if member in tickets]


def extra_shop_goods(theme, bank):
    """How many goods the unlocked ADD_SHOP_POS rewards of the bank add to a shelf."""
    return sum(
        reward["rewardType"] == "ADD_SHOP_POS"
        and reward["rewardId"] in bank["reward"] and bool(bank["reward"][reward["rewardId"]])
        for _, reward in theme["bankRewards"]
    )


def squad_shop_ticket(
    theme, inventory, candidate_count, available_professions, shelf_ids=(), *, temporary_available=True,
):
    """The ticket a squad's mapping puts into the second ticket position of a shelf, or None to keep its default."""
    if candidate_count < 1:
        return None
    item_ids = (item["id"] for _, item in inventory["relic"])
    for item_id, _, _, values in squad_buffs(theme, item_ids, ("change_shop_slot_pool",)):
        source, _, destination = values["mapping"].partition(":")
        if source != "pool_recruit_2":
            continue
        members = squad_shop_members(theme, item_id, destination, available_professions, temporary_available)
        if members:
            return choice([member for member in members if member not in shelf_ids] or members)
    return None


def squad_direct_rules(theme_id, theme, inventory):
    direct_bands = theme_of(theme_id).direct_recruit_cost_bands
    item_ids = (item["id"] for _, item in inventory["relic"])
    keys = ("direct_upgrade", "limited_direct_upgrade", "recruit_cost")
    for item_id, index, key, values in squad_buffs(theme, item_ids, keys):
        if key == "recruit_cost":
            if item_id not in direct_bands:
                continue
        elif values["pr"] != 1 or values["count"] != 99999:
            continue
        rarity = values["rarity"]
        rarities = rarity.split(",") if isinstance(rarity, str) else (f"TIER_{int(rarity)}",)
        yield f"{item_id}:{index}", rarities, values["profession"].split(","), int(values.get("limit", 0))


def stashed_ticket_origin(theme, ticket_item_id):
    if ticket_item_id.endswith("_candle") and "stashableTickets" in theme:
        for origin, ticket in theme["stashableTickets"]:
            if ticket["stashedTicketId"] == ticket_item_id:
                return origin
    return ticket_item_id


def candle_recruit_delta(current, ticket_item_id):
    """Hope change for tickets whose recruit becomes a candle holder; 0 for any other ticket."""
    return candle_recruit_hope(current, ticket_item_id)[0]


def candle_recruit_hope(current, ticket_item_id):
    """(hope change, fewest hope) of such a ticket. The login asks too, before a run is bound."""
    game = current["game"]
    theme_id = game["theme"]
    modules = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]
    if ticket_item_id is None or theme_id not in modules or "candle" not in modules[theme_id]:
        return 0, 0
    candle = modules[theme_id]["candle"]
    if candle is None or all(ticket_item_id != listed for _, listed in candle["candleTicketIdList"]):
        return 0, 0
    preset = game["predefined"] if game["mode"] == "CHALLENGE" else None
    if hope := economy_values("rlv2", theme_id, preset=preset)["recruit.candle_hope"]:
        return hope
    if game["modeGrade"] >= REDUCED_CANDLE_COST_GRADE:
        return REDUCED_CANDLE_COST_DELTA, 0
    init_buffs = const_json_loader[RLV2_DATA]["init_buff_lst"]
    if theme_id not in init_buffs:
        return 0, 0
    return sum(
        param["value"]
        for _, buff in init_buffs[theme_id] if buff["key"] == "candle_recruit_cost"
        for _, param in buff["blackboard"] if param["key"] == "delta"
    ), 0


def ticket_traits(theme, item_id):
    """(base ticket id, gives one temporary operator, every operator recruits as a direct upgrade)."""
    base = stashed_ticket_origin(theme, item_id)
    kind = theme["items"][item_id]["subType"] if item_id in theme["items"] else "NONE"
    temporary = kind in TEMPORARY_TICKET_KINDS
    return base, temporary, kind == "TEMP_TICKET" or search(ALL_DIRECT_TICKET, base) is not None


def raised_temp_rarity(theme, inventory, rarities):
    """The rarity of one more temporary recruit which the held `recruit_extra_prob` relics bring by chance, or None."""
    points = sum(fields["pa"]["value"] for fields in relic_fields(theme, inventory, "recruit_extra_prob"))
    if not points or random.random() * 100 >= points * economy("recruit.extra_temp_percent"):
        return None
    weights = {tier: weight for tier, weight in economy("recruit.extra_temp_weights").items() if tier in rarities}
    return random.choices(list(weights), list(weights.values()))[0] if weights else None


def extra_temp_rarities(theme, relic_ids):
    """Rarities of the extra temporary recruit a ticket offers, by `recruit_extra_temp_prob` of relics or by chance."""
    relics = theme["relics"]
    tiers = []
    for item_id in dict.fromkeys(relic_ids):
        if item_id not in relics:
            continue
        for _, buff in relics[item_id]["buffs"]:
            if buff["key"] != "recruit_extra_temp_prob":
                continue
            for _, param in buff["blackboard"]:
                tier = f"TIER_{int(param['value']) + 1}"
                if param["key"] == "rarity" and tier not in tiers:
                    tiers.append(tier)
    if chances := economy("recruit.temp_chance"):
        roll = random.random()
        for tier, chance in chances.items():
            roll -= chance
            if roll < 0:
                return tiers if tier in tiers else [*tiers, tier]
    return tiers


# the kinds of temporary recruits among the types of a recruit option
VISITOR_TYPES = ("FREE", "THIRD", "THIRD_LOW")


def is_obtainable(char_id):
    definition = const_json_loader[CHARACTER_TABLE][char_id]
    return "isNotObtainable" not in definition or not definition["isNotObtainable"]


def _recruit_presets():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["constant"]["predefinedChars"]


def may_visit(char_id):
    """Whether an operator can come as a temporary recruit: the ones the table marks, and the 精英干员."""
    presets = _recruit_presets()
    marked = presets[char_id]["canBeFree"] if char_id in presets else is_obtainable(char_id)
    return marked or char_id in economy("recruit.elite_operators")


def visitor_type(char_id):
    """The kind the client shows a temporary recruit as: FREE, THIRD for 精英干员, THIRD_LOW for 预备干员."""
    presets = _recruit_presets()
    return presets[char_id]["recruitType"] if char_id in presets else "FREE"


def owned_local_operators(roster, professions):
    """The custom operators in play which the player owns; the roster template does not hold them."""
    characters = const_json_loader[CHARACTER_TABLE]
    owned = {char["charId"] for _, char in roster}
    return [
        char_id for char_id in const_json_loader.local_operator
        if char_id in owned and characters[char_id]["profession"] in professions
    ]


def char_form_professions(char_id, source):
    """Profession of each form a roster entry offers; a single-form operator uses the key None."""
    definition = const_json_loader[CHARACTER_TABLE][char_id]
    patches = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    if "tmpl" not in source:
        return {None: definition["profession"]}
    return {
        form: patches[form]["profession"] if form in patches else definition["profession"]
        for form in source["tmpl"].copy()
    }


def squad_random_direct_rules(theme, inventory):
    item_ids = (item["id"] for _, item in inventory["relic"])
    for item_id, index, _, values in squad_buffs(theme, item_ids, ("direct_upgrade",), kinds=("BAND", "RELIC")):
        if values["pr"] == 1 and values["count"] == 99999:
            continue
        rarity = values["rarity"]
        rarities = rarity.split(",") if isinstance(rarity, str) else (f"TIER_{int(rarity)}",)
        yield f"{item_id}:{index}", rarities, values["profession"].split(","), int(values["count"]), float(values["pr"])


def veteran_ticket_rules(ticket):
    """The rules a 资深招募券 brings by itself, in the form of squad_random_direct_rules."""
    if search(VETERAN_TICKET, ticket["id"]) is None:
        return []
    professions = ticket["professionList"].copy()
    return [
        (f"{ticket['id']}:{rarity}", (rarity,), professions, count, 1)
        for rarity, count in economy("recruit.veteran_direct").items()
    ]


def roll_squad_random_direct(rules, candidates, rng=None):
    """Char IDs promoted by one ticket opening; candidates are (char_id, rarity, professions)."""
    rng = rng or random
    picked, promoted = set(), set()
    for _, rarities, professions, count, chance in rules:
        pool = [
            candidate for candidate in candidates
            if candidate[1] in rarities and candidate[0] not in picked and not set(candidate[2]).isdisjoint(professions)
        ]
        if not pool:
            continue
        chosen = rng.sample(pool, min(count, len(pool)))
        picked.update(candidate[0] for candidate in chosen)
        if rng.random() < chance:
            promoted.update(candidate[0] for candidate in chosen)
    return promoted


def quote_recruits(theme, current, options, ticket_item_id=None, *, initial=False):
    """Quote each option in place. `initial` marks a ticket from the initial recruit step, see initial_recruit."""
    rules = [*squad_recruit_hope_rules(theme, current["inventory"]), *held_recruit_hope_rules(theme, current)]
    theme_id = current["game"]["theme"]
    characters = const_json_loader[CHARACTER_TABLE]
    forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    floor_hope = theme_of(theme_id).floor_hope
    candle_delta, least = candle_recruit_hope(current, ticket_item_id)
    free = ticket_item_id is not None and ticket_item_id in theme["upgradeTickets"]
    for option in options:
        if free or option.get("isFree", False):
            option["population"] = 0
            continue
        base_operator = characters[option["charId"]]
        form = option.get("currentTmpl")
        operator = forms[form] if form in forms else base_operator
        rarity = base_operator["rarity"]
        upgrade = option["isUpgrade"]
        cost = base_recruit_hope(theme_id, rarity, upgrade=upgrade)
        cost += sum(
            delta for promotion, rarities, field, values, delta in rules
            if promotion == upgrade and rarity in rarities
            and (option["charId"] if field == "charId" else operator[field]) in values
        )
        if floor_hope is not None:
            cost += floor_hope(current, rarity, upgrade)
        if upgrade:
            cost += promotion_hope(current["game"])
        else:
            cost += difficulty_hope(theme, current, rarity, initial=initial)
        option["population"] = max(least, cost + candle_delta)
    return options


def recruit_char_buffs(theme, current, ticket_item_id, *, upgrade):
    """Char buff IDs a recruit gains, and the held relic slot used up by a next-recruit buff."""
    relics = theme["relics"]
    buffs = []
    if upgrade and ticket_item_id.endswith("_from_relic"):
        granted = next((
            relic_id for relic_id, relic in relics for _, buff in relic["buffs"]
            if buff["key"] == "immediate_reward"
            and any(param["key"] == "id" and param["valueStr"] == ticket_item_id for _, param in buff["blackboard"])
        ), None)
        buffs += [
            buff_id for buff_id, data in theme["charBuffData"]
            if data["buffType"] == "FROM_RELIC" and granted is not None
            and granted in (data["relatedItemId"], data["iconId"])
        ]
    for slot, held in current["inventory"]["relic"]:
        if held["id"] not in relics or "spent" in held and held["spent"]:
            continue
        for _, buff in relics[held["id"]]["buffs"]:
            if buff["key"] == "next_recruit_upgrade_char_buff":
                buffs += [param["valueStr"] for _, param in buff["blackboard"] if param["key"] == "char_buff"]
                return buffs, slot
    return buffs, None


def troop_promotions(theme, current, roster, template_roster, ticket_def, *, own_special):
    """Promotion options for recruited slots; temporary and squad-granted slots promote to the template.

    own_special: a special operator of the squad promotes to the player's own copy.
    """
    characters = const_json_loader[CHARACTER_TABLE]
    forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    rarities = ticket_def["rarityList"].copy()
    professions = ticket_def["professionList"].copy()
    away = current["troop"]["expedition"].copy()
    item_ids = [item["id"] for _, item in current["inventory"]["relic"]]
    granted = {
        char_id for _, _, _, values in squad_buffs(theme, item_ids, ("immediate_recruit",), kinds=("BAND", "RELIC"))
        for char_id in values["char_list"].split(",") if not (own_special and is_special_operator(char_id))
    }
    promotions = []
    for inst_id, owned in current["troop"]["chars"]:
        slot = owned.copy()
        char_id = slot["charId"]
        definition = characters[char_id]
        if (
            slot["type"] == "MONTHLY" or not slot["upgradeLimited"] or inst_id in away
            or definition["rarity"] not in rarities or len(definition["phases"]) < 3
        ):
            continue
        num_id = str(get_char_num_id(char_id))
        if num_id in roster and slot["type"] != "ASSIST" and not (slot.get("isFree") or char_id in granted):
            source = roster[num_id].copy()
        elif num_id in template_roster:
            source = template_roster[num_id].copy()
        else:
            continue
        if source["evolvePhase"] <= slot["evolvePhase"]:
            continue
        unlocked = list(source["tmpl"]) if "tmpl" in source else [char_id]
        if not any(
            (forms[form]["profession"] if form in forms else definition["profession"]) in professions
            for form in unlocked
        ):
            continue
        if "currentTmpl" in slot:
            source["currentTmpl"] = slot["currentTmpl"]
        for key in ("isFree", "isAddition"):
            source.pop(key, None)
        source.update(
            troopInstId=inst_id, type=slot["type"], upgradeLimited=False, upgradePhase=1,
            isUpgrade=True, isCure=False, population=0, charBuff=list(slot["charBuff"]),
        )
        promotions.append(source)
    return promotions


def troop_promotion_slot(current, selection):
    """The recruited slot a promotion option still applies to, else None."""
    if not selection["isUpgrade"]:
        return None
    troop = current["troop"]
    inst_id = selection["troopInstId"]
    if inst_id not in troop["chars"] or inst_id in troop["expedition"].copy():
        return None
    owned = troop["chars"][inst_id]
    if (
        owned["type"] != "MONTHLY" and owned["type"] == selection["type"]
        and owned["charId"] == selection["charId"] and owned["upgradeLimited"]
    ):
        return inst_id
    return None


def refresh_recruit_quotes(player_data):
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return
    current = rogue["current"]
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    theme_id = current["game"]["theme"]
    if theme_id not in details:
        return
    for _, ticket in current["inventory"]["recruit"]:
        if ticket["state"] == 1:
            options = ticket["list"].copy()
            previous = [(option["population"], option["type"]) for option in options]
            quote_recruits(
                details[theme_id], current, options, ticket["id"],
                initial=initial_recruit(current, ticket),
            )
            for option in options:
                if option["type"] == "NORMAL" and "isFree" in option and option["isFree"]:
                    option["type"] = "FREE"
            if previous != [(option["population"], option["type"]) for option in options]:
                ticket["list"] = options
