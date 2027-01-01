"""图鉴 of a season: what a settled run adds to its pages, and the item lists of the settlement page.

A season lists its pages and lists in its `Theme` record; relics and 战术道具 are the same in every season.
"""
from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...user.guide import mapping_items
from ...util.const_json_loader import const_json_loader
from . import theme_of
from .base import ArchivePage
from .relics import gained_items


# Torappu.PlayerRoguelikeV2.OuterData: locked, open but never held, held. The client reads a missing row as locked.
LOCKED, UNATTAINED, ATTAINED = range(3)


def _detail(current):
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][current["game"]["theme"]]


def archive_page(detail, page):
    """The official rows of a page by id, {} for a season without it."""
    pages = detail["archiveComp"]
    if page not in pages or pages[page] is None:
        return {}
    return next(iter(pages[page].copy().values()))


def items_gained(current, run, kind):
    """The items of an official type which the run gained, in order and as often as gained."""
    return gained_items(_detail(current), run.get("facts", ()), kind)


def _difficulty_groups(detail):
    return [[row["relicId"] for row in group["relicData"].copy()] for _, group in detail["difficultyUpgradeRelicGroups"]]


def _relics_met(current, run):
    # PRTS: a 深入调查 leaves the 收藏品 of the archive as they are.
    if current["game"]["mode"] == "CHALLENGE":
        return set()
    detail = _detail(current)
    held = (relic["id"] for relic in current["inventory"]["relic"].values())
    met = {*held, *items_gained(current, run, "RELIC")}
    # The page shows a relic with forms for the higher difficulties under its first form.
    return met.union(*(group[:1] for group in _difficulty_groups(detail) if not met.isdisjoint(group)))


def _relics_listed(detail):
    listed = {key for key in archive_page(detail, "relic") if detail["items"][key]["type"] == "RELIC"}
    return listed.union(*(group for group in _difficulty_groups(detail) if not listed.isdisjoint(group)))


def _tools_gained(current, run):
    return items_gained(current, run, "ACTIVE_TOOL")


def _tools_listed(detail):
    listed = {*archive_page(detail, "trap"), *archive_page(detail, "relic")}
    return {key for key in listed if detail["items"][key]["type"] == "ACTIVE_TOOL"}


# Seasons without a page of 战术道具 list them among the relics; the client reads them apart in both cases.
_COMMON_PAGES = (
    ArchivePage(page="relic", met=_relics_met, listed=_relics_listed),
    ArchivePage(page="trap", met=_tools_gained, place=lambda _: ("collect", "activeTool"), listed=_tools_listed),
)


def _table(progress, keys, parts):
    table = progress
    for depth, key in enumerate(keys, 1):
        if key not in table:
            table[key] = {part: {} for part in parts} if depth == len(keys) - 1 else {}
        table = table[key]
    return table


def _pages(theme_id, detail):
    """(page, ids which it shows) of every page of a season."""
    for page in (*_COMMON_PAGES, *theme_of(theme_id).archive):
        yield page, archive_page(detail, page.page) if page.listed is None else page.listed(detail)


def _place(progress, page, item_id):
    keys = ("collect", page.page) if page.place is None else page.place(item_id)
    return _table(progress, keys, page.parts)


def finished_archive(theme_id, detail):
    """Every entry of every page of a season, in the shape of the theme's progress."""
    progress = {}
    for page, listed in _pages(theme_id, detail):
        for item_id in sorted(listed):
            _place(progress, page, item_id)[item_id] = {"state": ATTAINED, "progress": None}
    return progress


def record_archive(theme_id, detail, progress, run, current):
    """Mark what a settled run met on the pages of its season; an id its page does not list is left out."""
    current = current.copy()
    for page, listed in _pages(theme_id, detail):
        for item_id in sorted(met for met in set(page.met(current, run)) if met in listed):
            entries = _place(progress, page, item_id)
            if item_id not in entries or entries[item_id]["state"] != ATTAINED:
                entries[item_id] = {"state": ATTAINED, "progress": None}


def mark_missing(detail, progress, locked):
    """Show what was never held on the common pages; `locked` is {id: [reached, needed] or None}."""
    for page in _COMMON_PAGES:
        entries = None
        for item_id in sorted(page.listed(detail)):
            entries = _place(progress, page, item_id) if entries is None else entries
            row = {"state": LOCKED if item_id in locked else UNATTAINED, "progress": locked.get(item_id)}
            held = entries[item_id].copy() if item_id in entries else None
            if held is None or held["state"] != ATTAINED and held != row:
                entries[item_id] = row


def copy_tool_marks(detail, progress):
    """Older saves marked a 战术道具 among the relics, where the client does not look for it."""
    relics = progress["collect"]["relic"] if "relic" in progress["collect"] else {}
    listed = {*archive_page(detail, "trap"), *archive_page(detail, "relic")}
    for item_id, mark in mapping_items(relics):
        if item_id in listed and detail["items"][item_id]["type"] == "ACTIVE_TOOL" and mark["state"] == ATTAINED:
            entries = _table(progress, ("collect", "activeTool"), ())
            if item_id not in entries or entries[item_id]["state"] != ATTAINED:
                entries[item_id] = {"state": ATTAINED, "progress": None}


def ending_lists(theme_id, current, run):
    """The item lists of the settlement record beside `relicList`."""
    current = current.copy()
    lists = {"activeToolList": _tools_gained, **theme_of(theme_id).ending_lists}
    return {name: content(current, run) for name, content in lists.items()}
