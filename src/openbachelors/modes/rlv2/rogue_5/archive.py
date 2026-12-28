"""rogue_5 岁的界园志异: 通宝 on the archive and the settlement page, and its 结局档案."""
from collections import Counter

from ..archive import archive_page
from ..base import ArchivePage, EndbookChapter
from ..endbook import at_most
from .wrath_buffs import PROFESSIONS_DRAWN


# 望向阴影
_SHADE_CHOICE = "choice_ro5_end4_1"


def _coins_gained(current, run):
    """{coin: how often the box took it}: the client shows those which are not in the box any more as lost."""
    lost = [
        fact["lostId"] for fact in run.get("facts", ())
        if fact["kind"] in ("copper_change", "copper_exchange") and "lostId" in fact
    ]
    bag = current["module"]["copper"]["bag"].values() if "copper" in current["module"] else ()
    return dict(Counter([*lost, *(coin["id"] for coin in bag)]))


def _coins_met(current, run):
    # A new 品相 takes the place of the coin which had none or another one.
    gilded = [fact for fact in run.get("facts", ()) if fact["kind"] == "copper_gild"]
    return {
        *_coins_gained(current, run), *(fact["coinId"] for fact in gilded),
        *(fact["plainId"] for fact in gilded if "plainId" in fact),
    }


def _coins_listed(detail):
    """The page groups the forms of a coin and reads 品相 from them too."""
    return {coin for row in archive_page(detail, "copper").values() for coin in row["coppersInGroup"]}


def _wraths_met(current, run):
    held = current["module"].get("wrath", {}).get("wraths", ())
    seen = {*held, *(fact["cost"] for fact in run.get("facts", ()) if fact["kind"] == "wrath_pacify")}
    return {item.rpartition("_")[0] if item in PROFESSIONS_DRAWN else item for item in seen}


def _looked_into_shade(current, run):
    return any(
        fact["kind"] == "choice_resolve" and fact["choiceId"] == _SHADE_CHOICE for fact in run.get("facts", ())
    )


ARCHIVE = (
    ArchivePage(page="copper", met=_coins_met, listed=_coins_listed),
    ArchivePage(page="wrath", met=_wraths_met),
)
ENDING_LISTS = {"copperCounter": _coins_gained}
ENDBOOK = {
    "endbook_rogue_5_1_3": EndbookChapter(battle=at_most("dylbhm_switch_yinyang", 8)),
    "endbook_rogue_5_2_3": EndbookChapter(battle=lambda battle: battle.events("dyshhj_cast_bombard") >= 5),
    "endbook_rogue_5_3_3": EndbookChapter(battle=at_most("sieged_kill_char", 20)),
    "endbook_rogue_5_4_3": EndbookChapter(battle=at_most("return_to_dust", 20)),
    "endbook_rogue_5_5_3": EndbookChapter(run=_looked_into_shade),
}
