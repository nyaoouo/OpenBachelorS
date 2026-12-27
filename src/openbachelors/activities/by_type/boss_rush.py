"""引航者试炼: stages paid by finished waves, relics (遏制单元), missions of the battles and the reward track (试炼之路)."""
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request

from ...char_build.equipment import battle_member_definition
from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ...const.json_const import false, true
from ...content.requests import json_payload, refused, require_opening_missions
from ...medals.activity import award_opening_side_story_medal
from ...medals.activity_battle import simple_token_count
from ...mission.missions import refresh_opening_missions
from ...quest.battle import battle_finish, battle_start
from ...quest.stage import BATTLE_ATTEMPT_KEY, FAILED, PASSED, battle_error
from ...registry import Entry, Registry
from ...side_story.events import (
    refresh_side_story_entry, side_story_battle_activity, side_story_can_enter, side_story_rewards_open,
)
from ...side_story.reopen import ACTIVITY_TYPES
from ...stages.battle_facts import Battle
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import MilestonePlay, MissionPlay, SideStoryPlay


ACTIVITY_TYPE = "BOSS_RUSH"
ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
# entry of the report's extraBattleInfo, one for every finished boss wave
WAVE_KEY = "SIMPLE,trap_091_brctrl,bossrush_finished_wave"
WAVE_PRESENCE = "CURRENT_BOSS_WAVE"
NO_RELIC = ""  # nothing selected; the client sends null for it
MISSION_PROGRESS = "opening_boss_rush_missions"  # extra save: activity id -> mission id -> count
MISSION_MEDAL = "MissionCompleteSome"
STAGE_MEDAL = "PassStageWithBossRush"

router = APIRouter()
opening_router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _state(player_data, activity_id):
    return player_data["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = _state(player_data, activity_id)
    if "milestone" not in state:
        state["milestone"] = {"point": 0, "got": []}
    if "relic" not in state:
        defaults = _config(activity_id)["constData"]["defaultRelictList"].copy()
        state["relic"] = {
            "token": {"current": 0, "total": 0}, "level": {relic_id: 1 for relic_id in defaults}, "select": NO_RELIC,
        }
    if "best" not in state:
        state["best"] = {}


def _relic_ids(activity_id):
    return [relic["relicId"] for _, relic in _config(activity_id)["relicList"]]


def _item_allowed(activity_id, reward):
    const = _config(activity_id)["constData"]
    return reward["count"] > 0 and reward["id"] in (
        const["milestonePointId"], const["relicUpgradeItemId"], *_relic_ids(activity_id),
    )


def _grant_item(player_data, activity_id, reward):
    state, const = _state(player_data, activity_id), _config(activity_id)["constData"]
    if reward["id"] == const["milestonePointId"]:
        state["milestone"]["point"] += reward["count"]
    elif reward["id"] == const["relicUpgradeItemId"]:
        state["relic"]["token"]["current"] += reward["count"]
        state["relic"]["token"]["total"] += reward["count"]
    elif reward["id"] not in state["relic"]["level"]:
        state["relic"]["level"][reward["id"]] = 1


def _drops(config, stage_id, waves, drop_type):
    return [
        {"type": row["type"], "id": row["id"], "count": row["dropCount"]}
        for _, row in config["stageDropDataMap"][stage_id][str(waves)]["displayDetailRewards"]
        if row["dropType"] == drop_type and row["dropCount"] > 0
    ]


def _total_tokens(config):
    token_id = config["constData"]["relicUpgradeItemId"]
    return sum(
        reward["count"] for stage_id, rows in config["stageDropDataMap"] for waves, _ in rows
        for reward in _drops(config, stage_id, waves, "ONCE") if reward["id"] == token_id
    )


def _total_waves(config, stage_id):
    return max(int(waves) for waves, _ in config["stageDropDataMap"][stage_id])


def _finished_waves(config, attempt, battle):
    """A won battle finished every wave, a lost one never the last."""
    total = _total_waves(config, attempt["stageId"])
    if attempt["completeState"] >= PASSED:
        return total
    count = battle.extra().get(WAVE_KEY)
    return min(count, total - 1) if type(count) is int and count > 0 else 0


@dataclass(frozen=True, kw_only=True)
class Condition(Entry):
    """What a mission counts in a battle; `id` is its template and templateType."""

    # After a qualifying battle, pass the remaining condition parameters in table order.
    count: Callable[..., int]
    # A limit is met by one qualifying clear, even when the allowed count is zero.
    at_most: bool = False


def _operator_total(rows):
    return sum(count for char_id, count in rows if char_id.startswith("char_"))


def _skills(battle, name=None):
    rows = battle.stats.get("skillTrigStats")
    allowed = set(name.split("^")) if name and name != "ALL" else None
    return _operator_total(
        (row["Key"]["charId"], row["Value"]) for row in (rows if isinstance(rows, list) else ())
        if isinstance(row, dict) and isinstance(row.get("Key"), dict) and isinstance(row["Key"].get("charId"), str)
        and (allowed is None or row["Key"].get("skillId") in allowed)
        and type(row.get("Value")) is int and row["Value"] > 0
    )


def _deployments(battle):
    return _operator_total((unit, count) for (unit, counter), count in battle.chars.items() if counter == "SPAWN")


def _kills(battle):
    count = battle.summary.get("killCnt")
    return count if type(count) is int and count > 0 else 0


def _unit_deployments(battle, name):
    return battle.chars[(name, "SPAWN")]


def _in_faction(unit, factions):
    row = battle_member_definition(unit)
    if not row or not unit.startswith("char_"):
        return False
    powers = [row, *(row["subPower"].copy() if row["subPower"] else ())]
    return any(power[key] in factions for power in powers for key in ("nationId", "groupId", "teamId"))


def _faction_deployments(battle, name):
    factions = name.split("^")
    return sum(count for (unit, counter), count in battle.chars.items()
               if counter == "SPAWN" and _in_faction(unit, factions))


def _profession_kills(battle, name):
    professions = name.split("^")
    return sum(
        count for key, count in battle.extra().items()
        if key.startswith("KILL_COUNT,char_") and type(count) is int and count > 0
        and (row := battle_member_definition(key.split(",", 1)[1])) and row["profession"] in professions
    )


def _profession_deployments(battle, name):
    return sum(
        count for (unit, counter), count in battle.chars.items()
        if counter == "SPAWN" and (row := battle_member_definition(unit)) and row["profession"] in name.split("^")
    )


def _events(battle, name):
    return simple_token_count(battle.extra(), name, missing=0) or 0


def _operator_events(battle, event):
    for key, count in battle.extra().items():
        parts = key.split(",")
        if len(parts) == 3 and parts[0] == "SIMPLE" and parts[1].startswith("char_") and parts[2] == event:
            if type(count) is int and count > 0:
                yield parts[1], count


def _faction_events(battle, name, event):
    factions = name.split("^")
    return sum(count for unit, count in _operator_events(battle, event) if _in_faction(unit, factions))


def _members_reaching_count(battle, event, minimum):
    return sum(count >= int(minimum) for _, count in _operator_events(battle, event))


def _definitions(char_ids):
    return [row for char_id in char_ids if (row := battle_member_definition(char_id)) is not None]


def _tagged_members(battle, name):
    return sum(name in row["tagList"].copy() for row in _definitions(battle.attempt["bossRush"]["chosen"]))


def _profession_members(battle, name):
    squad = battle.attempt["bossRush"]
    return sum(row["profession"] in name.split("^") for row in _definitions(squad["chosen"] + squad["fixed"]))


def _professions(battle):
    squad = battle.attempt["bossRush"]
    return len({row["profession"] for row in _definitions(squad["chosen"] + squad["fixed"])})


def _wave_presence(battle, *, every):
    """A deployed operator also counts when carried over to the next wave."""
    seen = {
        (parts[1], parts[2]) for key, count in battle.extra().items()
        if len(parts := key.split(",")) == 4 and parts[3] == WAVE_PRESENCE and type(count) is int and count > 0
    }
    if not seen:
        return 0
    config, squad = _config(side_story_battle_activity(battle.attempt)), battle.attempt["bossRush"]
    waves = range(1, _total_waves(config, battle.attempt["stageId"]) + 1)
    return sum(
        all((char_id, str(wave)) in seen for wave in waves) == every
        for char_id in squad["chosen"] + squad["fixed"]
    )


def _one_life_left(battle):
    left = battle.summary["leftHp"] if "leftHp" in battle.summary else battle.stats.get("leftHp")
    return int(str(left) == "1")


CONDITIONS: Registry[Condition] = Registry("boss-rush-conditions", lambda: (
    Condition(id="StageWithCondition:1", count=_skills),
    Condition(id="StageWithCondition:2", count=_deployments),
    Condition(id="StageWithEnemyKill:5", count=_kills),
    Condition(id="CompleteStageCondition:0", count=_skills),
    Condition(id="CompleteStageCondition:2", count=_unit_deployments),
    Condition(id="CompleteStageCondition:10", count=_events),
    Condition(id="CompleteStageCondition:16", count=_faction_deployments),
    Condition(id="CompleteStageCondition:17", count=_tagged_members),
    Condition(id="CompleteStageCondition:18", count=_faction_events),
    Condition(id="CompleteStageWithRelic:0", count=_deployments),
    Condition(id="CompleteStageWithRelic:1", count=_profession_kills),
    Condition(id="CompleteStageWithRelic:2", count=_events),
    Condition(id="CompleteStageWithRelic:3", count=_professions),
    Condition(id="CompleteStageWithRelic:4", count=_profession_members),
    Condition(id="CompleteStageWithRelic:5", count=lambda battle: _wave_presence(battle, every=True)),
    Condition(id="CompleteStageWithRelic:6", count=_members_reaching_count),
    Condition(id="CompleteStageWithRelic:7", count=_skills),
    Condition(id="CompleteStageWithRelic:8", count=_profession_members, at_most=True),
    Condition(id="CompleteStageWithRelic:9", count=_profession_deployments),
    Condition(id="CompleteStageWithRelic:10", count=lambda battle: _wave_presence(battle, every=False)),
    Condition(id="CompleteStageWithRelic:11", count=_one_life_left),
))
# The other templates ask for one battle that reaches the target.
SUMMED_TEMPLATES = ("StageWithCondition", "StageWithEnemyKill")


def _condition(rule):
    return CONDITIONS.get(f"{rule['template']}:{rule['templateType']}")


def _mission_params(rule):
    """Stage ids, lowest clear state, relic, counter arguments and target of a mission."""
    template, (_, *params) = rule["template"], rule["param"].copy()
    state, relic_id = FAILED, None
    if template == "StageWithEnemyKill" and len(params) > 2:
        stages, *rest, state = params
    elif template == "CompleteStageCondition":
        state, stages, *rest = params
    elif template == "CompleteStageWithRelic":
        state, (stages, relic_id, *rest) = PASSED, params
    else:
        stages, *rest = params
    # The first number is the target. A later number can be a per-operator threshold.
    target = next(value for value in rest if value.isdigit())
    rest.remove(target)
    return stages.split("^"), int(state), relic_id, rest, int(target)


def _count_missions(player_data, activity_id, battle):
    attempt = battle.attempt
    progress = player_data.extra_save.save_obj.setdefault(MISSION_PROGRESS, {}).setdefault(activity_id, {})
    for _, rule in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        if rule["missionGroup"] != activity_id or (condition := _condition(rule)) is None:
            continue
        stages, state, relic_id, args, target = _mission_params(rule)
        if (
            attempt["stageId"] not in stages or attempt["completeState"] < state
            or (relic_id is not None and attempt["bossRush"]["relicId"] != relic_id)
        ):
            continue
        count, before = condition.count(battle, *args), progress.get(rule["id"], 0)
        if condition.at_most:
            count = int(count <= target)
        progress[rule["id"]] = before + count if rule["template"] in SUMMED_TEMPLATES else max(before, count)


def _mission_progress(player_data, rule, activity_id, stages):
    if (condition := _condition(rule)) is None:
        return None
    progress = player_data.extra_save.save_obj.get(MISSION_PROGRESS, {}).get(activity_id, {})
    target = 1 if condition.at_most else _mission_params(rule)[-1]
    return target, progress.get(rule["id"], 0)


def _award_medals(player_data, activity_id, timestamp, attempt=None):
    missions, stages = player_data["mission"]["missions"], player_data["dungeon"]["stages"]
    claims = missions["ACTIVITY"] if "ACTIVITY" in missions else {}
    own = {medal_id for _, medal_id in const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"]}
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["medalId"] not in own:
            continue
        params = rule["unlockParam"].copy()
        if rule["template"] == MISSION_MEDAL:
            claimed = [mission_id in claims and claims[mission_id]["state"] == 3 for mission_id in params[0].split(";")]
            met = sum(claimed) >= int(params[1])
        else:
            state, stage_id, _ = params
            met = rule["template"] == STAGE_MEDAL and stage_id in stages and stages[stage_id]["state"] >= int(state)
        if met:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id, attempt=attempt)


def _missions_claimed(player_data, activity_id):
    _award_medals(player_data, activity_id, int(faketime()))


def _settle_battle(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS:
        return
    timestamp = int(faketime())
    refresh(player_data, activity_id, timestamp)
    state, config, stage_id = _state(player_data, activity_id), _config(activity_id), attempt["stageId"]
    battle = Battle(player_data, attempt, summary)
    waves = _finished_waves(config, attempt, battle)
    if waves > (state["best"][stage_id] if stage_id in state["best"] else 0):
        state["best"][stage_id] = waves

    points = state["milestone"]["point"]
    rewards = _drops(config, stage_id, waves, "NORMAL")
    first_rewards = _drops(config, stage_id, waves, "ONCE") if attempt.get("firstClear") else []
    for reward in rewards + first_rewards:
        _grant_item(player_data, activity_id, reward)
    response["rewards"] += rewards
    response["firstRewards"] += first_rewards
    token_id = config["constData"]["relicUpgradeItemId"]
    response.update(
        wave=waves, milestoneBefore=points, milestoneAdd=state["milestone"]["point"] - points,
        isMilestoneMax=state["milestone"]["point"] >= config["mileStoneList"][-1]["needPointCnt"],
        tokenAdd=sum(reward["count"] for reward in first_rewards if reward["id"] == token_id),
        isTokenMax=state["relic"]["token"]["total"] >= _total_tokens(config),
    )
    _count_missions(player_data, activity_id, battle)
    if attempt["completeState"] == FAILED:
        # The core refreshes the missions only after a won battle.
        refresh_opening_missions(player_data)
    _award_medals(player_data, activity_id, timestamp, attempt)


def _milestones(activity_id):
    return {
        row["mileStoneId"]: (row["needPointCnt"], [row["rewardItem"].copy()])
        for _, row in _config(activity_id)["mileStoneList"]
    }


def _squad(player_data, config, team_id, relic_id, payload):
    """What the missions ask about the squad; the request leaves the team's fixed operators out."""
    chars, chosen = player_data["troop"]["chars"], []
    for slot in payload.get("ownSlots") or ():
        inst_id = str(slot["charInstId"])
        if inst_id in chars:
            chosen.append(slot.get("currentTmpl") or chars[inst_id]["charId"])
    assist = payload.get("assistFriend") or {}
    support, index = assist.get("assistCharList") or [], assist.get("assistSlotIndex", 0)
    if type(index) is int and 0 <= index < len(support) and support[index]:
        chosen.append(support[index]["charId"])
    fixed = config["teamDataMap"][team_id]["charIdList"].copy() if team_id is not None else []
    return {"relicId": relic_id, "chosen": chosen, "fixed": fixed}


@router.post("/activity/bossRush/battleStart")
@player_data_decorator
async def activity_bossRush_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    if player_data.is_opening:
        activity_id, stage_id = payload.get("activityId"), payload.get("stageId")
        team_id = payload.get("teamId") or None
        if activity_id not in ACTIVITY_IDS or stage_id not in _config(activity_id)["stageAdditionDataMap"]:
            return battle_error("Stage is unavailable for battle")
        config = _config(activity_id)
        if team_id not in (config["stageAdditionDataMap"][stage_id]["teamIdList"].copy() or [None]):
            return battle_error("Team is unavailable for this stage")
        response = battle_start(player_data, {**payload, "squad": {"slots": payload.get("ownSlots") or []}})
        if response["result"] == 0:
            # Also when an unfinished battle starts again, with another squad.
            relic_id = _state(player_data, activity_id)["relic"]["select"]
            attempt = player_data.extra_save.save_obj[BATTLE_ATTEMPT_KEY]
            attempt["bossRush"] = _squad(player_data, config, team_id, relic_id, payload)
        return response
    return {
        "result": 0,
        "battleId": "00000000-0000-0000-0000-000000000000",
        "apFailReturn": 0,
        "isApProtect": 0,
        "inApProtectPeriod": false,
        "notifyPowerScoreNotEnoughIfFailed": false,
    }


@router.post("/activity/bossRush/battleFinish")
@player_data_decorator
async def activity_bossRush_battleFinish(player_data, request: Request):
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
        "wave": 3,
        "milestoneBefore": 0,
        "milestoneAdd": 0,
        "isMilestoneMax": true,
        "tokenAdd": 0,
        "isTokenMax": true,
    }


def _open_relics(player_data, activity_id):
    timestamp = int(faketime())
    if (
        activity_id not in ACTIVITY_IDS or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        raise refused("当前活动未开放")
    refresh_side_story_entry(player_data, timestamp)
    return _state(player_data, activity_id)["relic"]


@router.post("/activity/bossRush/relicSelect")
@player_data_decorator
async def activity_bossRush_relicSelect(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, relic_id = payload.get("activityId"), payload.get("relicId") or NO_RELIC
    if player_data.is_opening:
        relic = _open_relics(player_data, activity_id)
        if relic_id != NO_RELIC and relic_id not in relic["level"]:
            raise refused("遏制单元尚未解锁")
    else:
        relic = _state(player_data, activity_id)["relic"]
    relic["select"] = relic_id
    return {}


@opening_router.post("/activity/bossRush/relicUpgrade")
@player_data_decorator
async def activity_bossRush_relicUpgrade(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, relic_id = payload.get("activityId"), payload.get("relicId")
    relic = _open_relics(player_data, activity_id)
    if relic_id not in relic["level"]:
        raise refused("遏制单元尚未解锁")
    levels = _config(activity_id)["relicLevelInfoDataMap"][relic_id]["levelInfos"]
    level = str(relic["level"][relic_id] + 1)
    if level not in levels or relic["token"]["current"] < levels[level]["needItemCount"]:
        raise refused("遏制单元已满级，或数据黑盒不足")
    relic["token"]["current"] -= levels[level]["needItemCount"]
    relic["level"][relic_id] += 1
    return {}


router.include_router(opening_router)

ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None, battle_counted=_settle_battle,
    missions=MissionPlay(
        progress=_mission_progress, item_allowed=_item_allowed, grant_item=_grant_item, claimed=_missions_claimed,
    ),
    milestones=MilestonePlay(rows=_milestones),
)
