"""act1arkhub 奇象巡展: how far the player is in the hall, moved on by the operations of its actors."""

import logging
from operator import eq, gt, lt, ne

from ...const.filepath import ACTIVITY_TABLE, RES_EXCEL_DIRPATH
from ...limit_reset import set_back
from ...mission.missions import DAY_SECONDS, mission_day
from ...util.const_json_loader import const_json_loader


logger = logging.getLogger(__name__)
ACTIVITY_ID = "act1arkhub"
ARKVENT_TABLE = RES_EXCEL_DIRPATH + "arkvent_table.json"
STEPS = "data/act1arkhub_story.json"
CREATURES = "data/act1arkhub_creatures.json"
PROGRESS = "opening_act1arkhub"
DIALOGUE, AWARD, UNLOCK = "SubmitArkhubAVG", "ReceiveArkhubReward", "UnlockArkhubFunc"
DAILY_AWARD = "ReceiveArkhubDailyMissionReward"
COIN = 5001
# ActArkHubMenuType: 数据库, which opens together with 交换站
TRADE_AFTER, TRADE = "6", "8"
GUIDE_CAPTURE, DUEL = "StartArkdexCaptureGuideBattle", "StartArkdexNPCDuel"
COMPARE = {"EQ": eq, "NEQ": ne, "GT": gt, "LT": lt}


def table():
    return const_json_loader[ARKVENT_TABLE]["arkventDataMap"][ACTIVITY_ID]


def hub():
    return const_json_loader[ACTIVITY_TABLE]["activity"]["ARK_HUB"][ACTIVITY_ID]


def dex():
    return hub()["moduleData"]["arkdexModule"]


def rules():
    """Local numbers of encounters, items and the shop."""
    return const_json_loader[CREATURES]


def saved(player_data):
    """The progress kept with the account and never sent over HTTP; items, creatures and squads by their number."""
    progress = player_data.extra_save.save_obj.setdefault(PROGRESS, {})
    for key, value in {
        "vars": {}, "coin": 0, "items": {}, "functions": {}, "dailyTs": 0, "visited": False,
        # creatures: template, traits as a mask, liked, time; collection: traits seen, caught, duels won
        "creatures": {}, "lastCreature": 0, "collection": {}, "squads": {}, "following": 0,
        # lure: item, scans left; shop: day, goods with their stock
        "lure": [], "shop": {}, "pixels": [], "counts": {},
        # offer: species wanted, creature given; tradeDay: day of the last trade
        "offer": [0, 0], "tradeDay": 0,
        # the player's own pictures; upload: token, picture, md5
        "pictures": {}, "lastPicture": 0, "upload": [], "shown": {"display": 0, "name": 1, "album": 0, "hide": 0},
        # the switches of the settings menu by attribute id
        "settings": {},
    }.items():
        progress.setdefault(key, value)
    for count in ("supplies", "broughtOut", "duels", "trades", "published"):
        progress["counts"].setdefault(count, 0)
    # Saves whose guide scan was won before 交换站 opened.
    if TRADE_AFTER in progress["functions"]:
        progress["functions"].setdefault(TRADE, 1)
    # The client draws a missing switch as on but counts it as off.
    for switch in ("4", "5"):
        progress["settings"].setdefault(switch, 1)
    return progress


def reset_day(player_data, activity_id, timestamp):
    """The shop restocks, and the trade and the daily mission of the hall are open again."""
    progress = player_data.extra_save.save_obj.get(PROGRESS, {})
    today = mission_day(timestamp)
    set_back(progress.get("shop", {}), "day", today)
    set_back(progress, "tradeDay", today)
    set_back(progress, "dailyTs", today * DAY_SECONDS - 4 * 3600)


def _shown(progress, actor, now):
    """Whether the actor's conditions hold, counted as the client does."""
    for _, condition in actor["actorShowCondition"]:
        if condition["conditionType"] == "ARKHUB_DAILY_MISSION":
            value = int(mission_day(progress["dailyTs"]) == mission_day(now))
        else:
            value = sum(progress["vars"].get(name, 0) for _, name in condition["varSeqList"])
        if not COMPARE[condition["type"]](value, condition["value"]):
            return False
    return True


def steps(actor_id, operation_id):
    """The variables an operation sets: its row in the data file, else the lowest its actor waits for, one higher."""
    rows = const_json_loader[STEPS]["operations"]
    if actor_id in rows and operation_id in rows[actor_id]:
        return rows[actor_id][operation_id].copy()
    waits = [row for _, row in table()["taskData"]["actorData"][actor_id]["actorShowCondition"] if row["type"] == "EQ"]
    low = min((row["value"] for row in waits), default=0)
    names = [name for row in waits if row["value"] == low for _, name in row["varSeqList"]]
    if len(names) > 1:
        logger.warning("Operation %s of %s needs a row in %s", operation_id, actor_id, STEPS)
        return {}
    return dict.fromkeys(names, low + 1)


def grant(progress, items):
    """Add items by their number, the coin among them."""
    for number, count in items.items():
        if number == COIN:
            progress["coin"] += count
        else:
            progress["items"][str(number)] = progress["items"].get(str(number), 0) + count
    return items


def advance(progress, actor_id, operation_id):
    """Set the variables of a won battle and return them, empty when it was won before."""
    if not _shown(progress, table()["taskData"]["actorData"][actor_id], 0):
        return {}
    written = steps(actor_id, operation_id)
    progress["vars"].update(written)
    return written


def award(progress, award_id):
    """Give an award of the table: the items by their number and the staff's pictures."""
    items = const_json_loader[ACTIVITY_TABLE]["arkhubData"]["itemData"]
    change = {}
    for _, reward in hub()["rewardDataDict"][award_id]["itemList"]:
        if reward["itemType"] == "PIXEL":
            progress["pixels"].append(reward["itemId"])
            change["pixel"] = reward["itemId"]
        else:
            number = items[reward["itemId"]]["itemNumId"]
            change.setdefault("items", {})[number] = reward["count"]
    grant(progress, change.get("items", {}))
    return change


def _operations(actor):
    return [row for _, branch in actor["actorTriggerOperations"] or () for _, row in branch if row["operationId"]]


def first_duel(battle_id):
    """The actor whose first won duel moves the story on, with its operation; None for a duel to repeat."""
    for actor_id, actor in table()["taskData"]["actorData"]:
        for row in _operations(actor):
            if row["operationTemplate"] == DUEL and row["operationParams"]["arkdexNpcBattleId"] == str(battle_id):
                return actor_id, row
    return None


def submit(progress, actor_id, operation_id, now):
    """Carry out an operation and return what changed, None for one the map does not have."""
    actors = table()["taskData"]["actorData"]
    if actor_id not in actors:
        return None
    actor = actors[actor_id]
    operation = next((
        row for row in _operations(actor)
        if row["operationId"] == operation_id
        and row["operationTemplate"] in (DIALOGUE, AWARD, DAILY_AWARD, UNLOCK, GUIDE_CAPTURE)
    ), None)
    if operation is None:
        return None
    # A request sent again finds its actor gone.
    if not _shown(progress, actor, now):
        return {}
    change, template, params = {}, operation["operationTemplate"], operation["operationParams"]
    # The variable is set when the scan is won.
    if template == GUIDE_CAPTURE:
        return {"capture": True}
    if written := steps(actor_id, operation_id):
        change["vars"] = written
        progress["vars"].update(written)
    if template == UNLOCK:
        change["functions"] = {params["funcId"]: 1}
        progress["functions"].update(change["functions"])
    if template == DAILY_AWARD:
        change["dailyTs"] = progress["dailyTs"] = now
        progress["counts"]["supplies"] += 1
    if template in (AWARD, DAILY_AWARD):
        change.update(award(progress, params["awardId"]))
    return change


def begin_visit(progress):
    if progress["visited"]:
        progress["vars"].update(const_json_loader[STEPS]["laterVisits"].copy())
    progress["visited"] = True
