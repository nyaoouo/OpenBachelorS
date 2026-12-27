"""TYPE_ACT44SIDE 墟·复刻, 相谈室·御影 and its reward track."""

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end, refresh_side_story_entry, side_story_battle_activity, side_story_can_enter,
    side_story_local_rewards, side_story_rewards_open, side_story_shop_id, side_story_wallet, sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import MilestonePlay, SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT44SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
INFORMANT = "data/act44side_informant.json"
POINT_MEDAL = "ActivityMilestonePoint"
ENTER, CHOICE, CHOICE_END, BEFORE_SINGLE_RESULT, SINGLE_RESULT, RESULT = range(6)
router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    if "informantPt" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["campaignCnt"] = 0
        state["informantPt"] = 0
        state["milestone"] = {"point": 0, "got": []}
        state["businessDay"] = 0
        state["unlockedCustomers"] = {}
        state["unlockedTags"] = {}
        state["isNew"] = True
        state["outerOpen"] = False
        state["game"] = None
    stages = player_data["dungeon"]["stages"]
    stage_id = _config(activity_id)["constData"]["informantUnlockStageId"]
    if not state["outerOpen"] and stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]:
        state["outerOpen"] = True


def _milestones(activity_id):
    return {
        row["mileStoneId"]: (row["needPointCnt"], [row["rewardItem"].copy()])
        for _, row in _config(activity_id)["mileStoneList"]
    }


def _point_medal(player_data, activity_id, points):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    now = int(faketime())
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {POINT_MEDAL}):
        target = int(rule["unlockParam"][1])
        if points < target:
            publish_counter_progress(player_data, activity, rule, now, points, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id)
    refresh_opening_missions(player_data)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    from ..quest.drops import load_stage_drop_multiplier, scaled_drop_count

    if attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or "sideStoryBattleEnd" not in attempt:
        return
    values = _config(activity_id)["constData"]
    stage = const_json_loader[STAGE_TABLE]["stages"][attempt["stageId"]]
    if attempt["firstClear"] and attempt["stageId"] == values["informantUnlockStageId"]:
        push(response, message("act44sideOuterOpen", {"actId": activity_id}))
    item_id = values["informantItemId"]
    drops = stage["stageDropInfo"]
    if not drops or not any(row["id"] == item_id for _, row in drops["displayDetailRewards"] or ()):
        return
    count = stage["apCost"]
    if attempt["completeState"] < STAGE_STATES["COMPLETE"]:
        count //= 2
    multiplier = load_stage_drop_multiplier()
    rng = random.draws_outside_run(item_id)
    total = sum(scaled_drop_count(count, multiplier, rng) for _ in range(attempt["settledBattleTimes"]))
    if total:
        player_data["activity"][ACTIVITY_TYPE][activity_id]["informantPt"] += total
        response["rewards"].append({"type": values["informantItemType"], "id": item_id, "count": total})


def _open(player_data, payload, expected):
    activity_id = payload.get("activityId")
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is None or now > end or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused("相谈室已结束营业")
    refresh_side_story_entry(player_data, now)
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    if not state["outerOpen"]:
        raise refused("相谈室尚未开放")
    game = state["game"]
    if (game["state"] if game is not None else None) != expected:
        raise refused("当前营业进度已变化")
    random.bind_mode(player_data, activity_id, str(state["businessDay"]))
    return state, _config(activity_id), const_json_loader[INFORMANT].copy()


def _pick(weights):
    return random.choices(list(weights), weights=list(weights.values()))[0]


def _slots(state, config, rules):
    if state["isNew"]:
        return [0]
    special = config["constData"]["specialCustomerListId"].copy()
    draw = rules["draw"]
    available = draw["special"].copy()
    slots = []
    for _ in range(rules["trade"]["slots"]):
        if random.randrange(100) < draw["specialPercent"]:
            unseen = {key: weight for key, weight in available.items() if key not in state["unlockedCustomers"]}
            key = _pick(unseen if unseen and draw["preferUnseen"] else available)
            slots.append(special.index(key) + 1)
            del available[key]
        else:
            slots.append(0)
    return slots


def _visitor(state, game, config, rules):
    if state["isNew"]:
        return rules["tutorial"]["customer"], rules["tutorial"]["tag"]
    slot = game["customerList"][game["curCustomer"]]
    if slot:
        return config["constData"]["specialCustomerListId"][slot - 1], "special"
    draw = rules["draw"]
    weights = draw["customers"].copy()
    preferred = rules["news"][game["newsId"]].get("customer")
    if preferred:
        weights[preferred] *= draw["boostWeight"]
    customer = _pick(weights)
    if customer + "Female" in config["customerDataMap"] and random.randrange(100) < draw["femalePercent"]:
        customer += "Female"
    return customer, _pick(draw["tags"])


def _stats(game, rules):
    # The client draws gains from zero, with the customer's starting values subtracted from the marks.
    if game["customerId"] == rules["tutorial"]["customer"]:
        return rules["tutorial"]["stats"]
    deposit, rounds, trust, attention = rules["customers"][game["customerId"].removesuffix("Female")]
    extra, patience, confidence, interest = rules["tags"][game["tagId"]]
    news = rules["news"][game["newsId"]]
    return (
        deposit + extra, rounds + patience + news.get("rounds", 0),
        trust + confidence + news.get("trust", 0), attention + interest + news.get("attention", 0),
    )


def _line(lines, speaker, kind):
    # The customer table uses both LowPatience and lowPatience.
    prefix = f"{speaker}_{kind}_".lower()
    return random.choice([key for key, _ in lines if key.lower().startswith(prefix)])


def _enter(state, game, config, rules):
    customer, tag = _visitor(state, game, config, rules)
    game.update(state=ENTER, customerId=customer, tagId=tag, round=0, boom=False, insight=None,
                customerLine=_line(config["customerDialogMap"], customer, "entrance"), keeperLine="")
    game["basicIncome"], patience, _, _ = _stats(game, rules)
    game["tradeInfo"] = {"patience": patience, "attention": 0, "trust": 0, "choices": [], "lastChoice": ""}


@router.post("/activity/act44side/startGame")
@player_data_decorator
async def activity_act44side_startGame(player_data, request: Request):
    state, config, rules = _open(player_data, await json_payload(request), None)
    if not state["isNew"]:
        cost = config["constData"]["informantItemCount"]
        if state["informantPt"] < cost:
            raise refused("闲言碎语不足")
        state["informantPt"] -= cost
    news = rules["tutorial"]["news"] if state["isNew"] else _pick(rules["draw"]["news"])
    game = {
        "customerList": _slots(state, config, rules), "curCustomer": 0, "newsId": news,
        "insightTimes": rules["trade"]["insights"], "settle": [],
    }
    _enter(state, game, config, rules)
    state["game"] = game
    return {}


def _choices(state, game, rules):
    if state["isNew"]:
        return rules["tutorial"]["pairs"][game["round"]]
    weights = rules["draw"]["choices"].copy()
    pair = []
    for _ in range(rules["trade"]["choices"]):
        key = _pick(weights)
        pair.append(key)
        del weights[key]
    return pair


def _distracted(config, state):
    return config["constData"]["beginnerPatienceRCRoundNum" if state["isNew"] else "patienceRCRoundNum"]


def _insight(state, game, config, rules):
    """The marks on the bars of the visitor."""
    _, rounds, trust, attention = _stats(game, rules)
    trade = rules["trade"]
    return {
        "patienceRE": rounds - _distracted(config, state), "patienceMAX": rounds,
        "trustRE": trade["trustRE"] - trust, "trustMAX": trade["trustMAX"] - trust,
        "attentionRE": trade["attentionRE"] - attention, "attentionMAX": trade["attentionMAX"] - attention,
    }


@router.post("/activity/act44side/useInsight")
@player_data_decorator
async def activity_act44side_useInsight(player_data, request: Request):
    state, config, rules = _open(player_data, await json_payload(request), CHOICE)
    game = state["game"]
    if game["insight"] is not None:
        return {}
    if not game["insightTimes"]:
        raise refused("本营业日望气次数已用尽")
    game["insightTimes"] -= 1
    game["insight"] = _insight(state, game, config, rules)
    return {}


@router.post("/activity/act44side/selectChoice")
@player_data_decorator
async def activity_act44side_selectChoice(player_data, request: Request):
    payload = await json_payload(request)
    state, config, rules = _open(player_data, payload, CHOICE)
    game = state["game"]
    trade = game["tradeInfo"]
    index = payload["index"]
    if index < 0 or index >= len(trade["choices"]):
        raise refused("当前没有该交谈选项")
    key = trade["choices"][index]
    choice = config["choiceDataMap"][key]
    news = rules["news"][game["newsId"]]
    for stat in ("trust", "attention"):
        value = choice[stat + "Value"]
        if value > 0:
            value = value * news.get(stat + "Percent", 100) // 100
        trade[stat] += value
    trade["lastChoice"] = key
    trade["patience"] -= choice["patienceValue"]
    game["boom"] = trade["patience"] <= 0
    if game["boom"]:
        trade["trust"] = 0
    game["state"] = BEFORE_SINGLE_RESULT if game["boom"] else CHOICE_END
    game["keeperLine"] = _line(config["keeperDialogMap"], "shopkeeper", "dialogue" + key[-1])
    return {}


def _settle(state, game, config, rules):
    deposit, _, trust, attention = _stats(game, rules)
    trade = game["tradeInfo"]
    chance = 0 if game["boom"] else max(0, min(100, trust + trade["trust"]))
    success = random.randrange(100) < chance
    interest = max(0, attention + trade["attention"])
    rate = max(value for threshold, value in rules["trade"]["incomeTenths"] if interest >= threshold)
    income = deposit * rate * (config["constData"]["forCountBigSuccess"] if success else 1) // 10
    customer, tag = game["customerId"], game["tagId"]
    game["settle"].append({
        "customerId": customer, "tagId": tag, "success": success,
        "successRate": float(chance), "incomeRate": rate / 10, "income": income,
    })
    if success:
        state["unlockedCustomers"][customer] = 1
        state["unlockedTags"][tag] = 1
    # The result page draws the marks, used or not.
    game["insight"] = _insight(state, game, config, rules)
    game.update(state=SINGLE_RESULT, customerLine=_line(config["customerDialogMap"], customer, "normalDeal"),
                keeperLine=_line(config["keeperDialogMap"], "shopkeeper", "normalDeal"))


@router.post("/activity/act44side/nextState")
@player_data_decorator
async def activity_act44side_nextState(player_data, request: Request):
    payload = await json_payload(request)
    current = payload["state"]
    state, config, rules = _open(player_data, payload, current)
    game = state["game"].copy()
    if current in (ENTER, CHOICE_END):
        if current == CHOICE_END:
            game["round"] += 1
            mood = "lowPatience" if game["round"] >= _distracted(config, state) else "highPatience"
            game["customerLine"] = _line(config["customerDialogMap"], game["customerId"], mood)
        game["insight"] = None
        game["tradeInfo"]["choices"] = _choices(state, game, rules)
        game["state"] = CHOICE
    elif current in (CHOICE, BEFORE_SINGLE_RESULT):
        _settle(state, game, config, rules)
    elif current == SINGLE_RESULT:
        if len(game["settle"]) < len(game["customerList"]):
            game["curCustomer"] += 1
            _enter(state, game, config, rules)
        else:
            game["state"] = RESULT
            track = state["milestone"]
            track["point"] += sum(row["income"] for row in game["settle"])
            _point_medal(player_data, payload["activityId"], track["point"])
    elif current == RESULT:
        # The result page still shows the number of its day.
        state["businessDay"] += 1
        state["isNew"] = False
        game = None
    state["game"] = game
    return {}


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, battle_counted=_battle_counted,
    milestones=MilestonePlay(rows=_milestones), medal_templates=frozenset({POINT_MEDAL}),
)
