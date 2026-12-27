"""rogue_4 萨卡兹的无终奇语: 思绪 on the archive and the settlement page, and its 结局档案."""
from ..base import ArchivePage, EndbookChapter
from ..battle_report import skill_uses
from ..endbook import at_most


# 特蕾西娅，黑冠圣贤, whose only skill is 意志震荡
_THERESA = "trap_762_skztxy"
# 奎隆，摩诃萨埵权化
_QUI_LON = "enemy_2089_skzjkl"
# 终结的实相
_TRUTH = "rogue_4_relic_final_10"


def _fragments_gained(current, run):
    # A used one stays in the bag.
    module = current["module"]
    return [piece["id"] for piece in module["fragment"]["fragments"].values()] if "fragment" in module else []


ARCHIVE = (ArchivePage(page="fragment", met=_fragments_gained),)
ENDING_LISTS = {"fragmentList": _fragments_gained}
ENDBOOK = {
    # The event is logged by each 黑棺 which appears.
    "endbook_rogue_4_1_3": EndbookChapter(battle=lambda battle: battle.events("rogue_skzhg_appear") >= 20),
    "endbook_rogue_4_2_3": EndbookChapter(
        battle=lambda battle: battle.tells("skillTrigStats") and skill_uses(battle.stats, _THERESA) <= 5,
    ),
    "endbook_rogue_4_3_3": EndbookChapter(battle=at_most("enemy_skzdd_withdraw_mark", 0)),
    "endbook_rogue_4_4_3": EndbookChapter(battle=lambda battle: battle.entered_goal(_QUI_LON)),
    "endbook_rogue_4_5_3": EndbookChapter(
        run=lambda current, run: any(relic["id"] == _TRUTH for relic in current["inventory"]["relic"].values()),
    ),
}
