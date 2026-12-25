"""rogue_2 水月与深蓝之树: 进化, from 养育者基因种 and the 改良基因 which battles drop."""
from ....util.run_random import Random
from ..extra_drop import KEY as EXTRA_DROP
from ..game import RUN_PROGRESS, opening_roguelike_theme
from .difficulty import floor_gifts
from .mutation import EVOLUTION, affected_chars, evolve
from .san_check import WATER_RULES


# ruleDesc of 难度 16: the run holds 养育者基因种.
GENE_SEED = "rogue_2_relic_fight_159"
GENE_SEED_GRADE = 16
# 改良基因 cures one operator, 改良基因组 all of them.
PILL, BIG_PILL = "PILL", "BIGPILL"


def grant_gene_seed(route):
    current = route.player_data["rlv2"]["current"]
    game = current["game"]
    if game["mode"] == "NORMAL" and game["modeGrade"] >= GENE_SEED_GRADE:
        route.add_run_relic(GENE_SEED)


def pill_rows(route, current):
    """The battle_extra_drop rows of the floor's feature relic; none without an operator to cure."""
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    if WATER_RULES not in progress or not affected_chars(current):
        return []
    relics = opening_roguelike_theme(route.theme_id)["relics"]
    return [
        {row["key"]: row for _, row in buff["blackboard"]}
        for gift in floor_gifts(route, current) if gift in relics
        for _, buff in relics[gift]["buffs"] if buff["key"] == EXTRA_DROP
    ]


def take_pill(route, current, kind):
    """A claimed pill: the operators it cures evolve."""
    affected = affected_chars(current)
    if not affected:
        return
    if kind == PILL:
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone = current["player"]["cursor"]["zone"]
        place = f"{progress['map_seed']}:pill-take:{zone}:{route.get_current_node()['index']}"
        affected = [Random(place).choice(affected)]
    evolve(current, affected)
    route.response.setdefault("pushMessage", []).append(
        {"path": "rlv2GotCharBuff", "payload": {"buffId": EVOLUTION, "charList": affected}}
    )
