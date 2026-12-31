"""TYPE_ACT24SIDE, act24sre 落叶逐火·复刻 and act50side 泡影苍霆: state and progression of the Monster Hunter SideStories."""

from collections import Counter
from functools import cache
from random import choices, randrange

from fastapi import APIRouter, Request

from ..const.filepath import ACTIVITY_TABLE
from ..const.json_const import false
from ..limit_reset import set_back
from ..push_message import message, push
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..side_story.local_reopen import HUNTING_ACTIVITY_TYPE
from ..side_story.events import (
    current_side_story_battle_end,
    side_story_battle_activity,
    side_story_can_enter,
    side_story_rewards_open,
    side_story_stage_activity,
)
from ..util.player_data import player_data_decorator
from .base import MissionPlay, SideStoryPlay
from .common import condition_stats


HUNTING_ACTIVITIES = {"act24sre", "act50side"}
HUNTING_PROGRESS = "opening_hunting_progress"
HUNTING_PATTERNS = "data/opening_hunting_patterns.json"
# The archived tool rows describe these gates in toolUnlockDesc without a stage ID.
TOOL_STAGES = {
    "tool_trap": "act24side_02", "tool_wirebug": "act24side_03",
    "tool_flashbomb": "act24side_05", "tool_bomb": "act24side_07",
    "skill_turn": "act50side_tr01", "skill_gp": "act50side_03",
    "skill_fly": "act50side_05", "skill_stop": "act50side_06",
}
# The original activity rows identify each first-clear material. These counts are documented
# in the event-era PRTS stage tables and absent from the client display-only drop records.
FIRST_MATERIAL_COUNTS = {
    "act24sre": ("act24side", [40, 40, 40, 40, 30, 20, 20, 20, 1]),
    "act50side": ("act50side", [40, 40, 40, 40, 30, 30, 20, 1]),
}
EX_FIRST_COUNTS = [20, 20, 15, 15, 15, 15, 10, 1]
# Yituliu alchemy-result.vue post-stock estimates by item ID, in tenths of a percent.
# These estimates apply only after the limited stock has sold out.
REPEAT_ALCHEMY_WEIGHTS = {
    "act24sre": {"30063": 202, "30033": 182, "31063": 221, "4001": 395},
    "act50side": {"31043": 310, "31083": 310, "31093": 310, "4001": 70},
}
# Local mixed-pool approximation, calibrated to the 2023 CF community clear-out range.
# TD uses the same split because its original mixed-pool ratio is unknown.
UNLIMITED_DRAW_INTERVAL = 5

router = APIRouter()


@cache
def hunting_config(activity_id):
    if activity_id in HUNTING_ACTIVITIES:
        return const_json_loader[ACTIVITY_TABLE]["activity"][HUNTING_ACTIVITY_TYPE][activity_id].copy()


def hunting_state(player_data, activity_id, timestamp=None):
    config = hunting_config(activity_id)
    activities = player_data["activity"]
    if HUNTING_ACTIVITY_TYPE not in activities:
        activities[HUNTING_ACTIVITY_TYPE] = {}
    events = activities[HUNTING_ACTIVITY_TYPE]
    if activity_id not in events:
        events[activity_id] = {}
    state = events[activity_id]
    defaults = {
        "meal": {"chance": config["constData"]["mealDayTimesLimit"], "id": "", "digested": True},
        "alchemy": {"price": 0, "item": {}, "gacha": {}},
        "tool": {},
        "favorList": [],
        "hunt": {"infoBook": {}, "enemyKillCntStats": {}, "collectRewards": 0},
        "unlockItemMap": {},
        "globalBan": False,
    }
    for field, value in defaults.items():
        if field not in state:
            state[field] = value
    if not state["meal"]["id"] and not state["meal"]["digested"]:
        state["meal"]["digested"] = True
    if timestamp is not None and config["constData"]["mealDayTimesLimit"]:
        from ..mission.missions import mission_day

        day = mission_day(timestamp)
        progress = _progress(player_data, activity_id)
        used = progress.get("mealUses", 0) if progress.get("mealDay") == day else 0
        chance = max(0, config["constData"]["mealDayTimesLimit"] - used)
        if state["meal"]["chance"] != chance:
            state["meal"]["chance"] = chance
    for box in config["meldingGachaBoxDataList"]:
        boxes = state["alchemy"]["gacha"]
        if box not in boxes:
            boxes[box] = {}
    tools = state["tool"]
    for tool_id, tool in config["toolDataList"].items():
        stage_id = tool["toolStageId"] or TOOL_STAGES[tool_id]
        if not stage_id:
            unlocked = True
        else:
            stages = player_data["dungeon"]["stages"]
            unlocked = stage_id in stages and stages[stage_id]["state"] >= 2
        if tool_id not in tools or (tools[tool_id] == 0 and unlocked):
            tools[tool_id] = int(unlocked)
    _sync_hunting_notes(state, config)
    return state


def _sync_hunting_notes(state, config):
    # The client's hunt view indexes infoBook by monster ID, while missions grant clue items.
    unlocked, book = state["unlockItemMap"], state["hunt"]["infoBook"]
    for enemy, row in (config["huntDatabaseDict"] or {}).items():
        clue = row["secretTaskItemId"]
        if clue and clue in unlocked and unlocked[clue] > 0 and enemy not in book:
            book[enemy] = 1


def set_hunting_tools(player_data, activity_id, tools):
    config = hunting_config(activity_id)
    if not isinstance(tools, list) or any(not isinstance(tool, str) for tool in tools):
        return False
    selected = set(tools)
    if len(selected) != len(tools) or len(tools) > config["constData"]["toolMaximum"]:
        return False
    state = hunting_state(player_data, activity_id)["tool"]
    if any(tool not in state or state[tool] == 0 for tool in selected):
        return False
    for tool_id, status in state:
        if status:
            state[tool_id] = 2 if tool_id in selected else 1
    return True


def _progress(player_data, activity_id, *, create=False):
    extra = player_data.extra_save.save_obj
    if create:
        return extra.setdefault(HUNTING_PROGRESS, {}).setdefault(activity_id, {})
    return extra.get(HUNTING_PROGRESS, {}).get(activity_id, {})


def hunting_reward_item_allowed(activity_id, reward):
    config = hunting_config(activity_id)
    item_id = reward["id"]
    return reward["count"] > 0 and (
        item_id in config["meldingDict"] or item_id in config["stageIdToUnlockItemIdDict"].values()
        or any(row["secretTaskItemId"] == item_id for row in (config["huntDatabaseDict"] or {}).values())
    )


def grant_hunting_item(player_data, activity_id, reward):
    config = hunting_config(activity_id)
    state = hunting_state(player_data, activity_id)
    item_id, count = reward["id"], reward["count"]
    if item_id in config["meldingDict"]:
        materials = state["alchemy"]["item"]
        materials[item_id] = (materials[item_id] if item_id in materials else 0) + count
        earned = _progress(player_data, activity_id, create=True).setdefault("earnedMaterials", {})
        earned[item_id] = earned.get(item_id, 0) + count
    else:
        unlock_items = state["unlockItemMap"]
        unlock_items[item_id] = (unlock_items[item_id] if item_id in unlock_items else 0) + count
        _sync_hunting_notes(state, config)


def hunting_stage_allowed(player_data, stage_id):
    if not stage_id.startswith("act50side_"):
        return None
    unlock_id = hunting_config("act50side")["stageIdToUnlockItemIdDict"].get(stage_id)
    if unlock_id is None:
        return True
    unlocks = hunting_state(player_data, "act50side")["unlockItemMap"]
    return unlock_id in unlocks and unlocks[unlock_id] > 0


def record_hunting_battle(player_data, attempt, summary, response, first_complete):
    stage_id = attempt["stageId"]
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in HUNTING_ACTIVITIES:
        return
    for bucket in ("meldingRewards", "firstMeldingRewards", "mealMeldingRewards"):
        response.setdefault(bucket, [])
    clear = attempt["completeState"]
    if attempt["practice"] or clear < 2:
        return
    if attempt["firstClear"]:
        previous = player_data.json_with_delta["activity"][HUNTING_ACTIVITY_TYPE][activity_id]["tool"]
        tools = hunting_state(player_data, activity_id)["tool"]
        for key, row in hunting_config(activity_id)["toolDataList"].items():
            gate = row["toolStageId"] or TOOL_STAGES[key]
            if gate == stage_id and key in previous and not previous[key] and tools[key]:
                push(response, message("act24sideUnlockTool", {"activityId": activity_id, "toolId": key}))
    counts = condition_stats(summary)
    progress = _progress(player_data, activity_id, create=True)
    stage = progress.setdefault("stages", {}).setdefault(stage_id, {})
    for (unit, stat), value in counts.items():
        data = stage.setdefault(unit, {}).setdefault(stat, {"total": 0, "best": {}})
        data["total"] += value
        for required_rank in range(2, clear + 1):
            rank = str(required_rank)
            data["best"][rank] = max(data["best"].get(rank, 0), value)
    if activity_id == "act50side":
        hunt = hunting_state(player_data, activity_id)["hunt"]
        for enemy in hunting_config(activity_id)["huntDatabaseDict"]:
            kills = counts[enemy, "killed"]
            if kills:
                entries = hunt["enemyKillCntStats"]
                entries[enemy] = (entries[enemy] if enemy in entries else 0) + kills
    _grant_hunting_battle_rewards(player_data, activity_id, stage_id, response, first_complete, clear)
    if clear == 3:
        _grant_hunting_repeat_materials(player_data, activity_id, stage_id, attempt.get("settledBattleTimes", 1), response)


def hunting_mission_progress(player_data, rule, activity_id, stages):
    template = rule["template"]
    params = rule["param"].copy()
    progress = _progress(player_data, activity_id)
    metrics = progress.get("stages", {})

    def entries(stage_ids, unit, name):
        return (stat for stage_id in stage_ids for key, values in metrics.get(stage_id, {}).items()
                if unit is None or key == unit for metric, stat in values.items() if metric == name)

    if template == "ActivityCoinGain":
        _, owner, threshold, item_id = params
        if owner == activity_id:
            return int(threshold), progress.get("earnedMaterials", {}).get(item_id, 0)
    if template == "CompleteStageCondition" and params[0] == "8":
        _, rank, stage_id, unit, name, threshold = params
        best = max((stat["best"].get(rank, 0) for stat in entries([stage_id], unit, name)), default=0)
        return int(threshold), best
    if template == "StageWithCondition":
        mode, stage_ids, *conditions, threshold = params
        if mode == "0":
            unit, name = conditions[0], "killed"
        elif mode == "3":
            unit, name = conditions
        elif mode == "4":
            unit, name = None, conditions[0]
        else:
            return None
        return int(threshold), sum(stat["total"] for stat in entries(stage_ids.split("^"), unit, name))
    if template == "PassActStageAndTargetSimple":
        _, owner, stage_ids, units, name = params
        if owner == activity_id:
            stage_ids = stage_ids.split(";")
            units = units.split(";")
            passed = sum(stages.get(stage_id, {}).get("state", 0) >= 2 for stage_id in stage_ids)
            performed = sum(any(entries(metrics, unit, name)) for unit in units)
            return len(stage_ids) + len(units), passed + performed


def _grant_hunting_battle_rewards(player_data, activity_id, stage_id, response, first_complete, rank):
    config = hunting_config(activity_id)
    drops = config["meldingDropDict"].get(stage_id, {})
    if first_complete and rank == 3 and drops:
        prefix, ordinary = FIRST_MATERIAL_COUNTS[activity_id]
        first_counts = {f"{prefix}_{index:02d}": count for index, count in enumerate(ordinary, start=1)}
        first_counts.update({f"{prefix}_ex{index:02d}": count for index, count in enumerate(EX_FIRST_COUNTS, start=1)})
        first_counts.update({f"{prefix}_s01": 1, "act50side_p-1": 20})
        count = first_counts.get(stage_id)
        if count:
            first, = [row for row in drops["displayDetailRewards"] if row["dropType"] == "COMPLETE"]
            reward = {"type": "ACTIVITY_ITEM", "id": first["id"], "count": count}
            grant_hunting_item(player_data, activity_id, reward)
            response["firstMeldingRewards"].append(reward)

    if "_tr" in stage_id or not config["mealDataList"]:
        return
    meal = hunting_state(player_data, activity_id)["meal"]
    if meal["id"] in config["mealDataList"] and not meal["digested"]:
        reward = config["mealDataList"][meal["id"]]["mealRewardItemInfo"]
        grant_hunting_item(player_data, activity_id, reward)
        response["mealMeldingRewards"].append(reward)
        meal["digested"] = True


@cache
def _hunting_patterns():
    return const_json_loader[HUNTING_PATTERNS]["stages"].copy() if HUNTING_PATTERNS in const_json_loader else {}


def _grant_hunting_repeat_materials(player_data, activity_id, stage_id, clears, response):
    record = _hunting_patterns().get(stage_id)
    if record is None:
        return
    patterns = record["patterns"]
    counts = Counter()
    for sample in choices(patterns, weights=[sample["count"] for sample in patterns], k=clears):
        counts.update(sample["drops"])
    for item_id, count in sorted(counts.items()):
        reward = {"id": item_id, "type": "ACTIVITY_ITEM", "count": count}
        grant_hunting_item(player_data, activity_id, reward)
        response["meldingRewards"].append(reward)


def eat_hunting_meal(player_data, activity_id, meal_id, timestamp):
    from ..mission.missions import mission_day
    from ..quest.stage import refresh_opening_ap

    config = hunting_config(activity_id)
    meals = config["mealDataList"] or {}
    selected = meals.get(meal_id)
    if selected is None:
        return 1
    state = hunting_state(player_data, activity_id)["meal"]
    if state["id"] and not state["digested"]:
        return 1
    day = mission_day(timestamp)
    progress = _progress(player_data, activity_id, create=True)
    used = progress.get("mealUses", 0) if progress.get("mealDay") == day else 0
    limit = config["constData"]["mealDayTimesLimit"]
    status = player_data["status"]
    if used >= limit or status["gold"] < selected["mealCost"]:
        return 1
    refresh_opening_ap(status, timestamp)
    if status["ap"] + selected["mealRewardAP"] > 999:
        return 2
    status["gold"] -= selected["mealCost"]
    status["ap"] += selected["mealRewardAP"]
    if status["ap"] >= status["maxAp"]:
        status["lastApAddTime"] = timestamp
    progress.update(mealDay=day, mealUses=used + 1)
    player_data["activity"][HUNTING_ACTIVITY_TYPE][activity_id]["meal"] = {
        "chance": limit - used - 1, "id": meal_id, "digested": False,
    }
    return 0


def reset_meals(player_data, activity_id, timestamp):
    from ..mission.missions import mission_day

    set_back(_progress(player_data, activity_id), "mealDay", mission_day(timestamp))


def claim_hunting_notes(player_data, activity_id):
    from ..mission.missions import grant_side_story_furniture

    config = hunting_config(activity_id)
    notes = config["huntDatabaseDict"]
    if not notes:
        return []
    state = hunting_state(player_data, activity_id)
    hunt, unlocks = state["hunt"], state["unlockItemMap"]
    clues = {row["secretTaskItemId"] for row in notes.values() if row["secretTaskItemId"]}
    if hunt["collectRewards"] or not clues or not all(key in unlocks and unlocks[key] > 0 for key in clues):
        return []
    constants = config["constData"]
    reward = {"id": constants["hunterGuideRewardItemId"], "type": constants["hunterGuideRewardItemType"],
              "count": constants["hunterGuideRewardItemCount"]}
    result = []
    grant_side_story_furniture(player_data, reward, result)
    hunt["collectRewards"] = 1
    return result


def hunting_alchemy(player_data, activity_id, box_id, inputs):
    from ..mission.missions import grant_mission_reward, grant_side_story_furniture
    from ..side_story.events import replicate_reward

    config = hunting_config(activity_id)
    box = config["meldingGachaBoxDataList"].get(box_id)
    if box is None or not isinstance(inputs, dict):
        return {"result": 1, "error": "Unknown alchemy pool"}
    alchemy = hunting_state(player_data, activity_id)["alchemy"]
    owned, inventory = alchemy["item"], alchemy["gacha"][box_id]
    substances = config["meldingDict"]
    if any(key not in substances or type(count) is not int or count < 0
           or (count and (key not in owned or owned[key] < count)) for key, count in inputs.items()):
        return {"result": 1, "error": "Invalid alchemy materials"}
    collected = alchemy["price"] + sum(substances[key]["meldingPrice"] * count for key, count in inputs.items())
    cost, limit = box["gachaCost"], box["gachaTimesLimit"]
    times = collected // cost
    if not 1 <= times <= limit:
        return {"result": 1, "error": "Invalid alchemy batch size"}
    rewards = config["meldingGachaBoxGoodDataMap"][box_id]
    remaining = {row["goodId"]: max(0, row["totalCount"] - (inventory[row["goodId"]] if row["goodId"] in inventory else 0))
                 for row in rewards if row["gachaType"] == "LIMITED"}
    if not any(row["gachaType"] == "UNLIMITED" for row in rewards) and times > sum(remaining.values()):
        return {"result": 1, "error": "Alchemy pool is exhausted"}

    drawn = []
    unlimited = [row for row in rewards if row["gachaType"] == "UNLIMITED"]
    for _ in range(times):
        finite = [row for row in rewards if remaining.get(row["goodId"], 0)]
        available = finite + unlimited
        weights = [row["weight"] for row in available]
        if not all(weight > 0 for weight in weights):
            if unlimited and (not finite or randrange(UNLIMITED_DRAW_INTERVAL) == 0):
                available = unlimited
                weights = [REPEAT_ALCHEMY_WEIGHTS[activity_id][row["itemId"]] for row in unlimited]
            else:
                available = finite
                weights = [remaining[row["goodId"]] for row in finite]
        row, = choices(available, weights=weights)
        drawn.append(row)
        if row["gachaType"] == "LIMITED":
            remaining[row["goodId"]] -= 1

    for key, count in inputs.items():
        if count:
            owned[key] -= count
    alchemy["price"] = collected - times * cost
    result = []
    for row in drawn:
        good_id = row["goodId"]
        if row["gachaType"] == "LIMITED":
            inventory[good_id] = (inventory[good_id] if good_id in inventory else 0) + 1
        reward = {"id": row["itemId"], "type": row["itemType"], "count": row["perCount"]}
        for grant in replicate_reward(player_data, activity_id, reward):
            (grant_side_story_furniture if grant["type"] == "FURN" else grant_mission_reward)(player_data, grant, result)
    return {"rewards": result}


def _missions_claimed(player_data, activity_id):
    from ..quest.stage import unlock_opening_stages

    # A claimed clue can open a stage.
    unlock_opening_stages(player_data, advance_main_progress=False)


def _claim_push(player_data, activity_id, items, response):
    notes = hunting_config(activity_id)["huntDatabaseDict"]
    if not notes:
        return
    previous = player_data.json_with_delta["activity"][HUNTING_ACTIVITY_TYPE][activity_id]["hunt"]["infoBook"]
    book = player_data["activity"][HUNTING_ACTIVITY_TYPE][activity_id]["hunt"]["infoBook"]
    received = {item["id"] for item in items}
    for enemy, row in notes.items():
        if row["secretTaskItemId"] in received and enemy not in previous and enemy in book:
            push(response, message("act24sideUnlockHuntInfoBook", {"activityId": activity_id}))
            break


def _can_use_hunting_event(player_data, activity_id, timestamp):
    return (
        player_data.is_opening and isinstance(activity_id, str) and activity_id in HUNTING_ACTIVITIES
        and side_story_can_enter(player_data) and side_story_rewards_open(timestamp, activity_id)
    )


@router.post("/activity/act24side/alchemy")
@player_data_decorator
async def activity_act24side_alchemy(player_data, request: Request):
    payload = await request.json()
    activity_id, box_id = payload.get("activityId"), payload.get("gachaBox")
    if not _can_use_hunting_event(player_data, activity_id, int(faketime())) or not isinstance(box_id, str):
        return {"result": 1, "error": "Alchemy is unavailable"}
    return hunting_alchemy(player_data, activity_id, box_id, payload.get("items"))


@router.post("/activity/act24side/eat")
@player_data_decorator
async def activity_act24side_eat(player_data, request: Request):
    payload = await request.json()
    activity_id, meal_id = payload.get("activityId"), payload.get("meal")
    timestamp = int(faketime())
    if not _can_use_hunting_event(player_data, activity_id, timestamp) or not isinstance(meal_id, str):
        return {"status": 1}
    end = current_side_story_battle_end(activity_id)
    if end is None or timestamp > end:
        return {"status": 1}
    return {"status": eat_hunting_meal(player_data, activity_id, meal_id, timestamp)}


@router.post("/activity/act24side/getHuntCollectRewards")
@player_data_decorator
async def activity_act24side_hunt_collect_rewards(player_data, request: Request):
    payload = await request.json()
    activity_id = payload.get("activityId")
    if not _can_use_hunting_event(player_data, activity_id, int(faketime())):
        return {"rewards": []}
    return {"rewards": claim_hunting_notes(player_data, activity_id)}


@router.post("/activity/act24side/setTool")
@player_data_decorator
async def activity_act24side_setTool(player_data, request: Request):
    request_json = await request.json()

    activity_id = request_json["activityId"]

    if player_data.is_opening and activity_id in HUNTING_ACTIVITIES:
        if not side_story_can_enter(player_data) or not side_story_rewards_open(int(faketime()), activity_id):
            return {"result": 1, "error": "Activity is unavailable"}
        if not set_hunting_tools(player_data, activity_id, request_json.get("tools")):
            return {"result": 1, "error": "Tool selection is unavailable"}
        return {}

    tool_obj = player_data["activity"]["TYPE_ACT24SIDE"][activity_id]["tool"]
    for tool_id, tool_flag in tool_obj:
        tool_obj[tool_id] = 1

    for tool_id in request_json["tools"]:
        tool_obj[tool_id] = 2

    response = {}
    return response


@router.post("/activity/act24side/battleStart")
@player_data_decorator
async def activity_act24side_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        activity_id = request_json.get("activityId")
        if not isinstance(activity_id, str) or activity_id not in HUNTING_ACTIVITIES or side_story_stage_activity(request_json.get("stageId")) != activity_id:
            return {"result": 1, "error": "Stage does not belong to this hunting activity"}
        from ..quest.battle import battle_start

        return battle_start(player_data, request_json)

    stage_id = request_json["stageId"]
    player_data.extra_save.save_obj["cur_stage_id"] = stage_id

    response = {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
        "apFailReturn": 0,
        "isApProtect": 0,
        "inApProtectPeriod": false,
        "notifyPowerScoreNotEnoughIfFailed": false,
    }
    return response


@router.post("/activity/act24side/battleFinish")
@player_data_decorator
async def activity_act24side_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        from ..quest.stage import BATTLE_ATTEMPT_KEY

        attempt = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY, {})
        activity_id = request_json.get("activityId")
        if not isinstance(activity_id, str) or activity_id not in HUNTING_ACTIVITIES or side_story_battle_activity(attempt) != activity_id:
            return {"result": 1, "error": "Battle does not belong to this hunting activity"}
        from ..quest.battle import battle_finish

        return battle_finish(player_data, request_json)

    log_battle_log_if_necessary(player_data, request_json["data"])

    response = {
        "result": 0,
        "apFailReturn": 0,
        "expScale": 1.2,
        "goldScale": 1.2,
        "rewards": [],
        "firstRewards": [],
        "unlockStages": [],
        "unusualRewards": [],
        "additionalRewards": [],
        "furnitureRewards": [],
        "overrideRewards": [],
        "alert": [],
        "suggestFriend": false,
        "pryResult": [],
        "itemReturn": [],
        "extra": {},
        "firstMeldingRewards": [],
        "meldingRewards": [],
        "mealMeldingRewards": [],
    }
    return response


ENTRY = SideStoryPlay(
    id="act24side", keys=tuple(sorted(HUNTING_ACTIVITIES)), refresh=hunting_state, router=router,
    limits_reset=reset_meals,
    stage_unlockable=hunting_stage_allowed, stage_playable=hunting_stage_allowed, battle_counted=record_hunting_battle,
    missions=MissionPlay(
        progress=hunting_mission_progress, item_allowed=hunting_reward_item_allowed, grant_item=grant_hunting_item,
        claimed=_missions_claimed, claim_push=_claim_push,
    ),
)
