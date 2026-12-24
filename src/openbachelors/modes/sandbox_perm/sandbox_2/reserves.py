from ....util.helper import get_char_num_id
from ...rlv2.recruit import opening_obtainable


# Values of the client's SandboxV3SquadCharType.
CHAR_OWNED, CHAR_TEMPORARY, CHAR_RESERVE, CHAR_ASSIST, CHAR_LEADER = 0, 2, 3, 4, 6
# V079 uses these five skill-less operators in the V2 tutorial roster.
RESERVE_CHAR_IDS = (
    "char_507_rsnipe",
    "char_506_rmedic",
    "char_505_rcast",
    "char_504_rguard",
    "char_514_rdfend",
)


def reserve_recruits(level, initial_recruit_num, squad_max, excluded_char_ids, rng):
    excluded = set(excluded_char_ids)
    available = [char_id for char_id in RESERVE_CHAR_IDS if char_id not in excluded]
    count = min(level, len(available), max(0, squad_max - 1))
    selected = tuple(rng.sample(available, count)) if count else ()
    return selected, min(initial_recruit_num, squad_max - len(selected))


def reserve_operator(char_id, instance_id):
    slot = {"charInstId": instance_id, "skillIndex": -1, "currentEquip": None}
    char = {
        "instId": instance_id,
        "charId": char_id,
        "favorPoint": 200,
        "potentialRank": 0,
        "mainSkillLvl": 0,
        "skin": f"{char_id}#1",
        "level": 55,
        "exp": 0,
        "evolvePhase": 1,
        "defaultSkillIndex": -1,
        "gainTime": 0,
        "skills": [],
        "voiceLan": "NONE",
        "currentEquip": None,
        "equip": {},
        "starMark": 0,
        "charType": CHAR_RESERVE,
    }
    return slot, char


def shared_roster():
    """The operators that support units come from, by character ID."""
    from ....util.player_data import player_data_template

    return {char["charId"]: char for _, char in player_data_template["troop"]["chars"]}


def guest_operator(char_id, instance_id, selection, char_type):
    """Slot and operator of a support unit or temporary recruit, as the client selected it."""
    form = selection.get("currentTmpl")
    # An operator with several forms keeps skill and module per form.
    chosen = (selection.get("tmpl") or {}).get(form) or selection
    loadout = {"skillIndex": chosen.get("skillIndex", 0), "currentEquip": chosen.get("currentEquip")}
    slot = {"charInstId": instance_id, **loadout}
    if form:
        slot.update(currentTmpl=form, tmpl={form: loadout})
    return slot, {**shared_roster()[char_id].copy(), "instId": instance_id, "charType": char_type}


def draw_temporary(rate, excluded_char_ids, rng):
    """Now and then an operator that the player does not own."""
    if rng.random() >= rate:
        return None
    pool = [
        char_id for char_id in shared_roster()
        if char_id not in excluded_char_ids and opening_obtainable(char_id)
    ]
    return rng.choice(pool) if pool else None


def temporary_offer(char_id):
    return {**shared_roster()[char_id].copy(), "instId": get_char_num_id(char_id), "charType": CHAR_TEMPORARY}
