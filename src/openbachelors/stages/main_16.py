"""main_16 反常光谱: exceptions of chapter 16, the key items of 16-12 and 16-16."""
from ..util.battle_facts import exits, positive_number
from .base import KeyItem


# 16-17's level data predefines 7 阻道岩壁 (trap_272_nomstn).
_WALL_COUNT = 7


def _miners_evacuated(battle):
    # 〔本地近似〕 sampled (NS-K1): finish-1033 has the exit rows and the key, finish-2611 has neither.
    reached = battle.extra().get("SIMPLE,enemy_3010_mcreep,reach_exit")
    return exits(battle, "enemy_3010_mcreep") > 0 or positive_number(reached)


def _walls_demolished(battle):
    return battle.chars[("trap_272_nomstn", "DEAD")] >= _WALL_COUNT


# CONDITION_DROP key items with a battle source (官方公告, W11, W12, W14; rules from NS-K1 and NS-K2).
ENTRIES = (
    KeyItem(id="main16_spitem_1", earned=_miners_evacuated),
    KeyItem(id="main16_spitem_2", earned=_walls_demolished),
)
