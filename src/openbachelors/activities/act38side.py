"""TYPE_ACT38SIDE 揭幕者们·复刻, the firework commissions of 烟花筹委会."""

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_can_enter, side_story_local_rewards,
    side_story_rewards_open,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT38SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
PUZZLES = "data/act38side_puzzles.json"
MEDAL = "Act38SideCompletePuzzle"
LOCKED, UNLOCK, COMPLETE = range(3)
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    info = _config(activity_id)["puzzleInfoMap"]
    if "fireworkPuzzleDict" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["fireworkPuzzleDict"] = {key: {"puzzleStatus": LOCKED, "solutionList": []} for key, _ in info}
    for key, row in info:
        puzzle = state["fireworkPuzzleDict"][key]
        if puzzle["puzzleStatus"] == LOCKED and timestamp >= row["startTime"]:
            puzzle["puzzleStatus"] = UNLOCK


def _open(player_data, payload):
    activity_id = payload.get("activityId")
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or now > end or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused("烟花筹委会未开放")
    refresh_side_story_entry(player_data, now)
    puzzles = player_data["activity"][ACTIVITY_TYPE][activity_id]["fireworkPuzzleDict"]
    return activity_id, puzzles, now


def _reward(activity_id):
    count = _config(activity_id)["constData"]["puzzleRewardNum"]
    return {"id": "randomMaterial_act38side", "type": "VOUCHER_MGACHA", "count": count}


def _cells(slots):
    plates = const_json_loader[ACTIVITY_TABLE]["fireworkData"]["plateData"]
    return {
        (cell["row"], cell["col"])
        for slot in slots
        for _, cell in plates[slot["id"]]["plateContents"][slot["idx"]]["plateContent"]
    }


@router.post("/activity/act38side/getInfo")
@player_data_decorator
async def activity_act38side_getInfo(player_data, request: Request):
    activity_id, puzzles, _ = _open(player_data, await json_payload(request))
    info = _config(activity_id)["puzzleInfoMap"]
    data, entries = {}, {}
    for key, board in const_json_loader[PUZZLES]["puzzles"].copy().items():
        target = sorted(_cells(board.pop("solutionList")))
        data[key] = {"plateContent": [{"row": row, "col": col} for row, col in target]}
        entries[key] = {
            **board, "startTime": info[key]["startTime"], "solvePlateId": key,
            "hintPlateList": _hints(puzzles[key]), "rewardItem": _reward(activity_id),
        }
    return {"puzzleData": data, "puzzleInfoMap": entries}


def _hints(puzzle):
    # The client counts and marks the hints of an open commission by its solutionList.
    return [] if puzzle["puzzleStatus"] == COMPLETE else puzzle["solutionList"].copy()


def _puzzle(puzzles, key):
    if key not in puzzles or puzzles[key]["puzzleStatus"] == LOCKED:
        raise refused("委托尚未解锁")
    return const_json_loader[PUZZLES]["puzzles"][key].copy()


@router.post("/activity/act38side/useHint")
@player_data_decorator
async def activity_act38side_useHint(player_data, request: Request):
    payload = await json_payload(request)
    _, puzzles, _ = _open(player_data, payload)
    key = payload["puzzleId"]
    board = _puzzle(puzzles, key)
    hints = _hints(puzzles[key])
    if puzzles[key]["puzzleStatus"] == COMPLETE or len(hints) >= board["hintTimes"]:
        raise refused("无法继续询问")
    left = [slot for slot in board["solutionList"] if slot not in hints]
    solution = next((slot for slot in left if slot not in payload["solutionList"]), left[0])
    puzzles[key]["solutionList"] = hints + [solution]
    return {"solution": solution}


def _medals(player_data, activity_id, puzzles, now):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    count = sum(puzzle["puzzleStatus"] == COMPLETE for _, puzzle in puzzles)
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {MEDAL}):
        target = int(rule["unlockParam"][1])
        if count < target:
            publish_counter_progress(player_data, activity, rule, now, count, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)


@router.post("/activity/act38side/completePuzzle")
@player_data_decorator
async def activity_act38side_completePuzzle(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, puzzles, now = _open(player_data, payload)
    key, slots = payload["puzzleId"], payload["solutionList"]
    board = _puzzle(puzzles, key)
    if puzzles[key]["puzzleStatus"] == COMPLETE:
        return {"rewardItems": []}
    if (
        len(slots) > board["slotNum"] or any(slot["id"] not in board["plateGroupIdList"] for slot in slots)
        or _cells(slots) != _cells(board["solutionList"])
    ):
        raise refused("烟花范围与委托不符")
    puzzles[key] = {"puzzleStatus": COMPLETE, "solutionList": slots}
    rewards = []
    grant_mission_reward(player_data, _reward(activity_id), rewards)
    _medals(player_data, activity_id, puzzles, now)
    refresh_opening_missions(player_data)
    return {"rewardItems": rewards}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, medal_templates=frozenset({MEDAL}),
)
