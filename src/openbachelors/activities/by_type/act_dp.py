"""逐影集趣: stage points, stickers and the clouds scattered in battle."""
from fastapi import APIRouter, Request

from ...char_build.equipment import battle_stats
from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...content.requests import json_payload
from ...medals.activity import award_opening_side_story_medal
from ...medals.activity_battle import TOTAL_TOKEN_TEMPLATE, publish_counter_progress, record_token_totals
from ...push_message import message, push
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import COMPLETE, PASSED, battle_error
from ...side_story.events import side_story_battle_activity, side_story_stage_activity
from ...side_story.reopen import ACTIVITY_TYPES
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..milestones import MILESTONES, REWARD_MEDAL


ACTIVITY_TYPE = "ACT_DP"
ALL_OPEN_TOKEN = "all_vase_unlock_time_sec"
ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
router = APIRouter()


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id, timestamp):
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
    if "stickers" not in state:
        state["stickers"] = {}


def _points(config, attempt, first_complete):
    stage_id = attempt["stageId"]
    if attempt["completeState"] < PASSED or stage_id not in config["stageDropDataMap"]:
        return 0
    row = config["stageDropDataMap"][stage_id]
    points = row["retryCount"]
    if attempt["firstClear"]:
        points += row["firstCount"]
    if attempt["completeState"] == COMPLETE:
        points += row["completeCount"]
        if first_complete:
            points += row["onceCompleteCount"]
    return points


def _count_clouds(player_data, activity_id, attempt, counters):
    activity = const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]
    own = set(activity["ungroupedMedalIds"].copy())
    rules = [
        rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]
        if rule["medalId"] in own and rule["template"] == TOTAL_TOKEN_TEMPLATE
        and attempt["stageId"] not in rule["unlockParam"][3].split(";")
    ]
    totals = record_token_totals(player_data, activity, rules, counters)
    timestamp = int(faketime())
    for rule in rules:
        _, token, target, _ = rule["unlockParam"].copy()
        if token in totals:
            if totals[token] < int(target):
                publish_counter_progress(player_data, activity, rule, timestamp, totals[token], int(target))
            else:
                award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id, attempt=attempt)


def _earned(player_data, attempt, counters, rule):
    stars, stages, threshold = rule["param"].copy()
    ids = stages.split(";")
    if attempt["stageId"] not in ids or attempt["completeState"] < int(stars):
        return False
    if rule["template"] == "PassStageSome":
        records = player_data["dungeon"]["stages"]
        return sum(key in records and records[key]["state"] >= int(stars) for key in ids) >= int(threshold)
    if rule["template"] == "PassStageLessOperator":
        count = len(attempt.get("moduleSquad", {})) + bool(attempt.get("moduleAssist"))
        return 0 < count <= int(threshold)
    if rule["template"] == "PassStageQuickAllVase":
        # The client logs the second at which the last cloud was open inside the key: SIMPLE,23,<token>.
        seconds = [int(key.split(",")[1]) for key in counters if key.endswith(f",{ALL_OPEN_TOKEN}")]
        return bool(seconds) and seconds[0] <= int(threshold)
    return False


def _award_stickers(player_data, activity_id, attempt, counters, response):
    stickers = player_data["activity"][ACTIVITY_TYPE][activity_id]["stickers"]
    gained = []
    for _, rule in _config(activity_id)["stickerList"]:
        key = rule["stickerId"]
        if key not in stickers and _earned(player_data, attempt, counters, rule):
            stickers[key] = 1
            gained.append(key)
    if gained:
        push(response, message(f"{activity_id}GainSticker", {"actId": activity_id, "stickers": gained}))


def _settle(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or attempt["practice"]:
        return
    points = _points(_config(activity_id), attempt, first_complete)
    if points:
        player_data["activity"][ACTIVITY_TYPE][activity_id]["milestone"]["point"] += points
    response["rewardPt"] = points
    counters = battle_stats(summary).get("extraBattleInfo")
    counters = counters if isinstance(counters, dict) else {}
    _count_clouds(player_data, activity_id, attempt, counters)
    _award_stickers(player_data, activity_id, attempt, counters, response)


@player_data_decorator
async def battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return {"result": 0, "battleId": "00000000-0000-0000-0000-000000000000"}
    if side_story_stage_activity(payload.get("stageId")) not in ACTIVITY_IDS:
        return battle_error("Stage is unavailable for battle")
    return battle_start(player_data, payload)


@player_data_decorator
async def battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        log_battle_log_if_necessary(player_data, payload["data"])
        return {"result": 0, "rewardPt": 0, "unlockStages": [], "suggestFriend": False}
    return battle_finish(player_data, payload)


for owner in ACTIVITY_IDS:
    router.add_api_route(f"/activity/{owner}/battleStart", battleStart, methods=["POST"])
    router.add_api_route(f"/activity/{owner}/battleFinish", battleFinish, methods=["POST"])


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    battle_counted=_settle, milestones=MILESTONES, medal_templates=frozenset({REWARD_MEDAL, TOTAL_TOKEN_TEMPLATE}),
)
