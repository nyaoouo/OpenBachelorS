from ..const.filepath import RES_EXCEL_DIRPATH
from ..resource import stock_base
from ..util.const_json_loader import const_json_loader
from .guide import NEWBIE_LIST, newbie_group
from ..medals.award import refresh_opening_medals
from ..mission.missions import DAY_SECONDS, grant_mission_reward, mission_day
from .profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from ..shop.goods import shop_month
from .skin_reward import grant_opening_skin


CHECKIN_TABLE = RES_EXCEL_DIRPATH + "checkin_table.json"
OPEN_SERVER_TABLE = RES_EXCEL_DIRPATH + "open_server_table.json"
DAILY_CHECKIN_DAY = "opening_daily_checkin_day"
PRACTICE_TICKET_DAY = "opening_practice_ticket_day"
DAILY_PRACTICE_TICKETS = 30
DAILY_CHECKIN_MONTH = "opening_daily_checkin_month"
BUNDLE_TABLE = "data/opening_shop_bundles.json"
# 推断 (PRTS 采购中心/组合包 revid 439177): the pack is bought once within 14 days of the registration day, and
# the 04:00 game day of registration starts both that window and the 21-day counting period (economy.md L2-2).
NEWBIE_PACKAGE_SALE_DAYS = 14


def daily_checkin_group(now):
    groups = [group for _, group in const_json_loader[CHECKIN_TABLE]["groups"]]
    active = next((group for group in groups if group["signStartTime"] <= now <= group["signEndTime"]), None)
    if active is not None:
        return active
    # Reuse the closest monthly schedule outside the pinned catalog's calendar.
    return min(groups, key=lambda group: max(group["signStartTime"] - now, now - group["signEndTime"]))


def refresh_opening_daily_checkin(player_data, now):
    group = daily_checkin_group(now)
    checkin = player_data["checkIn"]
    extra = player_data.extra_save.save_obj
    month = shop_month(now)
    group_id = group["groupId"]
    if (
        "checkInHistory" not in checkin or "checkInRewardIndex" not in checkin
        or "checkInGroupId" not in checkin or checkin["checkInGroupId"] != group_id
        or extra.get(DAILY_CHECKIN_MONTH, month) != month
    ):
        checkin["checkInGroupId"] = group_id
        checkin["checkInRewardIndex"] = 0
        checkin["checkInHistory"] = []
    checkin["canCheckIn"] = int(mission_day(now) > extra.get(DAILY_CHECKIN_DAY, -1))
    # A full list starts over: a reset of the daily limits can fill it before the month ends.
    if checkin["canCheckIn"] and len(checkin["checkInHistory"]) >= len(group["items"]):
        checkin["checkInHistory"] = []
    signed = len(checkin["checkInHistory"])
    # The client marks cell i signed when i < index or (i == index and not canCheckIn).
    checkin["checkInRewardIndex"] = signed if checkin["canCheckIn"] else max(signed - 1, 0)
    extra[DAILY_CHECKIN_MONTH] = month
    repair_newbie_package(player_data, now)
    from ..shop.gp import repair_newbie_choose_packs

    repair_newbie_choose_packs(player_data, now)
    return group


def refresh_practice_tickets(player_data, now):
    """Practice tickets come back to 30 every day; a larger stock stays."""
    extra = player_data.extra_save.save_obj
    if extra.get(PRACTICE_TICKET_DAY, -1) < mission_day(now):
        extra[PRACTICE_TICKET_DAY] = mission_day(now)
        status = player_data["status"]
        if status["practiceTicket"] < DAILY_PRACTICE_TICKETS:
            status["practiceTicket"] = DAILY_PRACTICE_TICKETS


def claim_opening_daily_checkin(player_data, now):
    group = refresh_opening_daily_checkin(player_data, now)
    checkin = player_data["checkIn"]
    if not checkin["canCheckIn"]:
        return []
    index = checkin["checkInRewardIndex"]
    daily = group["items"]
    reward = daily[index % len(daily)]
    items = []
    grant_mission_reward(
        player_data, {"id": reward["itemId"], "type": reward["itemType"], "count": reward["count"]}, items,
    )
    player_data.extra_save.save_obj[DAILY_CHECKIN_DAY] = mission_day(now)
    checkin["canCheckIn"] = 0
    checkin["checkInHistory"] = checkin["checkInHistory"].copy() + [0]
    checkin["showCount"] = (checkin["showCount"] if "showCount" in checkin else 0) + 1
    items.extend(claim_newbie_package_day(player_data, now))
    refresh_opening_medals(player_data, now, templates={"TotalCheckinCount"})
    return items


def _package_rows():
    table = const_json_loader[OPEN_SERVER_TABLE]
    return table[NEWBIE_LIST].copy() if NEWBIE_LIST in table else []


def _package_issue(row):
    name = row["groupId"]
    for field in ("checkInDuration", "totalCheckInDay"):
        if type(row.get(field)) is not int or row[field] <= 0:
            return f"{name} has no positive int {field}"
    if not isinstance(row.get("bindGPGoodId"), str) or not row["bindGPGoodId"]:
        return f"{name} binds no good"
    rewards = row.get("checkInRewardDict")
    for day in range(1, row["totalCheckInDay"] + 1):
        bundles = rewards.get(str(day)) if isinstance(rewards, dict) else None
        if not isinstance(bundles, list) or not bundles or any(
            not isinstance(bundle, dict) or not isinstance(bundle.get("itemBundle"), dict)
            or not {"id", "type", "count"} <= bundle["itemBundle"].keys() or "orderNum" not in bundle
            for bundle in bundles
        ):
            return f"{name} has no usable rewards for day {day}"
    return None


def _has_local_good(row):
    table = const_json_loader[BUNDLE_TABLE]
    return "condtionTriggerGroup" in table and any(
        good["goodId"] == row["bindGPGoodId"] for _, good in table["condtionTriggerGroup"]
    )


def _package_window(player_data, row):
    """(stopSale, finish) anchored on the start of the registration game day."""
    start = mission_day(player_data["status"]["registerTs"]) * DAY_SECONDS - 4 * 3600
    return start + NEWBIE_PACKAGE_SALE_DAYS * DAY_SECONDS, start + row["checkInDuration"] * DAY_SECONDS


def newbie_package_row(player_data):
    """The newbie package row the profile's registration time selects, or None (reported when the table is unusable)."""
    register = player_data["status"]["registerTs"]
    group = newbie_group(register)
    row = next((row for row in _package_rows() if row.get("groupId") == group), None) if group else None
    if row is None:
        stock_base.log_off("newbie-package", f"no eligible row in {NEWBIE_LIST}")
        return None
    if not row["trigStartTime"] <= register <= row["trigEndTime"]:
        return None
    issue = _package_issue(row)
    if issue:
        stock_base.log_off("newbie-package", issue)
        return None
    return row


def newbie_package_status(player_data, now):
    """(row, owned, stopSale) for the package the profile can buy or still holds at `now`, else None."""
    row = newbie_package_row(player_data)
    if row is None:
        return None
    checkin = player_data["checkIn"]
    state = checkin["newbiePackage"].copy() if "newbiePackage" in checkin else {}
    stop_sale, finish = _package_window(player_data, row)
    if state.get("open") is True:
        return (row, True, stop_sale) if now <= finish else None
    start, end = row.get("startTime"), row.get("endTime")
    on_sale = (type(start) is not int or start <= now) and (type(end) is not int or now <= end)
    return (row, False, stop_sale) if on_sale and now <= stop_sale else None


def repair_newbie_package(player_data, timestamp):
    row = newbie_package_row(player_data)
    if row is None or not _has_local_good(row):
        return False
    stop_sale, finish = _package_window(player_data, row)
    if timestamp > finish:
        return False
    checkin = player_data["checkIn"]
    current = checkin["newbiePackage"].copy() if "newbiePackage" in checkin else {}
    state = {
        "open": False,
        "groupId": row["groupId"],
        "checkInHistory": [],
        "finish": finish,
        "stopSale": stop_sale,
    }
    if current.get("open") is True:
        state = {**state, **current}
    if state == current:
        return False
    checkin["newbiePackage"] = state
    return True


def open_newbie_package(player_data, good_id, now):
    """Mark the package bought and return day 1 when today's check-in is done; ValueError when it may not be bought."""
    status = newbie_package_status(player_data, now)
    if status is None or status[0]["bindGPGoodId"] != good_id:
        raise ValueError("该礼包不在当前账号的购买条件内。")
    if status[1]:
        raise ValueError("该礼包已达到限购次数。")
    repair_newbie_package(player_data, now)
    checkin = player_data["checkIn"]
    checkin["newbiePackage"] = {**checkin["newbiePackage"].copy(), "open": True}
    # 推断: the purchase day counts as a login day of the counting period; earlier login days are not back-counted.
    if player_data.extra_save.save_obj.get(DAILY_CHECKIN_DAY, -1) >= mission_day(now):
        return claim_newbie_package_day(player_data, now)
    return []


def claim_newbie_package_day(player_data, now):
    """Items of the next unclaimed package day; the caller runs it inside one successful daily check-in."""
    checkin = player_data["checkIn"]
    state = checkin["newbiePackage"].copy() if "newbiePackage" in checkin else {}
    if state.get("open") is not True or "groupId" not in state:
        return []
    row = next((row for row in _package_rows() if row.get("groupId") == state["groupId"]), None)
    if row is None or _package_issue(row):
        return []
    history = state["checkInHistory"] if "checkInHistory" in state else []
    day = len(history) + 1
    if day > row["totalCheckInDay"] or now > _package_window(player_data, row)[1]:
        return []
    items = []
    for bundle in sorted(row["checkInRewardDict"][str(day)], key=lambda bundle: bundle["orderNum"]):
        grant_mission_reward(player_data, bundle["itemBundle"], items)
    checkin["newbiePackage"] = {**state, "checkInHistory": [*history, now]}
    return items


def claim_opening_long_term_checkin(player_data, group_id, now):
    groups = const_json_loader[OPEN_SERVER_TABLE]["longTermCheckInData"]["groupList"]
    group = next((group for _, group in groups if group["groupId"] == group_id), None)
    checkin = player_data["checkIn"]
    received = checkin["longTermRecvRecord"]
    if (
        group is None or group_id in received or now < group["startTs"]
        or "showCount" not in checkin or checkin["showCount"] < group["days"]
        or player_data["status"]["level"] < group["level"]
    ):
        return []
    items = []
    for _, reward in group["rewardList"]:
        kind, item_id = reward["type"], reward["id"]
        if kind == "CHAR_SKIN":
            if not grant_opening_skin(player_data, item_id, now):
                continue
        elif kind in ("PLAYER_AVATAR", "HOME_BACKGROUND"):
            granted = grant_opening_cosmetic(player_data, kind, item_id, now, source="checkIn")
            if granted is not CosmeticGrantResult.GRANTED:
                continue
        items.append(reward.copy())
    received[group_id] = 1
    return items
