"""结局档案: the chapters which the clears of an ending open, by the `unlockDesc` of the official table.

PRTS: "需要触发某个故事" is the first clear. What the texts ask of a run or of its last battle are rows of the season.
"""
from dataclasses import dataclass
from re import compile as pattern

from ...resource.stock_base import log_unsupported
from ...user.guide import mapping_items
from ...util.faketime import faketime
from . import theme_of
from .archive import archive_page
from .battle_report import enemy_totals, report_stats


SHOWN = 1
FIRST = pattern(r"需要(触发|获得)某个")
CLEARS = pattern(r"见证(\d+)次“")
# PRTS: that ending was cleared earlier; for the ending itself: cleared once more.
AFTER = pattern(r"通过结局(.+)的情况下通过结局")


@dataclass(frozen=True)
class WonBattle:
    """The won battle of an ending as its report tells it."""

    # {} when the report cannot be read
    stats: dict
    # the battle_finish record
    facts: dict

    def tells(self, field):
        """Whether the report holds this part, so that a count of zero means none."""
        return isinstance(self.stats.get(field), (dict, list))

    def events(self, name):
        """How often an event `SIMPLE,<unit>,<name>` was logged."""
        logged = self.stats.get("extraBattleInfo") or {}
        return sum(count for key, count in logged.items() if key.endswith(f",{name}") and type(count) is int)

    def entered_goal(self, enemy_id):
        return enemy_id in enemy_totals(self.stats, "REACH_EXIT", "DEADLIKE_REACH_EXIT", 2, 4)


def at_most(name, count):
    """A chapter condition: the readable report logged this event so often or less."""
    return lambda battle: battle.tells("extraBattleInfo") and battle.events(name) <= count


def _chapters(detail):
    """(ending id, row of the chapter) of every chapter of the season."""
    for book in archive_page(detail, "endbook").values():
        for chapter in book["clientEndbookItemDatas"]:
            yield book["endingId"], chapter


def _enrolled(detail, enroll_id):
    enrolls = detail["enrolls"]
    return not enroll_id or enroll_id in enrolls and enrolls[enroll_id]["enrollTime"] <= int(faketime())


def _open(progress, chapter_id):
    collect = progress["collect"]
    if "endBook" not in collect:
        collect["endBook"] = {}
    entries = collect["endBook"]
    if chapter_id not in entries or entries[chapter_id]["state"] < SHOWN:
        entries[chapter_id] = {"state": SHOWN, "progress": None}


def _clears(progress):
    """{ending id: clears} on every difficulty."""
    totals = {}
    for _, endings in mapping_items(progress["record"]["endingCnt"]):
        for ending, count in mapping_items(endings):
            totals[ending] = totals.get(ending, 0) + count
    return totals


def finished_endbook(detail):
    """(clears which each ending needs, the open entry of every released chapter)."""
    needed, chapters = dict.fromkeys((ending for ending, _ in detail["endings"]), 1), {}
    for ending, chapter in _chapters(detail):
        if not _enrolled(detail, chapter["enrollId"]):
            continue
        chapters[chapter["endBookId"]] = {"state": SHOWN, "progress": None}
        text = chapter["unlockDesc"]
        if count := CLEARS.match(text):
            needed[ending] = max(needed[ending], int(count[1]))
        elif (after := AFTER.match(text)) and after[1] == detail["endings"][ending]["name"]:
            needed[ending] = max(needed[ending], 2)
    return needed, chapters


def refresh_endbooks(theme_id, detail, progress):
    """Open the chapters which ask for clears of their ending only; also for clears of an older save."""
    clears, own = _clears(progress), theme_of(theme_id).endbook
    for ending, chapter in _chapters(detail):
        text = chapter["unlockDesc"]
        if chapter["endBookId"] in own or not _enrolled(detail, chapter["enrollId"]):
            continue
        if after := AFTER.match(text):
            needed = 2 if after[1] == detail["endings"][ending]["name"] else None
        elif count := CLEARS.match(text):
            needed = int(count[1])
        elif FIRST.match(text):
            needed = 1
        else:
            log_unsupported(chapter["endBookId"], f"结局档案的解锁条件“{text}”尚未实现，不会解锁。")
            continue
        if needed is not None and clears.get(ending, 0) >= needed:
            _open(progress, chapter["endBookId"])


def won_chapters(player_data, payload, theme_id, detail, stage_id, facts):
    """When a battle was won: the chapters of its ending which it opens, should the run settle with it."""
    boss = detail["stages"][stage_id]["specialNodeId"]
    endings = {ending for ending, row in detail["endings"] if boss and row["bossIconId"] == boss}
    asked = {
        chapter["endBookId"]: own.battle for ending, chapter in _chapters(detail) if ending in endings
        if (own := theme_of(theme_id).endbook.get(chapter["endBookId"])) is not None and own.battle is not None
    }
    if not asked:
        return []
    battle = WonBattle(report_stats(player_data, payload, stage_id, True), facts)
    return [chapter_id for chapter_id, won_so in asked.items() if won_so(battle)]


def settle_endbook(theme_id, detail, progress, ending, current, run):
    """A run settled with this ending: open the chapters whose text the run itself met."""
    clears, own, current = _clears(progress), theme_of(theme_id).endbook, current.copy()
    names = {row["name"]: key for key, row in detail["endings"]}
    fought = next((fact for fact in reversed(run.get("facts", ())) if fact["kind"] == "battle_finish"), {})
    for of_ending, chapter in _chapters(detail):
        chapter_id = chapter["endBookId"]
        if of_ending != ending or not _enrolled(detail, chapter["enrollId"]):
            continue
        if (asked := own.get(chapter_id)) is not None:
            met = asked.run(current, run) if asked.run is not None else chapter_id in fought.get("endbook", ())
        else:
            after = AFTER.match(chapter["unlockDesc"])
            met = after is not None and after[1] != detail["endings"][ending]["name"] \
                and clears.get(names.get(after[1]), 0) > 0
        if met:
            _open(progress, chapter_id)
