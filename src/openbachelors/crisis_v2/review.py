"""作战回顾: every other season, on the catalogue's review page."""
from ..const.filepath import CRISIS_V2_TABLE
from ..util.const_json_loader import const_json_loader
from .season import completed_nodes, crisis_catalog


def _main_map(catalog):
    return next(row for row in catalog["mapStageDataMap"] if row[1]["stageType"] == "PERMANENT")


def _review_entry(season_id):
    """A season's row of the review page: the official one of any catalogue, else built from its own main map."""
    for other_id, _ in const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]:
        other = crisis_catalog(other_id)
        if other is not None and season_id in other["achievementDataMap"]:
            return other["achievementDataMap"][season_id].copy()
    catalog = crisis_catalog(season_id)
    main_map, stage = _main_map(catalog)
    detail = catalog["mapDetailDataMap"][main_map]
    comments = sorted((comment.copy() for _, comment in detail["commentDataMap"]), key=lambda row: row["sortId"])
    return {
        "pMapName": {"name": stage["name"], "code": stage["code"]},
        "runes": [
            {"runeId": rune_id, "runeIcon": rune["runeIcon"], "runeScoreSum": rune["score"], "sortId": rune["sortId"]}
            for rune_id, rune in detail["runeDataMap"]
        ],
        "comments": [{"commentId": row["id"], "desc": row["desc"], "sortId": row["sortId"]} for row in comments],
        "dimensions": detail["dimensionItemList"].copy(),
    }


def _reached(seasons, season_id, catalog):
    """The indicators and comments an account has of a season's main map; the save counts the nodes of the map."""
    if season_id not in seasons:
        return set(), set()
    main = seasons[season_id]["permanent"]
    nodes = catalog["mapDetailDataMap"][_main_map(catalog)[0]]["nodeDataMap"]
    return {nodes[node_id]["runeId"] for node_id in completed_nodes(main)}, set(main["comment"].copy())


def add_review_entries(info, seasons):
    """List every other season with what the account reached in it.

    The client ends the list at the first started season without a row, and takes each rune and comment as reached.
    """
    rows = {}
    for season_id, _ in const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]:
        catalog = crisis_catalog(season_id)
        if season_id == info["seasonId"] or catalog is None or not any(
            stage["stageType"] == "PERMANENT" for _, stage in catalog["mapStageDataMap"]
        ):
            continue
        runes, comments = _reached(seasons, season_id, catalog)
        row = _review_entry(season_id)
        row["runes"] = [rune for rune in row["runes"] if rune["runeId"] in runes]
        row["comments"] = [comment for comment in row["comments"] if comment["commentId"] in comments]
        rows[season_id] = row
    info["achievementDataMap"] = rows
