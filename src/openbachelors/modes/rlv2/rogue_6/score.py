"""rogue_6 沉沦者的黑流树海: what the score leaves out (PRTS 黑流树海, 源流堆栈)."""
from collections import Counter
from itertools import takewhile

from ..expedition import HIRED_TYPE
from ..game import roguelike_theme
from ..recruit import squad_buffs


# 混沌源阶理论 takes the place of a node and is no 领袖战斗 of the score.
UNSCORED_BOSS_STAGE = "ro6_b_5"


def _initial_recruits(record, facts):
    """Operators of the tickets used before the first floor and those whom the squad brings."""
    initial = Counter(
        fact["charId"] for fact in takewhile(lambda fact: fact["kind"] != "floor_enter", facts)
        if fact["kind"] == "recruit" and not fact["isUpgrade"]
    )
    for *_, values in squad_buffs(roguelike_theme("rogue_6"), record["relicList"], ("immediate_recruit",)):
        initial.update(values["char_list"].split(","))
    return initial


def score_counts(record, progress):
    """Bosses without 混沌源阶理论, recruits without the initial ones and the hired operators."""
    facts = progress.get("facts", ())
    troop = Counter(char["charId"] for char in record["troopChars"] if char["type"] != HIRED_TYPE)
    unscored = sum(
        fact["kind"] == "battle_finish" and fact["stageId"] == UNSCORED_BOSS_STAGE for fact in facts
    )
    return {
        "cntBattleBoss": record["cntBattleBoss"] - unscored,
        "cntRecruitChar": (troop - _initial_recruits(record, facts)).total(),
    }
