"""rogue_2 水月与深蓝之树: 回响, 启示 and 排异反应 on the archive and the settlement page, and its 结局档案.

PRTS: 符号认知空间 takes every one which appeared, but not the "+" forms of 深入调查.
"""
from ..base import ArchivePage, EndbookChapter
from ..battle_report import escaped, unit_deaths
from ..endbook import at_most
from .mutation import EVOLUTION


STONE, STONES = "trap_027_stone", 3


def _mutations_held(current):
    return list(dict.fromkeys(
        buff for char in current["troop"]["chars"].values() for buff in char.get("charBuff", ())
        if "_mutation_" in buff and buff != EVOLUTION
    ))


def _virtues_held(current):
    return [row if isinstance(row, str) else row["buffId"] for row in current["buff"]["squadBuff"]]


def _buffs_met(current, run):
    met = {variation for zone in current["map"]["zones"].values() for variation in zone.get("variation", ())}
    met.update(_mutations_held(current), _virtues_held(current))
    return met.union(*(fact["buffIds"] for fact in run.get("facts", ()) if fact["kind"] == "buff_gain"))


ARCHIVE = (ArchivePage(page="buff", met=_buffs_met),)
ENDING_LISTS = {
    "charBuff": lambda current, run: _mutations_held(current),
    "squadBuff": lambda current, run: _virtues_held(current),
}
ENDBOOK = {
    "endbook_rogue_2_1_3": EndbookChapter(battle=at_most("fell", 0)),
    "endbook_rogue_2_2_3": EndbookChapter(
        battle=lambda battle: battle.tells("charStats") and unit_deaths(battle.stats, STONE) < STONES,
    ),
    "endbook_rogue_2_3_3": EndbookChapter(battle=at_most("withdraw", 0)),
    "endbook_rogue_2_4_3": EndbookChapter(battle=lambda battle: battle.tells("enemyStats") and not escaped(battle.stats)),
}
