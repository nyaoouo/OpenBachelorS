"""TYPE_ACT9D0 newspapers, diary clues and hidden stages."""

from typing import NamedTuple

from fastapi import APIRouter, Depends, Request

from ...char_build.equipment import battle_stats
from ...const.filepath import ACTIVITY_TABLE
from ...content.requests import checked_payload, refused, require_opening_missions
from ...quest.stage import PASSED, has_cleared_opening_stage
from ...side_story.events import (
    side_story_battle_activity, side_story_can_enter, side_story_rewards_open, side_story_stage_activity,
    sync_side_story_wallet,
)
from ...side_story.local_reopen import RERUN_TYPE, local_reopen_ids
from ...side_story.records import RECORDS
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MissionPlay, SideStoryPlay
from ..common import battle_kills, stage_locks, unlock_with_item, update_medal_counter


class Diary(NamedTuple):
    rules: dict
    previous: dict
    locks: set[str]


def _diary(key):
    table = const_json_loader[ACTIVITY_TABLE]
    pages = table["activity"][RERUN_TYPE]
    diary = pages[key]["subMissionInfo"]
    rules = {row["id"]: row for _, row in table["missionData"] if row["id"] in diary}
    original = RECORDS.get(key).restoration.stage_activity_id
    old = {row["missionIndex"]: mid for mid, row in pages[original]["subMissionInfo"]}
    previous = {mid: old[row["missionIndex"]] for mid, row in diary}
    items = {reward["id"] for rule in rules.values() for _, reward in rule["rewards"]}
    locks = {stage for stage, fog in stage_locks().items() if fog["unlockItemId"] in items}
    return Diary(rules, previous, locks)


DIARIES = {
    key: _diary(key) for key, row in const_json_loader[ACTIVITY_TABLE]["activity"][RERUN_TYPE]
    if row["hasSubMission"] and key in local_reopen_ids(kind="rerun")
}
NEWS = {
    key: row["newsInfoList"] for key, row in const_json_loader[ACTIVITY_TABLE]["activity"][RERUN_TYPE]
    if row["newsInfoList"] and key in local_reopen_ids(kind="rerun")
}
MEDALS = frozenset({"ActivityCasimirReadNews"})
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def refresh(player_data, activity_id, timestamp):
    state = sync_side_story_wallet(player_data, activity_id)
    if activity_id in DIARIES:
        _refresh_diary(player_data, activity_id, timestamp)
    if "news" not in state:
        state["news"] = {}
    news = state["news"]
    # The client lists only the papers it finds here; 0 is an open paper nobody has read.
    for key, paper in NEWS.get(activity_id, ()):
        if key not in news and _paper_open(player_data, paper):
            news[key] = 0
    return news


def _paper_open(player_data, paper):
    return not paper["preposedStage"] or has_cleared_opening_stage(player_data, paper["preposedStage"])


def _reading_medal(player_data, activity_id, news, timestamp):
    from ...medals.activity import medal_activity_basic
    from ...medals.activity_battle import battle_medal_rules

    activity = medal_activity_basic(activity_id)
    count = sum(key in news and news[key] > 0 for key, _ in NEWS[activity_id])
    for rule in battle_medal_rules(activity, MEDALS):
        owner, target = rule["unlockParam"].copy()
        if owner != activity_id:
            continue
        update_medal_counter(player_data, activity, rule, count, int(target), timestamp)


@router.post("/activity/typeAct9d0/readNews")
@player_data_decorator
async def activity_typeAct9d0_readNews(player_data, request: Request):
    payload = await checked_payload(request, "activityId")
    activity_id, news_ids = payload["activityId"], payload.get("newsIds")
    timestamp = int(faketime())
    if (
        activity_id not in NEWS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        raise refused("新闻未开放")
    if not isinstance(news_ids, list) or not news_ids:
        raise refused("无效的新闻列表")
    papers = NEWS[activity_id]
    for key in news_ids:
        if not isinstance(key, str) or key not in papers:
            raise refused("无效的新闻")
        if not _paper_open(player_data, papers[key]):
            raise refused("新闻尚未解锁")

    news = refresh(player_data, activity_id, timestamp)
    for key in news_ids:
        if not news[key]:
            news[key] = timestamp
    _reading_medal(player_data, activity_id, news, timestamp)
    return {}


def _progress(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault("opening_diary", {}).setdefault(activity_id, {})


def _refresh_diary(player_data, activity_id, timestamp):
    from ...medals.activity import record_opening_side_story_medal_claim
    from ...retro.unlock import opened_retro_stage

    progress = _progress(player_data, activity_id)
    if "counts" not in progress:
        counts = progress["counts"] = {}
        missions = player_data["mission"]["missions"]
        if "ACTIVITY" in missions:
            bucket = missions["ACTIVITY"]
            for current, old in DIARIES[activity_id].previous.items():
                if old not in bucket:
                    continue
                previous = bucket[old]
                counts[current] = previous["progress"][0]["value"]
                if previous["state"] == 3 and current not in bucket:
                    bucket[current] = previous.copy()
                    record_opening_side_story_medal_claim(player_data, current, timestamp, activity_id=activity_id)

    # The permanent map pre-creates empty entry records even before its block is opened.
    stages = player_data["dungeon"]["stages"]
    for stage in DIARIES[activity_id].locks:
        if stage not in stages or stage in progress.get("opened", ()):
            continue
        record = stages[stage]
        if not any(record[key] for key in ("state", "completeTimes", "startTimes", "practiceTimes", "hasBattleReplay")):
            if opened_retro_stage(player_data, stage, timestamp) is None:
                del stages[stage]


def _stage_unlockable(player_data, stage_id):
    if stage_id in stage_locks() and side_story_stage_activity(stage_id) in DIARIES:
        return False


def _unlock_stage_fog(player_data, activity_id, stage_id):
    if activity_id not in DIARIES or stage_id not in DIARIES[activity_id].locks or not side_story_can_enter(player_data):
        return "隐藏关卡未开放"
    error = unlock_with_item(player_data, stage_id, "隐藏关卡未开放", "搜查令不足")
    if not error:
        opened = _progress(player_data, activity_id).setdefault("opened", [])
        if stage_id not in opened:
            opened.append(stage_id)
    return error


def _condition(params, attempt, summary):
    kind, rank, stage, *args = params
    if attempt["stageId"] != stage or attempt["completeState"] < int(rank):
        return False
    if kind == "5":
        members = attempt.get("moduleSquad")
        return bool(members) and len(members) + int(attempt["usedAssist"]) <= int(args[0])
    changes = battle_stats(summary).get("extraBattleInfo")
    if kind not in ("6", "7") or not isinstance(changes, dict):
        return False
    device, limit = args
    forbidden = ("neutral_to_ally", "enemy_to_ally") if kind == "6" else ("neutral_to_enemy", "ally_to_enemy")
    # A recapture cannot undo an earlier change of ownership.
    return sum(
        value for key, value in changes.items()
        if len(parts := key.split(",")) == 4 and parts[:2] == ["DETAILED", device] and parts[3] in forbidden
    ) <= int(limit)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in DIARIES or attempt["practice"] or attempt["completeState"] < PASSED:
        return
    counts = _progress(player_data, activity_id).setdefault("counts", {})
    for key, rule in DIARIES[activity_id].rules.items():
        params = rule["param"].copy()
        if rule["template"] == "CompleteStageCondition":
            if _condition(params, attempt, summary):
                counts[key] = 1
        elif rule["template"] == "StageWithEnemyKill":
            kills = battle_kills(summary)
            gained = sum(kills[enemy] for enemy in params[2].split("^"))
            counts[key] = min(int(params[1]), counts.get(key, 0) + gained)
        elif rule["template"] == "CompleteStage" and attempt["stageId"] == params[1]:
            counts[key] = 1


def _mission_progress(player_data, rule, activity_id, stages):
    if activity_id in DIARIES and rule["id"] in DIARIES[activity_id].rules:
        target = int(rule["param"][1]) if rule["template"] == "StageWithEnemyKill" else 1
        counts = _progress(player_data, activity_id).get("counts", {})
        return target, counts.get(rule["id"], 0)


ENTRY = SideStoryPlay(
    id=RERUN_TYPE, keys=(*NEWS, *DIARIES), router=router, refresh=refresh, medal_templates=MEDALS,
    battle_counted=_battle_counted, missions=MissionPlay(progress=_mission_progress),
    stage_unlockable=_stage_unlockable, unlock_stage_fog=_unlock_stage_fog,
)
