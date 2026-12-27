"""sandbox_2 重启锚点: expedition records for the personal statistics page."""
from ....webview.base import WebPage
from ....webview.statistics import statistics_router
from ..player_summary import count_item, favorite_items
from .dispatch import EXPEDITION_KEY
from .progress import CHAPTER_LOGS


PATH = "/ra/sandbox_2"
RESOURCES = ("sandbox_2_gold", "sandbox_2_dimensioncoin", "sandbox_2_wood", "sandbox_2_stone")


def record_buildings(run, config, built):
    traps = {row["itemId"]: row["trapType"] for _, row in config["trapData"] if row["itemId"]}
    for key, count in built.items():
        if type(count) is int and count > 0 and key in traps:
            run["buildings"] = run.get("buildings", 0) + count
            if traps[key] == "TACTICAL":
                count_item(run, "tactical", key, count)


def record_summary(metadata, config, current, battle, stage, score):
    if battle.get("giveUp") or stage["stageId"] not in config["exploreStageData"]:
        return
    run = metadata["run"]
    totals = metadata.setdefault("playerSummary", {})
    totals["totalDungeon"] = totals.get("totalDungeon", 0) + 1
    totals["power"] = totals.get("power", 0) + score["power"]
    totals["topPros"] = max(totals.get("topPros", 0), int(current["game"]["pros"]))
    totals["recruit"] = totals.get("recruit", 0) + len(run.get("recruited", ())) + run.get("guests", 0)
    totals["totalBuildTrap"] = totals.get("totalBuildTrap", 0) + run.get("buildings", 0)
    for key in ("food", "tactical", "resources"):
        for item, count in run.get(key, {}).items():
            count_item(totals, key, item, count)
    if battle["success"]:
        wins = totals.setdefault("bandDifficulty", {})
        band = current["band"]["id"]
        level = config["exploreStageDifficultyData"][score["difficultyId"]]["difficultyLevel"]
        wins[band] = max(wins.get(band, 0), level)


def summary(player_data):
    world = player_data["sandboxPerm"]["template"]["SANDBOX_V3"]["sandbox_2"]
    quests = world["collect"]["complete"]["quest"].copy()
    data = player_data.extra_save.save_obj.get(EXPEDITION_KEY, {}).get("playerSummary", {}).copy()
    data["mainQuest"] = sum(story in quests for story in CHAPTER_LOGS.values())
    if best := favorite_items(data.pop("food", {})):
        data["topFood"] = best[0]
    data["topTactical"] = favorite_items(data.pop("tactical", {}), 3)
    if gains := data.pop("resources", {}):
        data["missionGain"] = [{"id": item, "value": gains.get(item, 0)} for item in RESOURCES]
    return data


ENTRY = WebPage(id=PATH, title="生息演算", router=statistics_router(PATH, summary))
