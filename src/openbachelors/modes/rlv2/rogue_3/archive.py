"""rogue_3 探索者的银凇止境: 密文板, 坍缩范式 and 调查装备 on the archive and the settlement page, and its 结局档案."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..base import ArchivePage, EndbookChapter
from ..endbook import at_most
from ..route import theme_module
from .rules import THEME


# 哈兰杜汗 and 路加萨尔古斯
_KINGS = ("enemy_2057_smkght", "enemy_2058_smlion")


def _totems_gained(current, run):
    # A used one stays in the bag.
    return [piece["id"] for piece in current["module"]["totem"]["totemPiece"]] if "totem" in current["module"] else []


def _totems_met(current, run):
    yield from _totems_gained(current, run)
    if "totem" in current["module"]:
        for piece in current["module"]["totem"]["totemPiece"]:
            if piece.get("affix"):
                yield piece["affix"]
    # 延续 loses its affix on first use. The ending list itself contains only base tablet ids.
    for fact in run.get("facts", ()):
        if fact["kind"] == "totem_use":
            yield from fact.get("affixIds", ())


def _paradigms():
    return theme_module(THEME, "chaos")["chaosDatas"]


def _paradigms_met(current, run):
    met = set(current["module"]["chaos"]["chaosList"]) if "chaos" in current["module"] else set()
    for fact in run.get("facts", ()):
        if fact["kind"] == "chaos_gain" or fact["kind"] == "chaos_change" and fact["gained"]:
            met.update(fact.get("paradigms", ()))
    # A deepened one was met before it deepened.
    return met | {earlier for item_id in met if (earlier := _paradigms()[item_id]["prevChaosId"])}


def _tools_held(current, run):
    return [tool["id"] for tool in current["inventory"]["exploreTool"].values()]


def _totem_place(item_id):
    rows = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][THEME]["archiveComp"]["totem"]["totem"]
    return "collect", "totem", "affix" if rows[item_id]["type"] == "AFFIX" else "totem"


def _tools_listed(detail):
    return [tool_id for tool_id, _ in detail["exploreTools"]]


ARCHIVE = (
    ArchivePage(page="totem", met=_totems_met, place=_totem_place, parts=("totem", "affix")),
    # The page names the first form only and reads the deepened one beside it.
    ArchivePage(page="chaos", met=_paradigms_met, listed=lambda _: [item_id for item_id, _ in _paradigms()]),
    ArchivePage(
        page="relic", met=_tools_held, listed=_tools_listed,
        place=lambda _: ("challenge", "collect", "exploreTool"),
    ),
)
ENDING_LISTS = {"totemList": _totems_gained, "exploreToolList": _tools_held}
ENDBOOK = {
    "endbook_rogue_3_1_4": EndbookChapter(battle=at_most("alive_cnt", 0)),
    "endbook_rogue_3_2_4": EndbookChapter(battle=lambda battle: battle.facts.get("perfect") is True),
    "endbook_rogue_3_3_4": EndbookChapter(battle=at_most("tile_pollution_finish", 0)),
    "endbook_rogue_3_4_4": EndbookChapter(battle=lambda battle: any(map(battle.entered_goal, _KINGS))),
}
