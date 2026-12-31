"""视相博物馆: stages scored by points, the badges (荣誉珐琅) and the reward track (博物馆兑换台)."""
import re

from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...const.json_const import false
from ...content.requests import json_payload
from ...medals.activity import award_opening_side_story_medal
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import COMPLETE, FAILED, battle_error
from ...side_story.events import side_story_battle_activity
from ...side_story.reopen import ACTIVITY_TYPES
from ...stages.battle_facts import Battle
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MilestonePlay, SideStoryPlay


ACTIVITY_TYPE = "ARCADE"
ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
# The client reads the status as a number.
BADGE_IN_PROGRESS, BADGE_UNLOCKED = 1, 2
RANKS = ("B", "A", "S", "SS", "SSS")
SCORE_KEY = "gamecity_score"  # entry of the report's extraBattleInfo
ALL_BADGES_MEDAL = "Act1ArcadeCollectAllBadge"
REWARD_MEDAL = "GotItemBeforeTime"

router = APIRouter()


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _gacha_items(battle):
    """Every start of the 扭蛋机 skill gives one item."""
    rows = battle.stats.get("skillTrigStats")
    return sum(
        row["Value"] for row in (rows if isinstance(rows, list) else ())
        if isinstance(row, dict) and isinstance(row.get("Key"), dict) and row["Key"].get("charId") == "trap_187_arcgacha"
        and type(row.get("Value")) is int and row["Value"] > 0
    )


def _rare_enemies(battle):
    return sum(
        battle.enemies[(enemy_id, counter)]
        for enemy_id in ("enemy_5501_arcbank", "enemy_5502_arcthf") for counter in ("HP_ZERO", "FALLDOWN")
    )


def _phones(battle):
    return sum(battle.chars[(trap_id, "SPAWN")] for trap_id in ("trap_190_arcsum3", "trap_191_arcexpd"))


# What the common badges count over all battles.
COUNT_BADGES = {"badge_comn_1_1": _gacha_items, "badge_comn_2_1": _rare_enemies, "badge_comn_3_1": _phones}
# The table states the conditions of the badges only as text, which differs between the editions.
RANK_CONDITION = re.compile(r"(第一关|所有关卡)达到([A-Z]+)得分评级")
AMOUNT_CONDITION = re.compile(r"(\d+)[分次]")


def _rank(config, stage_id, score):
    """Index into RANKS of a score; a stage without a score has none, which is below B."""
    if score is None:
        return -1
    levels = config["stageAdditionDataDict"][stage_id]["rankRewardData"]["rankRewardLevelDatas"]
    return max((RANKS.index(level["rank"]) for _, level in levels if level["rankScore"] <= score), default=0)


def _badge_tiers(config):
    return [(badge, tier_id) for _, badge in config["badgeDataDict"] for tier_id, _ in badge["tiers"]]


def _rank_badge(config, badge, tier_id):
    """The stages of a game that count for its own badge, and the rank asked of them."""
    scope, rank = RANK_CONDITION.search(badge["tiers"][tier_id]["unlockDesc"]).groups()
    stages = config["zoneAdditionalDataDict"][badge["scoreZone"]]["stages"].copy()
    return stages[:1] if scope == "第一关" else stages, RANKS.index(rank)


def _badge_target(config, badge, tier_id):
    if badge["badgeType"] == "ZONE":
        return len(_rank_badge(config, badge, tier_id)[0])
    return int(AMOUNT_CONDITION.search(badge["tiers"][tier_id]["unlockDesc"])[1])


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
    if "score" not in state:
        state["score"] = {}
    if "badge" not in state:
        state["badge"] = {}
    config = _config(activity_id)
    for badge, tier_id in _badge_tiers(config):
        if tier_id not in state["badge"]:
            target = _badge_target(config, badge, tier_id)
            state["badge"][tier_id] = {"status": BADGE_IN_PROGRESS, "missionProgress": [0, target]}


def _battle_score(config, summary):
    score = Battle(None, None, summary).extra().get(SCORE_KEY)
    return min(score, config["constData"]["stageScoreDisplayLimit"]) if type(score) is int and score > 0 else 0


def _own_battle(attempt):
    activity_id = side_story_battle_activity(attempt)
    return activity_id if activity_id in ACTIVITY_IDS else None


def _judge(player_data, attempt, summary):
    """The client always reports three stars; the rank decides what counts as a clear, also after a lost battle."""
    activity_id = _own_battle(attempt)
    if activity_id is None:
        return None
    config = _config(activity_id)
    rank = _rank(config, attempt["stageId"], _battle_score(config, summary))
    return COMPLETE if rank >= RANKS.index(config["constData"]["rankUnlockNextStage"]) else FAILED


def _best(state, zone_id, stage_id):
    zones = state["score"]
    return zones[zone_id][stage_id] if zone_id in zones and stage_id in zones[zone_id] else None


def _update_badges(state, config, battle):
    """Bring every locked badge up to date; the ids of those it unlocks."""
    total = sum(score for _, zone in state["score"] for _, score in zone)
    unlocked = []
    for badge, tier_id in _badge_tiers(config):
        record = state["badge"][tier_id]
        if record["status"] == BADGE_UNLOCKED:
            continue
        current, target = record["missionProgress"].copy()
        if badge["badgeType"] == "ULTIMATE":
            value = total
        elif badge["badgeType"] == "COMMON":
            value = current + COUNT_BADGES[tier_id](battle)
        else:
            stages, rank = _rank_badge(config, badge, tier_id)
            value = sum(_rank(config, stage_id, _best(state, badge["scoreZone"], stage_id)) >= rank for stage_id in stages)
        if min(value, target) != current:
            record["missionProgress"] = [min(value, target), target]
        if value >= target:
            record["status"] = BADGE_UNLOCKED
            unlocked.append(tier_id)
    return unlocked


def _award_medals(player_data, activity_id, timestamp):
    state, config = player_data["activity"][ACTIVITY_TYPE][activity_id], _config(activity_id)
    own = {medal_id for _, medal_id in const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"]}
    claimed = set(state["milestone"]["got"].copy())
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["medalId"] not in own:
            continue
        if rule["template"] == ALL_BADGES_MEDAL:
            met = all(record["status"] == BADGE_UNLOCKED for _, record in state["badge"])
        else:
            met = rule["template"] == REWARD_MEDAL and any(
                row["mileStoneId"] in claimed and row["reward"]["id"] == rule["unlockParam"][1]
                for _, row in config["milestoneList"]
            )
        if met:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


def _score_battle(player_data, attempt, summary, response, first_complete):
    activity_id = _own_battle(attempt)
    if activity_id is None:
        return
    timestamp = int(faketime())
    refresh(player_data, activity_id, timestamp)
    state, config = player_data["activity"][ACTIVITY_TYPE][activity_id], _config(activity_id)
    stage_id = attempt["stageId"]
    stage = config["stageAdditionDataDict"][stage_id]
    zone_id = stage["zoneId"]
    score, previous = _battle_score(config, summary), _best(state, zone_id, stage_id)
    if previous is None or score > previous:
        if zone_id not in state["score"]:
            state["score"][zone_id] = {}
        state["score"][zone_id][stage_id] = score

    before, after = _rank(config, stage_id, previous), _rank(config, stage_id, score)
    gained = sum(
        level["coinCnt"] for _, level in stage["rankRewardData"]["rankRewardLevelDatas"]
        if level["coinCnt"] > 0 and before < RANKS.index(level["rank"]) <= after
    )
    points = state["milestone"]["point"]
    if gained:
        state["milestone"]["point"] = points + gained
    response.update(
        score=score, prevHighestScore=previous or 0, milestoneBefore=points, milestoneAdd=gained,
        isMileStoneMax=points >= config["milestoneList"][-1]["needPointCnt"],
        unlockBadgeList=_update_badges(state, config, Battle(player_data, attempt, summary)),
    )
    _award_medals(player_data, activity_id, timestamp)


def _milestones(activity_id):
    return {
        row["mileStoneId"]: (row["needPointCnt"], [row["reward"].copy()])
        for _, row in _config(activity_id)["milestoneList"]
    }


@router.post("/activity/arcade/battleStart")
@player_data_decorator
async def activity_arcade_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        activity_id = payload.get("activityId")
        if activity_id not in ACTIVITY_IDS or payload.get("stageId") not in _config(activity_id)["stageAdditionDataDict"]:
            return battle_error("Stage is unavailable for battle")
        return battle_start(player_data, payload)
    return {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
        "apFailReturn": 0,
        "isApProtect": 0,
        "inApProtectPeriod": false,
        "notifyPowerScoreNotEnoughIfFailed": false,
    }


@router.post("/activity/arcade/battleFinish")
@player_data_decorator
async def activity_arcade_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        return battle_finish(player_data, payload)

    log_battle_log_if_necessary(player_data, payload["data"])

    return {
        "result": 0,
        "apFailReturn": 0,
        "expScale": 0,
        "goldScale": 0,
        "rewards": [],
        "firstRewards": [],
        "unlockStages": [],
        "unusualRewards": [],
        "additionalRewards": [],
        "furnitureRewards": [],
        "alert": [],
        "suggestFriend": false,
        "pryResult": [],
        "score": 999999,
        "prevHighestScore": 999999,
        "milestoneBefore": 0,
        "milestoneAdd": 0,
        "isMileStoneMax": false,
        "unlockBadgeList": [],
    }


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    battle_judged=_judge, battle_counted=_score_battle,
    milestones=MilestonePlay(rows=_milestones, claimed=_award_medals),
)
