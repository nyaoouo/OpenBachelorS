"""rogue_2 水月与深蓝之树: 排异反应, the charBuff rows of type MUTATION."""
from ....util.run_random import Random, sample
from ..game import record_roguelike_fact
from .challenge import DEEP_REJECTION
from .san_check import WATER_RULES


EVOLUTION = "rogue_2_mutation_19"
IMMEDIATE = "immediate_mutation"
ON_FLOOR = "zone_into_mutation"
# (lowest difficulty, numbers of the kinds of which a run takes one)
MUTATION_KINDS = ((17, range(13, 19)), (16, range(9, 13)), (0, range(1, 5)))


def note_buff(route, buff_id):
    """Keep a 排异反应 or 启示 which appeared, for the archive."""
    record_roguelike_fact(route.player_data, "buff_gain", buffIds=[buff_id])


def draw_run_kind(preset, game, seed):
    """The one kind of 排异反应 of a new run."""
    if preset in DEEP_REJECTION:
        return DEEP_REJECTION[preset]
    grade = game["modeGrade"] if game["mode"] == "NORMAL" else 0
    numbers = next(numbers for lowest, numbers in MUTATION_KINDS if grade >= lowest)
    return f"rogue_2_mutation_{Random(f'{seed}:mutation').choice(numbers)}"


def run_kind(progress, preset):
    """The kind this run gives; None in an older run, which keeps to the kind it already has."""
    if WATER_RULES in progress:
        return progress[WATER_RULES]["mutation"]
    return DEEP_REJECTION.get(preset)


def water_mutation(current, count, *, mutation_id=None):
    eligible, existing = [], []
    for inst, char in current["troop"]["chars"]:
        buffs = char["charBuff"].copy() if "charBuff" in char else []
        mutations = [buff for buff in buffs if "_mutation_" in buff]
        if mutations:
            existing.extend(buff for buff in mutations if buff != EVOLUTION)
        else:
            eligible.append(inst)
    mutation = mutation_id or (existing[0] if existing else "rogue_2_mutation_1")
    return {"id": mutation, "chars": sample(eligible, min(count, len(eligible)))}


def apply_water_mutation(route, current, mutation):
    chars = current["troop"]["chars"]
    mutation_id = mutation["id"]
    affected = [inst for inst in dict.fromkeys(mutation["chars"].copy()) if inst in chars]
    if affected:
        note_buff(route, mutation_id)
    for inst in affected:
        char = chars[inst]
        buffs = char["charBuff"].copy() if "charBuff" in char else []
        if mutation_id not in buffs:
            char["charBuff"] = [*buffs, mutation_id]


def affected_chars(current):
    """The operators with a kind of 排异反应 which has not evolved."""
    return [
        inst for inst, char in current["troop"]["chars"]
        if "charBuff" in char and any("_mutation_" in buff and buff != EVOLUTION for _, buff in char["charBuff"])
    ]


def suppress(current, inst_id):
    """Take the 排异反应 from an operator."""
    char = current["troop"]["chars"][inst_id]
    char["charBuff"] = [buff for buff in char["charBuff"].copy() if "_mutation_" not in buff]


def evolve(current, inst_ids):
    """Replace the kind of each of these operators by 进化."""
    for inst in inst_ids:
        char = current["troop"]["chars"][inst]
        kept = [buff for buff in char["charBuff"].copy() if "_mutation_" not in buff]
        char["charBuff"] = [*kept, EVOLUTION]
