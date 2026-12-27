"""COLLECTION 限时任务: mission points unlock rewards at cumulative thresholds."""
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache, cached_property

from fastapi import APIRouter, Request

from ...const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from ...mission.missions import MISSION_TABLE, OPENING_COUNTERS, mission_progress
from ...registry import Entry, Registry
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import player_data_decorator
from ..base import Activity
from ..common import grant, open_state, rewards_supported, saved_state, support_probe, table_row


ACTIVITY_TYPE = "COLLECTION"
BASELINES = "opening_collection_baselines"
RUN_TOTALS = "opening_collection_runs"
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


@support_probe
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
    except StopIteration:
        return False


@dataclass(frozen=True, kw_only=True)
class Condition(Entry):
    """A collection mission template and its source in the account."""

    # At mission refresh: (progress, rule) -> target and cumulative value or matching operator IDs, None to hide it.
    read: Callable


def _settled(player_data, activity_id, brief, facts):
    """Retain only counts evidenced by the finished run, before its facts disappear."""
    from ...modes.rlv2.medals import passed_zones, recruited
    from ...modes.rlv2.progress import ORDINARY_MODES
    from ...modes.rlv2.seed_mode import typed_seed

    rules = [
        row for row in _missions(activity_id).values()
        if row["template"].startswith("Rlv2") or row["template"] == "BattleFinishWithChar"
    ]
    if not rules:
        return
    subjects = {param for rule in rules for param in rule["param"]}
    theme = brief["theme"]
    detail = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme]
    if not (
        brief["mode"] in ORDINARY_MODES and not brief["predefined"]
        or brief["mode"] == "MONTH_TEAM" and brief["predefined"] in detail["monthSquad"]
    ):
        return
    totals = player_data.extra_save.save_obj.setdefault(RUN_TOTALS, {}).setdefault(activity_id, {})
    earned = Counter()
    for fact in facts:
        kind = fact["kind"]
        if kind == "battle_finish":
            if fact["won"]:
                earned["perfect"] += int(fact.get("perfect") is True)
                for char_id in subjects.intersection(fact.get("squad", ())):
                    earned[f"squad:{char_id}"] += 1
            for enemy, count in fact.get("enemyKills", {}).items():
                if enemy in subjects:
                    earned[f"kill:{theme}:{enemy}"] += count
        elif kind == "node_enter" and fact["nodeType"] in subjects:
            earned[f"node:{fact['nodeType']}"] += 1
        elif kind == "recruit" and not fact["isUpgrade"] and fact["charId"] in subjects:
            earned[f"recruit:{theme}:{fact['charId']}"] += 1
        elif kind == "yan_copper_redraw" and fact.get("frozen"):
            earned[f"freeze:{theme}"] += 1
        elif kind == "item_gain" and fact["itemId"] in detail["items"]:
            item_type = detail["items"][fact["itemId"]]["type"]
            if item_type in subjects:
                earned[f"item:{item_type}"] += 1
    if typed_seed(brief):
        # The record of the medals, which counts these for every other run, leaves such a run out.
        earned["typed:recruits"] += recruited(facts)
        earned["typed:zones"] += len(passed_zones(detail, brief, facts))
    for key, delta in earned.items():
        totals[key] = totals.get(key, 0) + delta


class Progress:
    """Account counters and a single roster snapshot for the current refresh."""

    def __init__(self, player_data, activity_id):
        self.player_data = player_data
        extra = player_data.extra_save.save_obj
        self.total = extra.get(OPENING_COUNTERS, {}).get("total", {})
        self.runs = extra.get(RUN_TOTALS, {}).get(activity_id, {})

    def regular(self, rule):
        return int(rule["param"][-1]), self.total.get(rule["template"], 0)

    def credit(self, rule):
        return int(rule["param"][1]), self.total.get("CreditSpent", 0)

    def experience(self, rule):
        return int(rule["param"][1]), self.total.get("OperatorExp", 0)

    def campaign(self, rule):
        return int(rule["param"][1]), self.total.get("CampaignKills", 0)

    def stages(self, rule):
        return int(rule["param"][1]), self.total.get("CompleteStageAnyType:2", 0) + self.total.get("CampaignClears", 0)

    def squad(self, rule):
        _, char_id, target, _ = rule["param"]
        value = self.total.get(f"BattleFinishWithChar:{char_id}", 0) + self.runs.get(f"squad:{char_id}", 0)
        return int(target), value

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
            value = sum(run.get("counts", {}).get("Rlv2Recruit", 0) for run in runs) + self.runs.get("typed:recruits", 0)
        else:
            value = sum(sum(run.get("zones", {}).values()) for run in runs) + self.runs.get("typed:zones", 0)
        return int(rule["param"][1]), value

    def endings(self, rule):
        _, theme, mode, target = rule["param"]
        rogue = self.player_data["rlv2"]
        if "outer" not in rogue or theme not in rogue["outer"]:
            return int(target), 0
        progress = rogue["outer"][theme]
        record = progress["record"].copy() if "record" in progress else {}
        return int(target), sum(record.get("endingCnt", {}).get(mode, {}).values())

    def perfect(self, rule):
        return int(rule["param"][1]), self.runs.get("perfect", 0)

    def frozen(self, rule):
        _, theme, target = rule["param"]
        return int(target), self.runs.get(f"freeze:{theme}", 0)

    def recruited(self, rule):
        _, theme, char_id, target = rule["param"]
        return int(target), self.runs.get(f"recruit:{theme}:{char_id}", 0)

    def enemy(self, rule):
        _, theme, enemy, target = rule["param"]
        return int(target), self.runs.get(f"kill:{theme}:{enemy}", 0)

    def seed_mode(self, rule):
        from ...modes.rlv2.seed_mode import has_seed_mode

        _, theme, target, activity_id = rule["param"]
        if not has_seed_mode(theme, activity_id):
            return None
        return int(target), self.total.get(f"{rule['template']}:{activity_id}", 0)

    def nodes(self, rule):
        _, target, kind = rule["param"]
        return int(target), self.runs.get(f"node:{kind}", 0)

    def items(self, rule):
        _, target, kind = rule["param"]
        return int(target), self.runs.get(f"item:{kind}", 0)

    def days(self, rule):
        from ...modes.sandbox_perm.sandbox_1.manager import V2_TEMPLATE

        _, topic, target = rule["param"]
        sandbox = self.player_data["sandboxPerm"]
        day = 0
        if "summary" in sandbox and V2_TEMPLATE in sandbox["summary"] and topic in sandbox["summary"][V2_TEMPLATE]:
            day = sandbox["summary"][V2_TEMPLATE][topic]["day"]
        return int(target), max(0, day - 1)

    def blocks(self, rule):
        from ...modes.sandbox_perm.sandbox_1.progress import ASSESSMENT_KEY

        days = self.player_data.extra_save.save_obj.get(ASSESSMENT_KEY, {}).get("battle_days", {})
        return int(rule["param"][2]), {node for day in days.values() for node in day.get("firstNodes", ())}

    def hunts(self, rule):
        from ...modes.sandbox_perm.sandbox_1.hunt_dungeon_1 import HUNT_RIFT_ID
        from ...modes.sandbox_perm.sandbox_1.rift import VARIANT_RIFT_STATE

        visit = self.player_data.extra_save.save_obj.get(VARIANT_RIFT_STATE, {}).get("prepared", {})
        entered = visit.get("phase") == "active" and visit["rift"] == HUNT_RIFT_ID
        return int(rule["param"][2]), {visit["id"]} if entered else set()

    def achievements(self, rule):
        from ...modes.sandbox_perm.sandbox_1.progress import PROGRESS_KEY

        counters = self.player_data.extra_save.save_obj.get(PROGRESS_KEY, {}).get("crafting", {})
        if rule["template"] == "SandboxBuildItemType":
            return int(rule["param"][2]), counters.get("tactical", 0) + self.total.get("SandboxBuildings", 0)
        key = "races" if rule["template"] == "SandboxFinishRacing" else "beastsCaught"
        return int(rule["param"][2]), counters.get(key, 0)


CONDITIONS: Registry[Condition] = Registry("collection-conditions", lambda: (
    Condition(id="CostAp:0", read=Progress.regular),
    Condition(id="UpgradeChar:2", read=Progress.experience),
    Condition(id="CostGoldPlus:0", read=Progress.regular),
    Condition(id="CompleteCampaign:1", read=Progress.campaign),
    Condition(id="CompleteStageOrCampaign:0", read=Progress.stages),
    Condition(id="BattleFinishWithChar:0", read=Progress.squad),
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
    Condition(id="Rlv2PerfectBattle:0", read=Progress.perfect),
    Condition(id="Rlv2FreezeCopper:0", read=Progress.frozen),
    Condition(id="Rlv2RecruitSpecificChar:0", read=Progress.recruited),
    Condition(id="Rlv2KillCertainEnemy:0", read=Progress.enemy),
    Condition(id="Rlv2PassNodeType:0", read=Progress.nodes),
    Condition(id="Rlv2GainItem:0", read=Progress.items),
    Condition(id="Rlv2CreateWithAct:0", read=Progress.seed_mode),
    Condition(id="Rlv2SettleWithAct:0", read=Progress.seed_mode),
    Condition(id="SandboxCrossDay:0", read=Progress.days),
    Condition(id="SandboxFinishNode:0", read=Progress.blocks),
    Condition(id="SandboxCreateHuntRift:0", read=Progress.hunts),
    Condition(id="SandboxBuildItemType:0", read=Progress.achievements),
    Condition(id="SandboxGainItems:0", read=Progress.achievements),
    Condition(id="SandboxFinishRacing:0", read=Progress.achievements),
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


@cache
def _mission_ladder(activity_id):
    """(token, points) of the last tier when no daily reward in the tables pays its token, else None."""
    last = max(table_row(ACTIVITY_TYPE, activity_id)["collections"], key=lambda row: row["pointCnt"])
    for _, row in const_json_loader[MISSION_TABLE]["periodicalRewards"]:
        if any(item["id"] == last["pointId"] for _, item in row["rewards"]):
            return None
    return last["pointId"], last["pointCnt"]


def _complete_points(player_data, activity_id):
    """Raise the points to the last tier once every mission is claimed, and return the items added."""
    ladder = _mission_ladder(activity_id)
    bucket = player_data["mission"]["missions"]["ACTIVITY"]
    if ladder is None or any(
        key not in bucket or bucket[key]["state"] != CLAIMED for key in _missions(activity_id)
    ):
        return []
    token, target = ladder
    points = player_data["activity"][ACTIVITY_TYPE][activity_id]["point"]
    missing = target - points[token]
    if missing <= 0:
        return []
    points[token] = target
    return [{"id": token, "count": missing, "type": "ACTIVITY_ITEM"}]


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
    progress = Progress(player_data, activity_id)
    for key, rule in _missions(activity_id).items():
        if key in bucket and bucket[key]["state"] == CLAIMED:
            continue
        condition = _condition(rule)
        counted = None if condition is None else condition.read(progress, rule)
        if counted is None:
            log_unsupported(f"activity-mission:{key}", f"限时任务「{rule['description']}」缺少可用的进度记录。")
            continue
        target, current = counted
        previous = bucket[key]["progress"][0]["value"] if key in bucket else 0
        if isinstance(current, set):
            # Remember each distinct ID even if it disappears and returns.
            seen = baseline.setdefault(key, sorted(current))
            fresh = current.difference(seen)
            seen.extend(sorted(fresh))
            value = previous + len(fresh)
        else:
            value = current - baseline.setdefault(key, current)
        if key not in bucket or previous < min(target, value):
            bucket[key] = mission_progress(OPEN, target, max(previous, value))
    _complete_points(player_data, activity_id)


def claim(player_data, activity_id, mission_ids, timestamp):
    rules = _missions(activity_id)
    keys = [key for key in mission_ids if key in rules]
    if not keys:
        return []
    refresh(player_data, activity_id, timestamp)
    bucket = player_data["mission"]["missions"]["ACTIVITY"]
    points = player_data["activity"][ACTIVITY_TYPE][activity_id]["point"]
    items = []
    for key in keys:
        if key not in bucket or bucket[key]["state"] != OPEN:
            continue
        progress = bucket[key]["progress"][0]
        if progress["value"] < progress["target"]:
            continue
        for reward in rules[key]["rewards"]:
            points[reward["id"]] += reward["count"]
            items.append(reward.copy())
        bucket[key]["state"] = CLAIMED
    return items + _complete_points(player_data, activity_id)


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


ENTRY = Activity(
    id=ACTIVITY_TYPE, supported=supported, refresh=refresh, claim_missions=claim, roguelike_settled=_settled, router=router,
)
