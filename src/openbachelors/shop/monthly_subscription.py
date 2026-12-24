from copy import deepcopy

from ..const.filepath import GAMEDATA_CONST
from ..util.const_json_loader import const_json_loader
from ..mission.missions import DAY_SECONDS, grant_mission_reward, opening_mission_day
from .goods import MONTHLY_RESET_OFFSET
from ..user.checkin import CHECKIN_TABLE


MONTHLY_CARD_GOOD_ID = "GP_mCard_1"
NEWCOMER_MONTHLY_CARD_GOOD_ID = "GP_Once_206"
MONTHLY_CARD_DAYS = 30
MONTHLY_CARD_CLAIM_DAY = "opening_monthly_card_claim_day"
MONTHLY_SUBSCRIPTION_START = "monthlySubscriptionStartTime"
MONTHLY_SUBSCRIPTION_END = "monthlySubscriptionEndTime"


def opening_monthly_card_daily_group(timestamp):
    table = const_json_loader[CHECKIN_TABLE]
    groups = table["monthlySubItem"][table["currentMonthlySubId"]]
    return next(
        (group for _, group in groups if group["startTime"] <= timestamp <= group["endTime"]),
        groups[len(groups) - 1],
    )


def _monthly_status_view(player_data):
    from ..util.player_data import DeltaJson, OverlayJson

    # Inspect status without generating child deltas for players without a subscription.
    key = "status"
    view = player_data.json_with_delta.const_json_like
    for delta in (player_data.sav_delta_json, player_data.sav_pending_delta_json):
        modified = {key: deepcopy(delta.modified_dict[key])} if key in delta.modified_dict else {}
        deleted = {key: deepcopy(delta.deleted_dict[key])} if key in delta.deleted_dict else {}
        view = OverlayJson(view, DeltaJson(modified, deleted))
    return view[key]


def can_buy_opening_monthly_card(player_data, timestamp):
    end = _monthly_status_view(player_data)[MONTHLY_SUBSCRIPTION_END]
    limit = const_json_loader[GAMEDATA_CONST]["monthlySubRemainTimeLimitDays"] * DAY_SECONDS
    return end - timestamp < limit


def _monthly_card_active(status, timestamp):
    return 0 < status[MONTHLY_SUBSCRIPTION_START] <= timestamp < status[MONTHLY_SUBSCRIPTION_END]


def activate_opening_monthly_card(player_data, timestamp):
    status = player_data["status"]
    if _monthly_card_active(status, timestamp):
        end_base = status[MONTHLY_SUBSCRIPTION_END]
    else:
        status[MONTHLY_SUBSCRIPTION_START] = timestamp
        # Align new local subscriptions to 30 claim days starting with the current game day.
        end_base = opening_mission_day(timestamp) * DAY_SECONDS - MONTHLY_RESET_OFFSET
    status[MONTHLY_SUBSCRIPTION_END] = end_base + MONTHLY_CARD_DAYS * DAY_SECONDS


def claim_opening_monthly_card_reward(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    day = opening_mission_day(timestamp)
    if day <= extra.get(MONTHLY_CARD_CLAIM_DAY, -1):
        return []
    if not _monthly_card_active(_monthly_status_view(player_data), timestamp):
        return []

    items = []
    for _, reward in opening_monthly_card_daily_group(timestamp)["items"]:
        grant_mission_reward(player_data, reward, items)
    extra[MONTHLY_CARD_CLAIM_DAY] = day
    return items
