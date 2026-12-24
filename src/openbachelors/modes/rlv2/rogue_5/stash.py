STASH_NODE = 524288
STASH_NODE_POSITION = (1, 3)
STASH_FLOOR = 2
STASH_SCENE = "scene_ro5_camp1_enter"
STASH_USE_CHOICE = "choice_ro5_camp1_1"
STASH_LEAVE_CHOICE = "choice_ro5_camp1_4"
STASH_HEAL = 2
STASH_STATE = "yanStash"
STASH_KEY = "stashRecruit"
STASH_LIMIT_KEY = "stashRecruitLimit"
LIMIT_ITEM_TYPE = "STASH_RECRUIT_LIMIT"
REMIX_BAND = "rogue_5_band_23"
REMIX_BAND_LIMIT = 2
OUTER_LIMIT_BUFFS = ("rogue_5_outbuff_28", "rogue_5_outbuff_58")
TALENT_MODES = ("NORMAL", "EASY", "MONTH_TEAM")


def _limit_gain(items, buffs):
    for buff in buffs:
        if buff["key"] != "immediate_reward":
            continue
        fields = {field["key"]: field for field in buff["blackboard"]}
        if "id" not in fields or "count" not in fields:
            continue
        item_id = fields["id"]["valueStr"]
        if item_id in items and items[item_id]["type"] == LIMIT_ITEM_TYPE:
            yield int(fields["count"]["value"])


def yan_stash_limit(theme, relic_ids, run_buffs, unlocked_ids, bonus=0):
    """Stash capacity from relics, run buffs, talents and event bonuses, clamped to the game constants."""
    items, relics = theme["items"], theme["relics"]
    total = sum(_limit_gain(items, run_buffs))
    for relic_id in relic_ids:
        if relic_id == REMIX_BAND:
            total += REMIX_BAND_LIMIT
        elif relic_id in relics:
            total += sum(_limit_gain(items, relics[relic_id]["buffs"].copy()))
    total += sum(talent in unlocked_ids for talent in OUTER_LIMIT_BUFFS) + bonus
    constants = theme["gameConst"]
    return max(constants["recruitStashMinNum"], min(constants["recruitStashMaxNum"], total))


def yan_stash_talents_apply(game):
    return game["mode"] in TALENT_MODES and not game["predefined"]


def yan_stash_entry(theme, ticket):
    """The stash id for a ticket that may be stored, else None."""
    if "stashableTickets" not in theme or ticket["id"] not in theme["stashableTickets"]:
        return None
    return theme["stashableTickets"][ticket["id"]]["stashedTicketId"]


def yan_stash_use_event(count, cost_delta):
    return {
        "index": "e_8", "type": "USE_STASHED_TICKET",
        "content": {"useStashedTicket": {"count": count, "recruitCostAdd": cost_delta}},
    }


STASH_NODE_NAME = "STASHED_RECRUIT"
NODE_HOPE_TALENT = "rogue_5_outbuff_54"
STASH_TALENTS = frozenset((*OUTER_LIMIT_BUFFS, NODE_HOPE_TALENT))
POPULATION_TYPE = "POPULATION"
TICKET_PREFIX = "rogue_5_recruit_ticket_"
PROFESSIONS = ("pioneer", "warrior", "tank", "sniper", "caster", "support", "medic", "special")
POOL_TICKETS = {
    "pool_recruit_1": PROFESSIONS,
    "pool_recruit_spband": tuple(f"{profession}_sp" for profession in PROFESSIONS),
    "pool_recruit_band_23_2": ("double_1", "double_2", "double_3", "double_4", "quad_melee", "quad_ranged"),
}


def yan_floor_stash_grants(theme, rules, room, rng):
    """Stash ids granted on entering a new floor: each rule is (pool id, count), capped by the free slots."""
    stashable = theme["stashableTickets"]
    granted = []
    for pool_id, count in rules:
        pool = [
            stashable[f"{TICKET_PREFIX}{suffix}"]["stashedTicketId"]
            for suffix in POOL_TICKETS.get(pool_id, ())
        ]
        for _ in range(count):
            if len(granted) < room and pool:
                granted.append(rng.choice(pool))
    return granted


def yan_stash_node_hope(theme, rules, unlocked_ids):
    """Hope gained once on entering a stash node, from squad rules (field dicts) and the outbuff_54 talent."""
    items = theme["items"]
    gain = sum(
        int(fields["count"]["value"]) for fields in rules
        if "node" in fields and fields["node"]["valueStr"] == STASH_NODE_NAME
        and items[fields["id"]["valueStr"]]["type"] == POPULATION_TYPE
    )
    return gain + (NODE_HOPE_TALENT in unlocked_ids)
