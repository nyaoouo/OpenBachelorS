"""act55side 时间啊，向前！: the newspapers of 战时新闻委员会."""
from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..user.guide import STAGE_STATES
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    refresh_side_story_entry,
    side_story_can_enter,
    side_story_local_rewards,
    side_story_rewards_open,
)
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_ID = "act55side"
ACTIVITY_TYPE = "TYPE_ACT55SIDE"
# The client reads the state as a number.
PAPER_LOCKED, PAPER_UNLOCKED, PAPER_BASE_FINISH, PAPER_ADVANCE_FINISH = range(4)
PAPER_PRINTED = (PAPER_BASE_FINISH, PAPER_ADVANCE_FINISH)
COMPLETE_ALL_MEDAL = "Act55sideCompleteAllNewspaper"
SCORE_MEDAL = "Act55sideNewspaperScore"
MEDAL_TEMPLATES = frozenset({COMPLETE_ALL_MEDAL, SCORE_MEDAL})

router = APIRouter(dependencies=[Depends(require_opening_missions)])


def newspaper_config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    config = newspaper_config(activity_id)
    stages = player_data["dungeon"]["stages"]

    def passed(stage_id):
        return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]

    if "favorList" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
    # Inferred: the newspapers open with the stage the table names as their entry requirement.
    outer_open = passed(config["constData"]["entryRequirement"])
    if "outerOpen" not in state or (outer_open and not state["outerOpen"]):
        state["outerOpen"] = outer_open
    if "totalHighScore" not in state:
        state["totalHighScore"] = 0
    if "newspaperMap" not in state:
        state["newspaperMap"] = {}
    papers = state["newspaperMap"]
    for paper_id, paper in config["newspaperDataMap"]:
        if paper_id not in papers:
            papers[paper_id] = {"highScore": 0, "state": PAPER_LOCKED, "cardList": []}
        record = papers[paper_id]
        if record["state"] == PAPER_LOCKED and passed(paper["unlockStageId"]) and paper["unlockTs"] <= timestamp:
            record["state"] = PAPER_UNLOCKED


def _stage_finished(player_data, stage_id, response, timestamp):
    if not stage_id.startswith(ACTIVITY_ID + "_"):
        return
    delta = player_data.sav_pending_delta_json.modified_dict
    changes = delta.get("activity", {}).get(ACTIVITY_TYPE, {}).get(ACTIVITY_ID, {})
    config = newspaper_config(ACTIVITY_ID)
    if changes.get("outerOpen") and config["constData"]["entryRequirement"] == stage_id:
        push(response, message("act55sideOuterOpen", {"actId": ACTIVITY_ID}))
    for paper_id, change in changes.get("newspaperMap", {}).items():
        if change.get("state") == PAPER_UNLOCKED and config["newspaperDataMap"][paper_id]["unlockStageId"] == stage_id:
            push(response, message("act55sideUnlockNewspaper", {"actId": ACTIVITY_ID, "newspaperId": paper_id}))


def _battle_settled(player_data, attempt, summary, response, timestamp):
    if attempt.get("sideStoryActivityId") == ACTIVITY_ID and attempt.get("firstClear"):
        _stage_finished(player_data, attempt["stageId"], response, timestamp)


def hand_score(config, paper, cards):
    """Sales of a hand: each card against each of the paper's fixed reports."""
    rules = config["constData"]
    tags = [config["fixedReportDataMap"][report]["fixedReportTag"] for report in paper["fixedReportIdList"].copy()]
    score = 0
    for card_id in cards:
        card = config["handReportDataMap"][card_id]
        suits = card["handReportPositiveTagList"].copy()
        clashes = card["handReportNegativeTagList"].copy()
        score += rules["handBasicScore"]
        score += rules["handPositiveScore"] * sum(tag in suits for tag in tags)
        score -= rules["handNegativeScore"] * sum(tag in clashes for tag in tags)
    return score


def _is_hand(cards, paper):
    owned = paper["initCardIdList"].copy()
    return (
        isinstance(cards, list) and len(cards) == paper["initEmptySlot"]
        and all(card in owned for card in cards) and len(set(cards)) == len(cards)
    )


def _award_newspaper_medals(player_data, activity_id, timestamp):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    papers = player_data["activity"][ACTIVITY_TYPE][activity_id]["newspaperMap"]
    for rule in battle_medal_rules(medal_activity_basic(activity_id), MEDAL_TEMPLATES):
        params = rule["unlockParam"].copy()
        if rule["template"] == COMPLETE_ALL_MEDAL:
            # Inferred: "done" is printed, the basic target; the sales target is not asked.
            met = all(record["state"] in PAPER_PRINTED for _, record in papers)
        else:
            met = papers[params[1]]["highScore"] >= int(params[2])
        if met:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


@router.post("/activity/act55side/settleGame")
@player_data_decorator
async def activity_print_newspaper(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, paper_id, cards = payload.get("activityId"), payload.get("newspaperId"), payload.get("cardList")
    timestamp = int(faketime())
    if (
        activity_id != ACTIVITY_ID or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        raise refused("当前活动未开放")
    refresh_side_story_entry(player_data, timestamp)
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    config = newspaper_config(activity_id)
    if not isinstance(paper_id, str) or paper_id not in config["newspaperDataMap"]:
        raise refused("没有这份报纸")
    paper = config["newspaperDataMap"][paper_id]
    record = state["newspaperMap"][paper_id]
    if record["state"] == PAPER_LOCKED or not _is_hand(cards, paper):
        raise refused("报纸尚未解锁，或所选稿件无效")

    previous_state, previous_score = record["state"], record["highScore"]
    score = hand_score(config, paper, cards)
    if score >= previous_score:
        record["highScore"] = score
        record["cardList"] = cards
    advanced = record["highScore"] >= paper["advancedTargetParam"]
    record["state"] = PAPER_ADVANCE_FINISH if advanced else PAPER_BASE_FINISH
    state["totalHighScore"] = sum(row["highScore"] for _, row in state["newspaperMap"])

    rewards = []
    if previous_state == PAPER_UNLOCKED:
        for _, reward in paper["baseRewardList"]:
            grant_mission_reward(player_data, reward, rewards)
    if advanced and previous_state != PAPER_ADVANCE_FINISH:
        for _, reward in paper["advancedRewardList"]:
            grant_mission_reward(player_data, reward, rewards)
    _award_newspaper_medals(player_data, activity_id, timestamp)
    # The set medal follows its parts at the medal refresh.
    refresh_opening_missions(player_data)
    return {"rewards": rewards, "score": score, "prevState": previous_state, "prevScore": previous_score}


ENTRY = SideStoryPlay(
    id=ACTIVITY_ID, refresh=refresh, router=router, medal_templates=MEDAL_TEMPLATES,
    story_finished=_stage_finished, battle_settled=_battle_settled,
)
