"""mainline.clue 线索板: clues met by clears and battle counters, and their rewards."""
import re
from functools import cache

from fastapi import APIRouter, Depends, HTTPException, Request

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.base import Content
from ..graduation import keep_unique
from ..push_message import message, push
from ..content.requests import json_payload, require_opening_mode
from ..util.player_data import player_data_decorator
from ..util.const_json_loader import const_json_loader
from ..char_build.equipment import battle_stats
from ..mission.missions import grant_mission_reward
from ..resource.stock_base import log_off, log_unsupported

PASSED = 2
COMPLETE = 3
UNLOCK_PUSH = "mainlineClueUnlock"
GROUP_COMPLETE_PUSH = "mainlineClueGroupComplete"
# `extraBattleInfo` keys are `SIMPLE,<unit id>,<token>` (client LogExtraBattleInfo); the token names the counter.
COUNTER_TOKENS = ("kill_murad", "kill_murad_polluted")
# Strict pattern list over `clueData[*].unlockDesc`; 完美作战 reads as the COMPLETE (3 star) result.
_STAGE_TEXT = re.compile(r"^以(?:3星评价|完美作战)通关([A-Za-z]*\d+-\d+)$")
_LEAK_SOURCE_TEXT = re.compile(r"^消除(\d+)个泄漏源$")
_POLLUTED_TEXT = re.compile(r"^累计击败(\d+)个受到泄漏源影响的敌人$")


def _board_table():
    return const_json_loader[ACTIVITY_TABLE]["anniv7thData"]


@cache
def _stage_ids_by_code():
    """(zoneId, code) -> ids of the plain (not six-star) stages carrying that code."""
    ids = {}
    for stage_id, stage in const_json_loader[STAGE_TABLE]["stages"]:
        if stage["difficulty"] != "SIX_STAR":
            ids.setdefault((stage["zoneId"], stage["code"]), []).append(stage_id)
    return ids


def _stage_for_code(code):
    unlock_id = _board_table()["constData"]["unlockStageId"]
    zone_id = const_json_loader[STAGE_TABLE]["stages"][unlock_id]["zoneId"]
    found = _stage_ids_by_code().get((zone_id, code), [])
    return found[0] if len(found) == 1 else None


def _condition(text):
    """("stage", code) | ("counter", token, N) | None for text no pattern matches."""
    if match := _STAGE_TEXT.match(text):
        return "stage", match.group(1)
    if match := _LEAK_SOURCE_TEXT.match(text):
        return "counter", "kill_murad", int(match.group(1))
    if match := _POLLUTED_TEXT.match(text):
        return "counter", "kill_murad_polluted", int(match.group(1))
    return None


def _clues():
    """clue id -> (group id, condition or None) in table order."""
    return {
        clue_id: (row["clueGroupId"], _condition(row["unlockDesc"]))
        for clue_id, row in _board_table()["clueData"].copy().items()
    }


def _store(player_data):
    return player_data.extra_save.save_obj.get("opening_content", {}).get("mainline_clue", {})


def _counters(player_data):
    counters = _store(player_data).get("counters", {})
    return counters if isinstance(counters, dict) else {}


def _stage_state(player_data, stage_id):
    stages = player_data["dungeon"]["stages"]
    if stage_id not in stages:
        return 0
    state = stages[stage_id]["state"]
    return state if type(state) is int else 0


def _met(player_data, condition, counters):
    if condition is None:
        return False
    if condition[0] == "stage":
        stage_id = _stage_for_code(condition[1])
        if stage_id is None:
            return False
        return _stage_state(player_data, stage_id) >= COMPLETE
    _, token, need = condition
    return counters.get(token, 0) >= need


def _state_of(states, clue_id):
    value = states.get(clue_id, 0)
    return value if type(value) is int else 0


def _board(player_data):
    if "mainline" not in player_data or "clue" not in player_data["mainline"]:
        log_off("mainline_clue:board", "mainline.clue is missing")
        return None
    return player_data["mainline"]["clue"]


def _refresh(player_data):
    """Derive unlock and clue states from stage records and counters; returns (changed, push messages)."""
    board = _board(player_data)
    if board is None:
        return False, []
    changed, pushes = False, []
    for key, default in (("unlock", False), ("state", {}), ("reward", {})):
        if key not in board:
            board[key] = default
            changed = True

    unlock_id = _board_table()["constData"]["unlockStageId"]
    if not board["unlock"] and _stage_state(player_data, unlock_id) >= PASSED:
        board["unlock"] = True
        changed = True
        pushes.append(message(UNLOCK_PUSH, {}))

    clues = _clues()
    for clue_id, (_, condition) in clues.items():
        if condition is None:
            log_unsupported(f"mainline_clue:{clue_id}", "线索的达成条件文字无法识别，该线索不会达成。")
        elif condition[0] == "stage" and _stage_for_code(condition[1]) is None:
            log_unsupported(f"mainline_clue:{clue_id}", f"本章区域里代号 {condition[1]} 的关卡不是恰好一个，该线索不会达成。")
    before = board["state"].copy()
    counters = _counters(player_data)
    for clue_id, (_, condition) in clues.items():
        if _state_of(before, clue_id) < 1 and _met(player_data, condition, counters):
            board["state"][clue_id] = 1
            changed = True

    after = board["state"].copy()
    for group_id in dict.fromkeys(group for group, _ in clues.values()):
        members = [clue_id for clue_id, (group, _) in clues.items() if group == group_id]
        if all(_state_of(after, c) >= 1 for c in members) and not all(_state_of(before, c) >= 1 for c in members):
            pushes.append(message(GROUP_COMPLETE_PUSH, {"clueGroupId": group_id}))
    return changed, pushes


def _battle_counts(summary, attempt):
    if attempt["practice"] or attempt["completeState"] not in (PASSED, COMPLETE):
        return {}
    reported = battle_stats(summary).get("extraBattleInfo")
    if not isinstance(reported, dict):
        return {}
    times = attempt.get("settledBattleTimes", 1)
    times = times if type(times) is int and times > 0 else 1
    counts = {}
    for key, value in reported.items():
        parts = key.split(",") if isinstance(key, str) else ()
        if (
            len(parts) == 3 and parts[0] == "SIMPLE" and parts[1] and parts[2] in COUNTER_TOKENS
            and type(value) is int and value > 0
        ):
            counts[parts[2]] = counts.get(parts[2], 0) + value * times
    return counts


def record_mainline_clue_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    counts = _battle_counts(summary, attempt)
    if counts:
        stored = player_data.extra_save.save_obj.setdefault("opening_content", {}).setdefault("mainline_clue", {})
        totals = stored.setdefault("counters", {})
        for token, value in counts.items():
            totals[token] = totals.get(token, 0) + value
    _, pushes = _refresh(player_data)
    push(response, *pushes)


def sync_mainline_clue(player_data, timestamp: int) -> bool:
    return _refresh(player_data)[0]


def open_mainline_clue(player_data, clue_id) -> None:
    """Opens a clue whose condition is met (state 1 -> 2); raises ValueError(reason) for a refusal."""
    board = _board(player_data)
    if board is None or not board["unlock"]:
        raise ValueError("The clue board is locked")
    if not isinstance(clue_id, str) or clue_id not in _board_table()["clueData"]:
        raise ValueError("Unknown clue")
    if _state_of(board["state"].copy(), clue_id) != 1:
        raise ValueError("The clue cannot be opened")
    board["state"][clue_id] = 2


def claim_mainline_clue_rewards(player_data, record_ids) -> list[dict]:
    """Pays every listed record or none; raises ValueError(reason) for a refusal."""
    board = _board(player_data)
    if board is None:
        raise ValueError("The clue board is locked")
    if (
        not isinstance(record_ids, list) or not record_ids
        or not all(isinstance(record_id, str) for record_id in record_ids)
        or len(set(record_ids)) != len(record_ids)
    ):
        raise ValueError("Invalid record ids")
    rows = {row["clueRecordId"]: row for _, row in _board_table()["clueRewardData"]}
    opened = sum(1 for value in board["state"].copy().values() if type(value) is int and value > 1)
    claimed = board["reward"].copy()
    for record_id in record_ids:
        if record_id not in rows:
            raise ValueError("Unknown record")
        if record_id in claimed:
            raise ValueError("The record is already claimed")
        if rows[record_id]["clueRecord"] > opened:
            raise ValueError("Not enough clues are opened")
    items = []
    for record_id in record_ids:
        for reward in rows[record_id]["rewards"].copy():
            grant_mission_reward(player_data, reward, items)
        board["reward"][record_id] = 1
    return items


def graduate_mainline_clue(player_data, timestamp: int) -> None:
    """Opens every clue; records that enough met clues already reach stay claimable."""
    board = _board(player_data)
    if board is None:
        return
    states = board["state"].copy() if "state" in board else {}
    met = sum(1 for clue_id in states if _state_of(states, clue_id) >= 1)
    _refresh(player_data)
    for clue_id in _clues():
        if _state_of(board["state"].copy(), clue_id) < 2:
            board["state"][clue_id] = 2
    for _, row in _board_table()["clueRewardData"]:
        record_id = row["clueRecordId"]
        if record_id not in board["reward"] and row["clueRecord"] > met:
            keep_unique(player_data, row["rewards"].copy(), timestamp)
            board["reward"][record_id] = 1


router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/mainlineClue/unlockClue")
@player_data_decorator
async def mainlineClue_unlockClue(player_data, request: Request):
    payload = await json_payload(request)
    try:
        open_mainline_clue(player_data, payload.get("id"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {}


@router.post("/mainlineClue/getRewards")
@player_data_decorator
async def mainlineClue_getRewards(player_data, request: Request):
    payload = await json_payload(request)
    try:
        items = claim_mainline_clue_rewards(player_data, payload.get("ids"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"items": items}


ENTRY = Content(
    id="mainline_clue",
    synced=sync_mainline_clue,
    battle_settled=record_mainline_clue_battle,
    graduated=graduate_mainline_clue,
    router=router,
)
