"""sandbox_1 沙洲遗闻: the current world and records surviving a restart."""
from ....webview.base import WebPage
from ....webview.statistics import statistics_router
from ..player_summary import count_item, favorite_items
from .manager import V2_TEMPLATE, V2_TOPIC
from .progress import ASSESSMENT_KEY, PROGRESS_KEY, _ledger
from .rift import RIFTS


PATH = "/ra/" + V2_TOPIC
SIDE_STORIES = ("sideline_miner", "sideline_xbele", "sideline_clking", "sideline_cook")


def _world(theme, extra, previous):
    main = theme.get("main") or {}
    days = extra.get(ASSESSMENT_KEY, {}).get("battle_days", {})
    return {
        "maxDay": max(previous.get("maxDay", 0), main.get("game", {}).get("maxDay", 0)),
        "baseLv": max(previous.get("baseLv", 0), theme["base"]["baseLv"]),
        "unlockNode": max(previous.get("unlockNode", 0), sum(
            row["state"] >= 2 for row in main.get("map", {}).get("node", {}).values()
        )),
        "enemyKill": previous.get("enemyKill", 0) + sum(sum(day.get("raids", {}).values()) for day in days.values()),
    }


def record_world(world):
    totals = _ledger(world).setdefault("playerSummary", {})
    totals.update(_world(world.theme.copy(), world.extra, totals))


def record_mission(world, mission):
    if mission:
        for row in mission["reward"]:
            count_item(_ledger(world), "missionGain", row["itemId"], row["count"])


def summary(player_data):
    theme = player_data["sandboxPerm"]["template"][V2_TEMPLATE][V2_TOPIC].copy()
    extra = player_data.extra_save.save_obj
    progress = extra.get(PROGRESS_KEY, {})
    data = progress.get("playerSummary", {}).copy()
    if not theme["status"]["isChallenge"]:
        data.update(_world(theme, extra, data))
    if best := favorite_items(progress.get("food", {})):
        data["topFood"] = best[0]
    if gains := progress.get("missionGain"):
        data["missionGain"] = [
            {"id": item, "value": gains.get(item, 0)} for item in ("sandbox_1_wood", "sandbox_1_stone", "sandbox_1_iron")
        ]
    quests = theme["collect"]["complete"]["quest"]
    crafting = progress.get("crafting", {})
    data.update(
        mainQuest=sum(f"story_{i}" in quests for i in range(1, 4)),
        subQuest=[{"id": key, "done": f"story_{i}" in quests} for i, key in enumerate(SIDE_STORIES, 4)],
        fixRift=[len((theme.get("riftInfo") or {}).get("fixFinish", [])), sum(not r.variant for r in RIFTS)],
        maxDayChallenge=((theme.get("challenge") or {}).get("best") or {}).get("day", 0),
        racerCnt=crafting.get("slugs", 0), riftRareKill=crafting.get("beastsBeaten", 0),
        riftRareCatch=crafting.get("beastsCaught", 0),
    )
    return data


ENTRY = WebPage(id=PATH, title="生息演算", router=statistics_router(PATH, summary))
