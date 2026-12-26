"""COLLECTION 限时任务: mission points unlock rewards at cumulative thresholds."""
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache, cached_property

from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE
from ...mission.missions import OPENING_COUNTERS, mission_progress
from ...registry import Entry, Registry
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import grant, open_state, rewards_supported, saved_state, table_row


ACTIVITY_TYPE = "COLLECTION"
BASELINES = "opening_collection_baselines"
OPEN, CLAIMED = 2, 3
router = APIRouter()


def _reward(row):
    return {"type": row["itemType"], "id": row["itemId"], "count": row["itemCnt"]}


@cache
def _missions(activity_id):
    table = const_json_loader[ACTIVITY_TABLE]
    group = next(group for _, group in table["missionGroup"] if group["id"] == activity_id)
    rules = {row["id"]: row.copy() for _, row in table["missionData"] if row["missionGroup"] == activity_id}
    return {key: rules[key] for _, key in group["missionIds"]}


def supported(activity_id: str) -> bool:
    try:
        rows = table_row(ACTIVITY_TYPE, activity_id)["collections"]
        tokens = {row["pointId"] for row in rows}
        return (
            rewards_supported([_reward(row) for row in rows])
            and all(type(row["id"]) is int and type(row["pointCnt"]) is int for row in rows)
            and all(
                item["type"] == "ACTIVITY_ITEM" and item["id"] in tokens and item["count"] > 0
                for rule in _missions(activity_id).values() for item in rule["rewards"]
            )
        )
    except (AttributeError, KeyError, StopIteration, TypeError, ValueError):
        return False


@dataclass(frozen=True, kw_only=True)
class Condition(Entry):
    """A collection mission template and its source in the account."""

    # At mission refresh: (progress, rule) -> target and cumulative value or matching operator IDs.
    read: Callable


class Progress:
    """Account counters and a single roster snapshot for the current refresh."""

    def __init__(self, player_data):
        self.player_data = player_data
        self.total = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})

    def regular(self, rule):
        return int(rule["param"][-1]), self.total.get(rule["template"], 0)

    def credit(self, rule):
        return int(rule["param"][1]), self.total.get("CreditSpent", 0)

    def clears(self, rule):
        _, target, *stars = rule["param"]
        return int(target), self.total.get(f"CompleteStageAnyType:{stars[0] if stars else 2}", 0)

    def daily(self, rule):
        _, category, target = rule["param"]
        return int(target), self.total.get(f"CompleteDailyStage:{category}", 0)

    def kills(self, rule):
        return int(rule["param"][1]), self.total.get("EnemyKillInAnyStage", 0)

    def manufactured(self, rule):
        _, target, item_id = rule["param"]
        return int(target), self.total.get(f"ManufactureItem:{item_id}", 0)

    @cached_property
    def roster(self):
        characters = const_json_loader[CHARACTER_TABLE]
        return [
            (characters[char["charId"]]["rarity"], char)
            for char in self.player_data["troop"]["chars"].copy().values()
        ]

    def operators(self, rule):
        _, _, target, stars, rank, *levels = rule["param"]
        required = int(rank), int(levels[0]) if levels else 1
        matched = set()
        for rarity, char in self.roster:
            if rarity != f"TIER_{stars}":
                continue
            if rule["template"] == "ActUpgradeSkill":
                met = char["mainSkillLvl"] >= required[0]
            else:
                met = (char["evolvePhase"], char["level"]) >= required
            if met:
                matched.add(char["charId"])
        return int(target), matched

    def roguelike(self, rule):
        from ...modes.rlv2.medals import ROGUELIKE_MEDAL_RECORD

        runs = self.player_data.extra_save.save_obj.get(ROGUELIKE_MEDAL_RECORD, {}).values()
        if rule["template"] == "Rlv2RecruitChar":
            value = sum(run.get("counts", {}).get("Rlv2Recruit", 0) for run in runs)
        else:
            value = sum(sum(run.get("zones", {}).values()) for run in runs)
        return int(rule["param"][1]), value

    def endings(self, rule):
        _, theme, mode, target = rule["param"]
        rogue = self.player_data["rlv2"]
        if "outer" not in rogue or theme not in rogue["outer"]:
            return int(target), 0
        progress = rogue["outer"][theme]
        record = progress["record"].copy() if "record" in progress else {}
        return int(target), sum(record.get("endingCnt", {}).get(mode, {}).values())

    def races(self, rule):
        from ...modes.sandbox_perm.sandbox_1.progress import PROGRESS_KEY

        counters = self.player_data.extra_save.save_obj.get(PROGRESS_KEY, {}).get("crafting", {})
        return int(rule["param"][2]), counters.get("races", 0)


CONDITIONS: Registry[Condition] = Registry("collection-conditions", lambda: (
    Condition(id="CostAp:0", read=Progress.regular),
    Condition(id="NormalGacha:0", read=Progress.regular),
    Condition(id="DeliveryOrder:1", read=Progress.regular),
    Condition(id="RecoverCharBaseAp:0", read=Progress.regular),
    Condition(id="GainIntimacy:0", read=Progress.regular),
    Condition(id="SendClue:0", read=Progress.regular),
    Condition(id="StartInfoShare:1", read=Progress.regular),
    Condition(id="BuyShopItem:3", read=Progress.credit),
    Condition(id="ManufactureItem:0", read=Progress.manufactured),
    Condition(id="CompleteStageAnyType:0", read=Progress.clears),
    Condition(id="CompleteMainStage:0", read=Progress.regular),
    Condition(id="CompleteDailyStage:1", read=Progress.daily),
    Condition(id="EnemyKillInAnyStage:0", read=Progress.kills),
    Condition(id="StageWithEnemyKill:1", read=Progress.kills),
    Condition(id="ActEvolveChar:0", read=Progress.operators),
    Condition(id="ActUpgradeChar:0", read=Progress.operators),
    Condition(id="ActUpgradeSkill:0", read=Progress.operators),
    Condition(id="Rlv2RecruitChar:0", read=Progress.roguelike),
    Condition(id="Rlv2PassZone:0", read=Progress.roguelike),
    Condition(id="Rlv2PassEnding:0", read=Progress.endings),
    Condition(id="SandboxFinishRacing:0", read=Progress.races),
))


def _condition(rule):
    return CONDITIONS.get(f"{rule['template']}:{rule['templateType']}")


def _credit_daily(player_data, state, rows):
    """Move points paid by the daily reward ladder out of inventory exactly once."""
    inventory = player_data["inventory"]
    for token in dict.fromkeys(row["pointId"] for row in rows):
        if token not in state["point"]:
            state["point"][token] = 0
        if token in inventory:
            state["point"][token] += inventory[token]
            del inventory[token]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    rows = table_row(ACTIVITY_TYPE, activity_id)["collections"]
    if "point" not in state:
        state["point"] = {}
    if "history" not in state:
        state["history"] = {}
    _credit_daily(player_data, state, rows)

    missions = player_data["mission"]["missions"]
    if "ACTIVITY" not in missions:
        missions["ACTIVITY"] = {}
    bucket = missions["ACTIVITY"]
    baseline = player_data.extra_save.save_obj.setdefault(BASELINES, {}).setdefault(activity_id, {})
    progress = Progress(player_data)
    for key, rule in _missions(activity_id).items():
        if key in bucket and bucket[key]["state"] == CLAIMED:
            continue
        condition = _condition(rule)
        if condition is None:
            log_unsupported(f"activity-mission:{key}", f"限时任务「{rule['description']}」缺少可用的进度记录。")
            continue
        target, current = condition.read(progress, rule)
        previous = bucket[key]["progress"][0]["value"] if key in bucket else 0
        if isinstance(current, set):
            # Remember each operator even if removed and later obtained again.
            seen = baseline.setdefault(key, sorted(current))
            fresh = current.difference(seen)
            seen.extend(sorted(fresh))
            value = previous + len(fresh)
        else:
            value = current - baseline.setdefault(key, current)
        if key not in bucket or previous < min(target, value):
            bucket[key] = mission_progress(OPEN, target, max(previous, value))


def claim(player_data, mission_ids):
    from .. import live_activities

    timestamp, items = int(faketime()), []
    for activity, activity_id in live_activities(timestamp):
        if activity.id != ACTIVITY_TYPE:
            continue
        rules = _missions(activity_id)
        if not any(key in rules for key in mission_ids):
            continue
        refresh(player_data, activity_id, timestamp)
        bucket = player_data["mission"]["missions"]["ACTIVITY"]
        points = player_data["activity"][ACTIVITY_TYPE][activity_id]["point"]
        for key in mission_ids:
            if key not in rules or key not in bucket or bucket[key]["state"] != OPEN:
                continue
            progress = bucket[key]["progress"][0]
            if progress["value"] < progress["target"]:
                continue
            for reward in rules[key]["rewards"]:
                points[reward["id"]] += reward["count"]
                items.append(reward.copy())
            bucket[key]["state"] = CLAIMED
    return items


def _claim_rewards(player_data, activity_id, index=None):
    timestamp = int(faketime())
    state = open_state(player_data, ACTIVITY_TYPE, supported, activity_id, timestamp)
    if state is None:
        return {"items": []}
    refresh(player_data, activity_id, timestamp)
    data = table_row(ACTIVITY_TYPE, activity_id)
    rewards = []
    for row in data["collections"]:
        key = str(row["id"])
        if index is not None and row["id"] != index:
            continue
        if key in state["history"] or state["point"][row["pointId"]] < row["pointCnt"]:
            continue
        state["history"][key] = {"ts": str(timestamp)}
        rewards.append(_reward(row))
    return {"items": grant(player_data, rewards, data.get("apSupplyOutOfDateDict") or {})}


@router.post("/activity/getActivityCollectionReward")
@player_data_decorator
async def activity_getActivityCollectionReward(player_data, request: Request):
    payload = await request.json()
    return _claim_rewards(player_data, payload["activityId"], payload["index"])


@router.post("/activity/getAllActivityCollectionReward")
@player_data_decorator
async def activity_getAllActivityCollectionReward(player_data, request: Request):
    return _claim_rewards(player_data, (await request.json())["activityId"])


ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, claim_missions=claim, router=router)
