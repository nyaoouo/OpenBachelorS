import random
from uuid import uuid4

from ..const.filepath import CAMPAIGN_TABLE, GAMEDATA_CONST, MEDAL_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from ..quest.drops import load_stage_drop_multiplier, scaled_drop_count
from ..char_build.equipment import add_opening_squad_trust, record_opening_module_battle, remember_opening_battle_squad
from ..medals.award import award_opening_medal
from ..quest.stage import add_battle_exp, has_cleared_opening_stage, refresh_player_opening_ap
from .rotation import campaign_all_enabled, chosen_campaign_map
from .schedule import ALL_OPEN, ROTATION, TRAINING, campaign_event, campaign_span
from .sweep import campaign_week_start
from ..mission.missions import add_mission_totals
from ..special_operator.missions import record_sanity


CAMPAIGN_ATTEMPT = "opening_campaign_battle"
PERMANENT_CAMPAIGNS = ("camp_01", "camp_02", "camp_03")
CAMPAIGN_MISSION_READY = 1
CAMPAIGN_MISSION_CLAIMED = 2
FEE_MEDAL, COMPLETE_MEDAL = "CampaignsDiamondLimit", "CampaignsComplete"
MEDAL_TEMPLATES = frozenset({FEE_MEDAL, COMPLETE_MEDAL})


def campaign_error(message):
    return {"result": 1, "error": message}


def refresh_opening_campaign_fee(campaign, config):
    fee_floor = const_json_loader[GAMEDATA_CONST]["initCampaignTotalFee"]
    stages = config["campaigns"]
    if "instances" in campaign:
        for stage_id, instance in campaign["instances"]:
            if stage_id not in stages or "rewardStatus" not in instance:
                continue
            fee_floor += sum(
                reward["breakFeeAdd"]
                for (_, reward), state in zip(
                    stages[stage_id]["breakLadders"], instance["rewardStatus"].copy()
                )
                if state == 1
            )
    if "missions" in campaign:
        missions = campaign["missions"]
        fee_floor += sum(
            mission["breakFeeAdd"]
            for mission_id, mission in config["campaignMissions"]
            if mission_id in missions and missions[mission_id] == CAMPAIGN_MISSION_CLAIMED
        )
    if campaign["campaignTotalFee"] < fee_floor:
        campaign["campaignTotalFee"] = fee_floor


def _campaign_stage_unlocked(player_data, stages, stage_id):
    return all(
        has_cleared_opening_stage(
            player_data, requirement["stageId"],
            3 if requirement["completeState"] == "COMPLETE" else 2,
        )
        for _, requirement in stages[stage_id]["unlockCondition"]
    )


def refresh_opening_campaign(player_data, timestamp, *, reconcile_medals=True):
    config = const_json_loader[CAMPAIGN_TABLE]
    campaign = player_data["campaignsV2"]
    conditions = config["campaignConstTable"]
    if not has_cleared_opening_stage(player_data, conditions["systemPreposedStage"]):
        return campaign
    week = campaign_week_start(timestamp)
    if campaign["lastRefreshTs"] != week:
        campaign["lastRefreshTs"] = week
        campaign["campaignCurrentFee"] = 0
    refresh_opening_campaign_fee(campaign, config)
    if reconcile_medals:
        _award_campaign_fee_medals(player_data, campaign, timestamp)

    stages = const_json_loader[STAGE_TABLE]["stages"]
    permanent = [
        stage_id for stage_id in PERMANENT_CAMPAIGNS
        if _campaign_stage_unlocked(player_data, stages, stage_id)
    ]
    training = all_open = None
    rotation = config[ROTATION]
    rotate = campaign_event(config, ROTATION, timestamp)
    chosen = chosen_campaign_map(player_data, timestamp)
    if rotate and chosen:
        # The group stays the calendar's: the client takes the world map and the countdown from it.
        rotate = {"stageId": chosen, "groupId": rotate["groupId"]}
    training_stages = []
    campaign_stages = config["campaigns"]
    if has_cleared_opening_stage(player_data, conditions["rotatePreposedStage"]):
        training = campaign_event(config, TRAINING, timestamp)
        all_open = campaign_event(config, ALL_OPEN, timestamp)
        training_stages = training["stages"].copy() if training else []
        keep_history = campaign_all_enabled(player_data)
        if all_open or keep_history:
            ended = [
                entry["stageId"] for _, entry in rotation
                if (span := campaign_span(entry)) and span[1] < timestamp
            ]
            if keep_history:
                training_stages = [
                    stage_id for stage_id in dict.fromkeys(training_stages + ended)
                    if (not rotate or stage_id != rotate["stageId"])
                    and stage_id in campaign_stages and stage_id in stages
                    and _campaign_stage_unlocked(player_data, stages, stage_id)
                ]
            else:
                training_stages = ended
    campaign_open = campaign["open"]
    for field, value in {
        "permanent": permanent,
        "rotate": rotate["stageId"] if rotate else None,
        "rGroup": rotate["groupId"] if rotate else None,
        "training": training_stages,
        "tGroup": training["groupId"] if training else None,
        "tAllOpen": all_open["groupId"] if all_open else None,
    }.items():
        previous = campaign_open[field]
        if isinstance(value, list):
            previous = previous.copy()
        if previous != value:
            campaign_open[field] = value

    # The client needs both records to open a stage before its first battle.
    visible = [*permanent, *training_stages]
    dungeon = player_data["dungeon"]["stages"]
    if rotate and rotate["stageId"] in campaign_stages and rotate["stageId"] in stages:
        # The client shows the rotate card from the instance alone; the stage record waits for its own unlock.
        ensure_opening_campaign_instance(campaign, rotate["stageId"], campaign_stages[rotate["stageId"]])
        if _campaign_stage_unlocked(player_data, stages, rotate["stageId"]):
            visible.append(rotate["stageId"])
    for stage_id in dict.fromkeys(visible):
        if stage_id not in campaign_stages or stage_id not in stages:
            continue
        ensure_opening_campaign_instance(campaign, stage_id, campaign_stages[stage_id])
        if stage_id not in dungeon:
            dungeon[stage_id] = _campaign_stage_record(stage_id)
    return campaign


def campaign_kind(campaign, stage_id):
    campaign_open = campaign["open"]
    if stage_id in campaign_open["permanent"].copy():
        return "PERMANENT"
    if stage_id == campaign_open["rotate"]:
        return "ROTATE"
    if stage_id in campaign_open["training"].copy():
        return "TRAINING"
    return None


def campaign_start(player_data, payload, timestamp):
    stage_id = payload["stageId"]
    start_ts = payload.get("startTs")
    extra = player_data.extra_save.save_obj
    prior = extra.get(CAMPAIGN_ATTEMPT)
    if (
        prior
        and prior["stageId"] == stage_id
        and prior["startTs"] == start_ts
        and (start_ts is not None or not prior["settled"])
    ):
        return {"result": 0, "battleId": prior["battleId"]}
    if (
        prior
        and isinstance(start_ts, int)
        and isinstance(prior["startTs"], int)
        and start_ts < prior["startTs"]
    ):
        return campaign_error("A newer annihilation battle has already started")

    campaign = refresh_opening_campaign(player_data, timestamp)
    kind = campaign_kind(campaign, stage_id)
    stages = const_json_loader[STAGE_TABLE]["stages"]
    if not kind or stage_id not in stages or stage_id not in player_data["dungeon"]["stages"]:
        return campaign_error("Campaign stage is locked")
    status = refresh_player_opening_ap(player_data, timestamp)
    available_ap = status["ap"]
    if prior and not prior["settled"]:
        old_stage = const_json_loader[CAMPAIGN_TABLE]["campaigns"][prior["stageId"]]
        zero_kills = old_stage["dropGains"][prior["kind"]]["gainLadders"][0]
        available_ap += min(prior["cost"], zero_kills["apFailReturn"])
    cost = stages[stage_id]["apCost"]
    if available_ap < cost:
        return campaign_error("Not enough sanity")
    if available_ap >= status["maxAp"] > available_ap - cost:
        status["lastApAddTime"] = timestamp
    status["ap"] = available_ap - cost
    battle_id = str(uuid4())
    attempt = {
        "stageId": stage_id,
        "battleId": battle_id,
        "startTs": start_ts,
        "kind": kind,
        "cost": cost,
        "usedAssist": payload.get("assistFriend") is not None,
        "settled": False,
    }
    remember_opening_battle_squad(
        player_data, attempt, payload.get("squad"), payload.get("squadId"), payload.get("assistFriend"),
    )
    extra[CAMPAIGN_ATTEMPT] = attempt
    return {"result": 0, "battleId": battle_id}


def campaign_replay_stage(player_data, battle_id):
    # The client also offers to save an incomplete annihilation run.
    attempt = player_data.extra_save.save_obj.get(CAMPAIGN_ATTEMPT)
    if attempt and attempt["battleId"] == battle_id and attempt["settled"] and not attempt["usedAssist"]:
        return attempt["stageId"]
    return None


def _campaign_stage_record(stage_id, *, state=0):
    return {
        "stageId": stage_id, "state": state, "completeTimes": 0, "startTimes": 0,
        "practiceTimes": 0, "hasBattleReplay": 0, "noCostCnt": 0,
    }


def ensure_opening_campaign_instance(campaign, stage_id, config):
    if "instances" not in campaign:
        campaign["instances"] = {}
    instances = campaign["instances"]
    if stage_id not in instances:
        instances[stage_id] = {"maxKills": 0, "rewardStatus": [0] * len(config["breakLadders"])}
    return instances[stage_id]


def pass_opening_campaign_stage(player_data, stage_id):
    stages = player_data["dungeon"]["stages"]
    if stage_id not in stages:
        stages[stage_id] = _campaign_stage_record(stage_id, state=2)
    elif stages[stage_id]["state"] < 2:
        stages[stage_id]["state"] = 2


def record_opening_campaign_missions(campaign, stage, kills):
    missions = campaign["missions"].copy() if "missions" in campaign else {}
    size_index = 1 if stage["isSmallScale"] else 0
    reached = {
        mission_id: CAMPAIGN_MISSION_READY
        for mission_id, mission in const_json_loader[CAMPAIGN_TABLE]["campaignMissions"]
        if not missions.get(mission_id) and kills >= int(mission["param"][size_index])
    }
    if reached:
        campaign["missions"] = {**missions, **reached}


def _award_campaign_fee_medals(player_data, campaign, timestamp):
    fee = campaign["campaignTotalFee"]
    for _, definition in const_json_loader[MEDAL_TABLE]["medalList"]:
        if definition["template"] == FEE_MEDAL and fee >= int(definition["unlockParam"][0]):
            award_opening_medal(player_data, definition, timestamp)


def _campaign_medal_complete(instance, milestones):
    if not milestones or "maxKills" not in instance or "rewardStatus" not in instance:
        return False
    progress = instance["rewardStatus"].copy()
    return (
        instance["maxKills"] >= milestones[len(milestones) - 1]["killCnt"]
        and len(progress) == len(milestones)
        and all(state == 1 for state in progress)
    )


def award_opening_campaign_medal(player_data, stage_id, instance, milestones, timestamp):
    if not _campaign_medal_complete(instance, milestones):
        return

    for _, definition in const_json_loader[MEDAL_TABLE]["medalList"]:
        if definition["template"] == COMPLETE_MEDAL and definition["unlockParam"].copy() == [stage_id]:
            award_opening_medal(player_data, definition, timestamp)
            return


def reconcile_opening_campaign_medals(player_data, timestamp):
    config = const_json_loader[CAMPAIGN_TABLE]
    campaign = player_data["campaignsV2"]
    required_stage = config["campaignConstTable"]["systemPreposedStage"]
    if "instances" not in campaign or not has_cleared_opening_stage(player_data, required_stage):
        return
    instances = campaign["instances"]
    campaigns = config["campaigns"]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    for _, definition in const_json_loader[MEDAL_TABLE]["medalList"]:
        if definition["template"] != COMPLETE_MEDAL:
            continue
        stage_id, = definition["unlockParam"].copy()
        if stage_id in instances and stage_id in campaigns and stage_id in stages and _campaign_medal_complete(
            instances[stage_id], campaigns[stage_id]["breakLadders"],
        ):
            award_opening_medal(player_data, definition, timestamp)


def settle_opening_campaign(player_data, battle_data, timestamp):
    prior = player_data.extra_save.save_obj.get(CAMPAIGN_ATTEMPT)
    if not prior or prior["settled"] or not isinstance(battle_data, dict):
        return campaign_error("Campaign battle is not active")
    stage_id = prior["stageId"]
    if (
        battle_data.get("battleId") != prior["battleId"]
        or battle_data.get("stageId", stage_id) != stage_id
        or battle_data.get("completeState") not in (1, 2, 3)
    ):
        return campaign_error("Campaign battle result does not match")
    kills = battle_data.get("killCnt", 0)
    config = const_json_loader[CAMPAIGN_TABLE]["campaigns"][stage_id]
    ladder = config["dropGains"][prior["kind"]]["gainLadders"]
    if not ladder or type(kills) is not int or kills < 0:
        return campaign_error("Campaign kill count is out of range")
    # Local approximation (user ruling 2026-12-07): a count above the top row pays the top row.
    kills = min(kills, ladder[len(ladder) - 1]["killCnt"])
    tier = next(row for _, row in reversed(list(ladder)) if kills >= row["killCnt"])
    campaign = refresh_opening_campaign(player_data, timestamp)
    instance = ensure_opening_campaign_instance(campaign, stage_id, config)
    if kills > instance["maxKills"]:
        instance["maxKills"] = kills
    if not prior["usedAssist"] and prior["kind"] != "TRAINING":
        sweep = campaign["sweepMaxKills"]
        if stage_id not in sweep or kills > sweep[stage_id]:
            sweep[stage_id] = kills

    status = refresh_player_opening_ap(player_data, timestamp)
    refund = min(prior["cost"], tier["apFailReturn"])
    if refund:
        status["ap"] += refund
    net_cost = prior["cost"] - refund
    record_sanity(player_data, net_cost)
    add_mission_totals(player_data, CampaignKills=kills, CampaignClears=int(battle_data["completeState"] >= 2))
    squad = prior.get("moduleSquad")
    if net_cost and squad:
        add_opening_squad_trust(player_data["troop"], squad, net_cost)
    prior.update(practice=False, completeState=battle_data["completeState"], settledBattleTimes=1)
    record_opening_module_battle(player_data, prior, battle_data)
    add_battle_exp(status, tier["expGain"], timestamp)
    multiplier = load_stage_drop_multiplier()
    rewards = []
    gold = scaled_drop_count(tier["goldGain"], multiplier, random)
    if gold:
        status["gold"] += gold
        rewards.append({"type": "GOLD", "id": "4001", "count": gold})
    before = campaign["campaignCurrentFee"]
    shards = min(
        scaled_drop_count(tier["displayDiamondShdNum"], multiplier, random),
        max(0, campaign["campaignTotalFee"] - before),
    )
    diamond = []
    if shards:
        status["diamondShard"] += shards
        diamond.append({"id": "4003", "type": "DIAMOND_SHD", "count": shards})
        campaign["campaignCurrentFee"] = before + shards
    if battle_data["completeState"] >= 2:
        pass_opening_campaign_stage(player_data, stage_id)
    if prior["kind"] == "ROTATE":
        record_opening_campaign_missions(campaign, config, kills)
    award_opening_campaign_medal(player_data, stage_id, instance, config["breakLadders"], timestamp)
    prior["settled"] = True
    prior_stages = campaign["open"]["permanent"].copy()
    refresh_opening_campaign(player_data, timestamp)
    return {
        "result": 0,
        "apFailReturn": refund,
        "rewards": rewards,
        "unusualRewards": [],
        "additionalRewards": [],
        "diamondMaterialRewards": diamond,
        "furnitureRewards": [],
        "currentFeeBefore": before,
        "currentFeeAfter": before + shards,
        "unlockStages": [
            row for row in campaign["open"]["permanent"].copy() if row not in prior_stages
        ],
    }


def claim_opening_campaign_break(player_data, payload, timestamp):
    campaign = refresh_opening_campaign(player_data, timestamp, reconcile_medals=False)
    stage_id = payload["stageId"]
    if stage_id not in campaign["instances"]:
        return {"result": 0, "feeAdd": 0, "items": []}
    instance = campaign["instances"][stage_id]
    config = const_json_loader[CAMPAIGN_TABLE]
    milestones = config["campaigns"][stage_id]["breakLadders"]
    progress = instance["rewardStatus"].copy()
    fee_before = campaign["campaignTotalFee"]
    items = []
    claimed = False
    for index in payload["indexList"]:
        if not 0 <= index < len(progress) or progress[index]:
            continue
        reward = milestones[index]
        if instance["maxKills"] < reward["killCnt"]:
            continue
        items.extend(reward["rewards"].copy())
        progress[index] = 1
        claimed = True
    if claimed:
        instance["rewardStatus"] = progress
        refresh_opening_campaign_fee(campaign, config)
        _award_campaign_fee_medals(player_data, campaign, timestamp)
        award_opening_campaign_medal(player_data, stage_id, instance, milestones, timestamp)
    return {"result": 0, "feeAdd": campaign["campaignTotalFee"] - fee_before, "items": items}


def claim_opening_campaign_mission(player_data, payload, timestamp):
    mission_id = payload.get("id") if isinstance(payload, dict) else None
    config = const_json_loader[CAMPAIGN_TABLE]
    if not isinstance(mission_id, str) or mission_id not in config["campaignMissions"]:
        return campaign_error("Campaign mission is unavailable")

    campaign = player_data["campaignsV2"]
    if "missions" not in campaign:
        return campaign_error("Campaign mission reward is unavailable")
    missions = campaign["missions"]
    if mission_id not in missions or missions[mission_id] != CAMPAIGN_MISSION_READY:
        return campaign_error("Campaign mission reward is unavailable")

    missions[mission_id] = CAMPAIGN_MISSION_CLAIMED
    refresh_opening_campaign(player_data, timestamp)
    return {}
