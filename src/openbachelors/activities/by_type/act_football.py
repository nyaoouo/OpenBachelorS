"""ACT_FOOTBALL 阵地足球锦标: match scores, training effects and goal-difference medals."""
from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...content.requests import json_payload
from ...medals.activity import award_opening_side_story_medal
from ...medals.award import set_opening_medal_progress
from ...push_message import message, push
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import PASSED, battle_error, finish_response, start_response
from ...side_story.events import side_story_battle_activity
from ...side_story.reopen import ACTIVITY_TYPES
from ...stages.battle_facts import Battle
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import SideStoryPlay
from ..milestones import MILESTONES, REWARD_MEDAL


ACTIVITY_TYPE = "ACT_FOOTBALL"
ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
SCORE_MEDAL = "Act1FootballScores"
STAGE_MEDAL = "PassStageSome"
router = APIRouter()


def _stages(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]["stageAdditionDataMap"]


def _domain(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["trapDomainId"]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
        state["stage"] = {}
        state["isBuffUnlocked"] = False
        # The client merges dictionaries on 1-10, so remove inherited training effects by key.
        domains = player_data["templateTrap"]["domains"]
        domain = _domain(activity_id)
        domains[domain] = {"traps": {}, "squad": []}
        traps = domains[domain]["traps"]
        for buff in traps.copy():
            del traps[buff]


def _margin(score):
    return score["self"] - score["enemy"]


def _medals(player_data, activity_id, attempt, records):
    own = set(const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"].copy())
    timestamp = int(faketime())
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["medalId"] not in own and rule["originMedal"] not in own:
            continue
        if rule["template"] == STAGE_MEDAL:
            stars, stage_id, _ = rule["unlockParam"].copy()
            if stage_id != attempt["stageId"] or attempt["completeState"] < int(stars):
                continue
        elif rule["template"] == SCORE_MEDAL:
            _, target, difference, excluded = rule["unlockParam"].copy()
            count = sum(key != excluded and _margin(row) >= int(difference) for key, row in records)
            if count < int(target):
                set_opening_medal_progress(player_data, rule["medalId"], count, int(target))
                continue
        else:
            continue
        award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id, attempt=attempt)


def _settle(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or attempt["practice"]:
        return
    stage_id = attempt["stageId"]
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    before = state["milestone"]["point"]
    extra = Battle(player_data, attempt, summary).extra()
    ally, enemy = extra.get("football_cup_score_ally"), extra.get("football_cup_score_enemy")
    # The result view compares the two displayed totals. Only regulation goals count for the record.
    response.update(
        selfScore=(ally or 0) + extra.get("football_cup_penalty_score_ally", 0),
        enemyScore=(enemy or 0) + extra.get("football_cup_penalty_score_enemy", 0),
        isNewRecord=False, milestoneBefore=before, milestoneAdd=0,
    )
    if attempt["completeState"] < PASSED:
        return

    config = _stages(activity_id)[stage_id]
    points = config["completePoint"] + (config["firstCompletePoint"] if attempt["firstClear"] else 0)
    state["milestone"]["point"] += points
    response["milestoneAdd"] = points
    records = state["stage"]
    if ally is not None and enemy is not None and (
        stage_id not in records or ally - enemy > _margin(records[stage_id])
    ):
        records[stage_id] = {"self": ally, "enemy": enemy}
        response["isNewRecord"] = True

    if not state["isBuffUnlocked"]:
        state["isBuffUnlocked"] = True
    if buff := config["unlockBuffId"]:
        domain = _domain(activity_id)
        traps = player_data["templateTrap"]["domains"][domain]["traps"]
        if buff not in traps:
            row = const_json_loader[ACTIVITY_TABLE]["activityTraps"][domain]["templateTraps"][buff]
            push(response, message("templateTrapUnlock", {"domainId": domain, "trapId": buff, "isFirst": not traps}))
            traps[buff] = {"count": row["availableCount"]}
    _medals(player_data, activity_id, attempt, records)


@router.post("/activity/football/battleStart")
@player_data_decorator
async def activity_football_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if not player_data.is_opening:
        return start_response({"battleId": "00000000-0000-0000-0000-000000000000", "apFailReturn": 0})
    activity_id = payload.get("activityId")
    if activity_id not in ACTIVITY_IDS or payload.get("stageId") not in _stages(activity_id):
        return battle_error("Stage is unavailable for battle")
    return battle_start(player_data, payload)


@router.post("/activity/football/battleFinish")
@player_data_decorator
async def activity_football_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return battle_finish(player_data, payload)
    log_battle_log_if_necessary(player_data, payload["data"])
    response = finish_response()
    response.update(expScale=0, goldScale=0, enemyScore=0, selfScore=99, isNewRecord=False, milestoneBefore=0, milestoneAdd=0)
    return response


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    battle_counted=_settle, milestones=MILESTONES,
    medal_templates=frozenset({STAGE_MEDAL, SCORE_MEDAL, REWARD_MEDAL}),
)
