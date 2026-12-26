from datetime import UTC, datetime, timedelta
import random

from ..const.filepath import CAMPAIGN_TABLE, STAGE_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..quest.drops import grant_battle_item, load_stage_drop_multiplier, scaled_drop_count
from ..quest.stage import add_battle_exp, battle_error, refresh_player_opening_ap
from ..mission.missions import add_mission_totals
from ..special_operator.missions import record_sanity


SWEEP_ITEM_ID = "EXTERMINATION_AGENT"
WEEKLY_CAMPAIGN_CAP = 1200


def campaign_week_start(timestamp):
    local = datetime.fromtimestamp(timestamp + 4 * 3600, UTC)
    monday = local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=local.weekday()
    )
    return int(monday.timestamp()) - 4 * 3600


def sweep_opening_campaign(player_data, request_json):
    stage_id = request_json.get("stageId")
    campaign = player_data["campaignsV2"]
    campaign_table = const_json_loader[CAMPAIGN_TABLE]
    stage_table = const_json_loader[STAGE_TABLE]["stages"]
    if stage_id not in campaign_table["campaigns"] or stage_id not in stage_table:
        return battle_error("Annihilation is unavailable")
    opened = campaign["open"]
    if stage_id in opened["permanent"].copy():
        category = "PERMANENT"
    elif stage_id == opened["rotate"]:
        category = "ROTATE"
    else:
        return battle_error("Annihilation is unavailable")

    timestamp = int(faketime())
    if timestamp < campaign_table["campaignConstTable"]["sweepStartTime"]:
        return battle_error("Annihilation delegation is unavailable")
    gain_data = campaign_table["campaigns"][stage_id]["dropGains"][category]
    recorded = campaign["sweepMaxKills"]
    if stage_id not in recorded:
        return battle_error("Annihilation delegation requires a recorded unassisted battle")
    tier = max(
        (row for _, row in gain_data["gainLadders"] if row["killCnt"] <= recorded[stage_id]),
        key=lambda row: row["killCnt"],
        default=None,
    )
    if tier is None:
        return battle_error("Annihilation delegation has no available Orundum reward")

    item_id, inst_id = request_json.get("itemId"), str(request_json.get("instId"))
    consumables = player_data["consumable"]
    if (
        item_id != SWEEP_ITEM_ID
        or item_id not in consumables
        or inst_id not in consumables[item_id]
    ):
        return battle_error("Annihilation delegation card is unavailable")
    card = consumables[item_id][inst_id]
    if card["count"] < 1 or (0 < card["ts"] <= timestamp):
        return battle_error("Annihilation delegation card is unavailable")

    week_start = campaign_week_start(timestamp)
    reset_week = campaign["lastRefreshTs"] < week_start
    before = 0 if reset_week else campaign["campaignCurrentFee"]
    weekly_cap = campaign["campaignTotalFee"] or WEEKLY_CAMPAIGN_CAP
    remaining = weekly_cap - before
    if remaining <= 0:
        return battle_error("Annihilation delegation has no available Orundum reward")

    multiplier = load_stage_drop_multiplier()
    gold = scaled_drop_count(tier["goldGain"], multiplier, random)
    amount = min(scaled_drop_count(tier["displayDiamondShdNum"], multiplier, random), remaining)
    if amount <= 0:
        return battle_error("Annihilation delegation has no available Orundum reward")

    status = refresh_player_opening_ap(player_data, timestamp)
    cost = stage_table[stage_id]["apCost"] - tier["apFailReturn"]
    if status["ap"] < cost:
        return battle_error("Not enough sanity")
    if status["ap"] >= status["maxAp"] > status["ap"] - cost:
        status["lastApAddTime"] = timestamp
    status["ap"] -= cost
    record_sanity(player_data, cost)
    add_mission_totals(player_data, CampaignKills=recorded[stage_id], CampaignClears=1)
    card["count"] -= 1

    if reset_week:
        campaign["lastRefreshTs"] = week_start
    if not campaign["campaignTotalFee"]:
        campaign["campaignTotalFee"] = weekly_cap
    campaign["campaignCurrentFee"] = before + amount

    rewards = []
    if tier["expGain"]:
        add_battle_exp(status, tier["expGain"], timestamp)
    if gold:
        item = {"type": "GOLD", "id": "4001", "count": gold}
        grant_battle_item(player_data, item)
        rewards.append(item)
    shards = {"type": "DIAMOND_SHD", "id": "4003", "count": amount}
    grant_battle_item(player_data, shards)
    return {
        "result": 0,
        "apFailReturn": 0,
        "rewards": rewards,
        "unusualRewards": [],
        "additionalRewards": [],
        "diamondMaterialRewards": [shards],
        "furnitureRewards": [],
        "currentFeeBefore": before,
        "currentFeeAfter": campaign["campaignCurrentFee"],
        "unlockStages": [],
    }
