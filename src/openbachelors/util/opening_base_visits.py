from ..const.filepath import BUILDING_DATA, GAMEDATA_CONST, RES_EXCEL_DIRPATH
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_base_efficiency import load_base_efficiency
from .opening_building import building_error, opening_building_available
from .opening_mission import RECEIVE_CREDIT_AMOUNT, copy_mission_state, opening_mission_day, refresh_opening_missions


VISITS = "baseVisits"
PARTY_REWARDS = "opening_party_visit_credit"
BOARD_CLAIMS = "opening_board_claims"
CREDIT_DAY = "opening_credit_day"
ASSIST_USE = "opening_assist_use"
CLUE_DATA = RES_EXCEL_DIRPATH + "clue_data.json"
INFO_SHARE_BASE_END = "opening_info_share_base_end"
PARTY_BONUS = 30
PARTY_DAILY_LIMIT = 10
FIRST_CREDIT_GIFT = 100


def credit_rewards(amount):
    return [{"id": "SOCIAL_PT", "type": "SOCIAL_PT", "count": amount}] if amount else []


def built_visit_meeting(profile):
    from .opening_reception import opening_meeting_room

    meeting = opening_meeting_room(profile)
    if meeting is not None and meeting[0]["state"] == 2:
        return meeting[1]
    return None


def info_share_duration():
    return const_json_loader[CLUE_DATA]["communicationDuration"]


def info_share_id(profile, info):
    end = info["ts"]
    return profile.extra_save.save_obj.get(INFO_SHARE_BASE_END, end) if end else 0


def info_share_window(profile, info, timestamp):
    party_id = info_share_id(profile, info)
    if not party_id:
        return 0, 0, 0
    duration = info_share_duration()
    start = party_id - duration
    end = info["ts"]
    if not info["reward"]:
        end = load_base_efficiency().effective_through(timestamp).finish_at(start, duration)
    return start, end, party_id


def active_info_share(profile, timestamp):
    room = built_visit_meeting(profile)
    if room is None:
        return 0, 0
    start, end, party_id = info_share_window(profile, room["infoShare"], timestamp)
    return (end, party_id) if start <= timestamp < end else (0, 0)


def week_start_day(day):
    return day - (day + 3) % 7


def visitor_receipts(state, uid, timestamp):
    last_week = week_start_day(opening_mission_day(timestamp)) - 7
    return [
        record for record in state.get(VISITS, {}).get(uid, [])
        if record["day"] >= last_week and record["firstTs"] <= timestamp
    ]


def record_opening_visit(state, host, visitor, player_data, meeting, party_id, timestamp):
    day = opening_mission_day(timestamp)
    visits = state.setdefault(VISITS, {})
    oldest_day = week_start_day(day) - 7
    records = [record for record in visits.get(host, []) if record["day"] >= oldest_day]
    previous = next(
        (record for record in records if record["uid"] == visitor and record["day"] == day), None
    )
    if previous is not None:
        change = (
            timestamp > previous["ts"]
            or (meeting and not previous["board"])
            or (party_id and party_id != previous["partyEnd"])
        )
        if not change:
            return False
        previous["ts"] = max(previous["ts"], timestamp)
        if meeting and not previous["board"]:
            previous["board"] = True
            previous["boardTs"] = timestamp
        previous["partyEnd"] = party_id or previous["partyEnd"]
    else:
        status = player_data["status"]
        skin = player_data["nameCardStyle"]["skin"]
        selected = skin["selected"]
        template = skin["tmpl"][selected] if selected in skin["tmpl"] else 0
        records.append({
            "uid": visitor, "day": day, "firstTs": timestamp, "ts": timestamp,
            "board": meeting, "boardTs": timestamp if meeting else 0,
            "partyEnd": party_id, "emoji": None, "emojiTs": 0,
            "card": {
                **{key: status[key] for key in ("nickName", "nickNumber", "level", "secretary", "secretarySkinId")},
                "secretarySkinSp": status["secretarySkinSp"] if "secretarySkinSp" in status else False,
                "avatar": copy_mission_state(status["avatar"]),
                "nameCardSkin": selected,
                "nameCardSkinTmpl": template,
            },
        })
    visits[host] = records
    return True


def visited_opening_party(state, host, visitor, party_id, timestamp):
    return bool(party_id) and any(
        record["uid"] == visitor and record["partyEnd"] == party_id
        for record in visitor_receipts(state, host, timestamp)
    )


def record_opening_visit_emoji(state, host, visitor, emoji, timestamp):
    data = const_json_loader[BUILDING_DATA]
    if emoji not in data["emojis"].copy():
        return building_error("Unknown visit greeting", "building_visit_emoji_invalid"), False
    day = opening_mission_day(timestamp)
    record = next((
        entry for entry in visitor_receipts(state, host, timestamp)
        if entry["day"] == day and entry["uid"] == visitor and entry["board"]
    ), None)
    if record is None:
        return building_error("Visit the meeting room first", "building_visit_missing"), False
    cooldown = data["meetingMessageBoardEmoteTime"]
    if record["emoji"] is not None and timestamp < record["emojiTs"] + cooldown:
        return {"nextTs": record["emojiTs"] + cooldown}, False
    record["emoji"] = emoji
    record["emojiTs"] = timestamp
    return {"nextTs": timestamp + cooldown}, True


def award_opening_party_visit(player_data, host, party_id, timestamp):
    if not party_id:
        return []
    sync_opening_credit_day(player_data, timestamp)
    day = opening_mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    receipt = extra.setdefault(PARTY_REWARDS, {"day": day, "count": 0, "received": {}})
    if day > receipt["day"]:
        receipt["day"] = day
        receipt["count"] = 0
    if day != receipt["day"] or receipt["count"] >= PARTY_DAILY_LIMIT or receipt["received"].get(host) == party_id:
        return []
    receipt["received"] = {uid: end for uid, end in receipt["received"].items() if end > timestamp}
    receipt["received"][host] = party_id
    receipt["count"] += 1
    player_data["status"]["socialPoint"] += PARTY_BONUS
    return credit_rewards(PARTY_BONUS)


def opening_party_visitor_count(player_data, state, uid, timestamp):
    room = built_visit_meeting(player_data)
    party_id = info_share_id(player_data, room["infoShare"]) if room is not None else 0
    visitors = {
        record["uid"] for record in visitor_receipts(state, uid, timestamp)
        if party_id and record["partyEnd"] == party_id
    }
    return {"num": len(visitors)}


def group_visitors(records):
    grouped = {}
    for record in sorted(records, key=lambda entry: entry["ts"], reverse=True):
        uid = record["uid"]
        if uid not in grouped:
            grouped[uid] = [record, 0]
        grouped[uid][1] += 1
    return grouped.values()


def recent_opening_visitors(state, uid, timestamp):
    day = opening_mission_day(timestamp)
    recent = [record for record in visitor_receipts(state, uid, timestamp) if record["day"] == day]
    return [
        {"uid": record["uid"], "alias": "", "ts": record["ts"], **record["card"]}
        for record, _ in group_visitors(recent)
    ]


def board_visit_started_at(record):
    return record.get("boardTs", record["firstTs"])


def eligible_board_visits(state, uid, timestamp):
    return [
        record for record in visitor_receipts(state, uid, timestamp)
        if record["board"] and board_visit_started_at(record) <= timestamp
    ]


def opening_board_snapshot(player_data, state, uid, timestamp):
    day = opening_mission_day(timestamp)
    week = week_start_day(day)
    last, current = [], []
    for record in eligible_board_visits(state, uid, timestamp):
        (current if record["day"] >= week else last).append(record)
    config = const_json_loader[CLUE_DATA]["messageLeaveBoardConstData"]
    per_visit = config["visitorBonus"]
    cap = config["visitorBonusLimit"]
    claims = player_data.extra_save.save_obj.get(BOARD_CLAIMS, {})
    sp = {}
    for field, boundary, records in (("thisWeek", week, current), ("lastWeek", week - 7, last)):
        total = min(cap, per_visit * len(records))
        claimed = claims.get(str(boundary), 0)
        sp[field] = max(0, total - claimed)
        sp[field + "Sum"] = claimed
    room = built_visit_meeting(player_data)
    leave = room["messageLeave"] if room is not None else None
    if leave is not None:
        latest = max(map(board_visit_started_at, current + last), default=0)
        if leave["lastVisitTs"] != latest:
            leave["lastVisitTs"] = latest
        if leave["sp"].copy() != sp:
            leave["sp"] = sp
    return day, week, last, current, leave, sp


def board_visitor_cards(records, this_week, *, own=True):
    config = const_json_loader[CLUE_DATA]["messageLeaveBoardConstData"]
    limit = config["visitorToWeek" if this_week else "visitorPreWeek"]
    first_visitors = dict.fromkeys(record["uid"] for record in sorted(records, key=board_visit_started_at))
    enrolled = set(list(first_visitors)[:limit])
    cards = []
    for record, count in group_visitors(record for record in records if record["uid"] in enrolled):
        card = {"uid": record["uid"], "lastVisitTs": record["ts"], **record["card"]}
        if this_week and own:
            card.update(visitCount=count, infoShare=0, recentVisited=False, emoji=record["emoji"])
        cards.append(card)
    return cards


def get_others_opening_message_board(state, uid, timestamp):
    week = week_start_day(opening_mission_day(timestamp))
    current = [
        record for record in eligible_board_visits(state, uid, timestamp) if record["day"] >= week
    ]
    return {"thisWeekVisitors": board_visitor_cards(current, True, own=False)}


def claim_board_credit(player_data, week, amount, awarded, timestamp):
    if amount:
        sync_opening_credit_day(player_data, timestamp)
        claims = player_data.extra_save.save_obj.setdefault(BOARD_CLAIMS, {})
        for key in list(claims):
            if int(key) < week_start_day(opening_mission_day(timestamp)) - 7:
                del claims[key]
        claims[str(week)] = awarded + amount
        player_data["status"]["socialPoint"] += amount


def get_opening_message_board(player_data, state, uid, timestamp):
    day, week, last, current, leave, sp = opening_board_snapshot(player_data, state, uid, timestamp)
    last_show = leave["lastShowTs"] if leave is not None else 0
    previous_reward = sp["lastWeek"] if leave is not None else 0
    if leave is not None:
        claim_board_credit(player_data, week - 7, previous_reward, sp["lastWeekSum"], timestamp)
        if previous_reward:
            leave["sp"]["lastWeek"] = 0
            leave["sp"]["lastWeekSum"] += previous_reward
        leave["lastShowTs"] = timestamp
        leave["lastUpdateSpTs"] = timestamp
    return {
        "thisWeekVisitors": board_visitor_cards(current, True),
        "lastWeekVisitors": board_visitor_cards(last, False),
        "todayVisit": sum(record["day"] == day for record in current),
        "weeklyVisit": len(current),
        "lastWeekVisit": len(last),
        "lastWeekSpReward": previous_reward,
        "lastShowTs": last_show,
    }


def confirm_opening_message_board(player_data, state, uid, timestamp):
    _, week, _, _, leave, sp = opening_board_snapshot(player_data, state, uid, timestamp)
    if leave is None:
        return {"reward": []}
    amount = sp["thisWeek"]
    claim_board_credit(player_data, week, amount, sp["thisWeekSum"], timestamp)
    if amount:
        leave["sp"]["thisWeek"] = 0
        leave["sp"]["thisWeekSum"] += amount
        leave["lastUpdateSpTs"] = timestamp
    return {"reward": credit_rewards(amount)}


def record_opening_assist_clear(player_data, attempt, complete_state):
    if attempt.get("practice") or complete_state < 2 or not attempt["usedAssist"]:
        return
    timestamp = int(faketime())
    sync_opening_credit_day(player_data, timestamp)
    day = opening_mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    use = extra.get(ASSIST_USE)
    if use is None or use["day"] != day:
        extra[ASSIST_USE] = {"day": day, "count": 1}
    else:
        use["count"] += 1


def assist_credit_for_day(player_data, day):
    use = player_data.extra_save.save_obj.get(ASSIST_USE)
    if use is None or use["day"] != day:
        return 0
    constants = const_json_loader[GAMEDATA_CONST]
    return min(use["count"], constants["useAssistSocialPtMaxCount"]) * constants["useAssistSocialPt"]


def sync_opening_credit_day(player_data, timestamp):
    day = opening_mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    previous = extra.get(CREDIT_DAY)
    if previous is None:
        extra[CREDIT_DAY] = day
    if previous is None or day <= previous:
        return
    extra[CREDIT_DAY] = day

    data = const_json_loader[BUILDING_DATA]
    building = player_data["building"]
    slots = building["roomSlots"]
    rooms = building["rooms"]
    amounts = (
        min(data["creditCeiling"], data["creditGuaranteed"] + room["comfort"] // 125)
        for slot, room in rooms["DORMITORY"]
        if slot in slots and slots[slot]["state"] == 2
    ) if "DORMITORY" in rooms and opening_building_available(player_data) else ()
    comfort = sum(amounts)
    assist = assist_credit_for_day(player_data, previous)
    first = player_data["social"]["yesterdayReward"]["first"]
    player_data["social"]["yesterdayReward"] = {
        "canReceive": bool(comfort or assist or first),
        "assistAmount": assist,
        "comfortAmount": comfort,
        "first": first,
    }


def receive_opening_social_point(player_data, timestamp):
    sync_opening_credit_day(player_data, timestamp)
    yesterday = player_data["social"]["yesterdayReward"]
    if not yesterday["canReceive"]:
        return {"reward": []}
    amount = yesterday["comfortAmount"] + yesterday["assistAmount"] + (FIRST_CREDIT_GIFT if yesterday["first"] else 0)
    for key in ("comfortAmount", "assistAmount", "first"):
        yesterday[key] = 0
    yesterday["canReceive"] = False
    if amount:
        player_data["status"]["socialPoint"] += amount
        refresh_opening_missions(player_data, {"ReceiveSocialPoint": 1, RECEIVE_CREDIT_AMOUNT: amount})
    return {"reward": credit_rewards(amount)}
