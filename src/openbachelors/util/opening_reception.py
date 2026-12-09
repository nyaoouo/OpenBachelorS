from math import ceil
import random

from ..const.filepath import BUILDING_DATA, TMPL_JSON
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier
from .opening_base_visits import INFO_SHARE_BASE_END, info_share_duration, info_share_window
from .opening_building import building_error, opening_building_available
from .opening_clue_transfer import publish_opening_clue, reconcile_opening_clue_transfers, take_opening_clues
from .opening_mission import copy_mission_state, opening_mission_day
from .opening_save import opening_profile_id
from .opening_social import get_opening_public_uid


CLUE_TYPES = ("RHINE", "PENGUIN", "BLACKSTEEL", "URSUS", "GLASGOW", "KJERAG", "RHODES")
MEETING_CLOCK = "opening_meeting_clock"


def opening_meeting_room(player_data):
    building = player_data["building"]
    slot_id = const_json_loader[BUILDING_DATA]["meetingSlotId"]
    slots = building["roomSlots"]
    rooms = building["rooms"]
    if (
        slot_id not in slots
        or slots[slot_id]["roomId"] != "MEETING"
        or "MEETING" not in rooms
        or slot_id not in rooms["MEETING"]
    ):
        return None
    return slots[slot_id], rooms["MEETING"][slot_id]


def unavailable_meeting_room():
    return building_error("Meeting room is unavailable", "building_meeting_unavailable")


def new_opening_clue(player_data, clock, timestamp, workers):
    clock["serial"] += 1
    uid = get_opening_public_uid(opening_profile_id(player_data.opening_profile_path))
    status = player_data["status"]
    kind = random.choice(CLUE_TYPES)
    return {
        "id": f"local-{uid}-{clock['serial']}",
        "type": kind,
        "number": CLUE_TYPES.index(kind) + 1,
        "uid": int(uid),
        "nickNum": status["nickNumber"],
        "name": status["nickName"],
        "chars": [
            {key: char[key] for key in ("charId", "level", "evolvePhase")}
            for char in workers
        ],
        "inUse": 0,
        "ts": timestamp,
    }


def sync_opening_meeting(player_data, timestamp, slot_ids=None):
    config = const_json_loader[BUILDING_DATA]
    slot_id = config["meetingSlotId"]
    if slot_ids is not None and slot_id not in slot_ids:
        return {}
    meeting = opening_meeting_room(player_data)
    if meeting is None:
        return {}
    slot, room = meeting
    reconcile_opening_clue_transfers(player_data, room, timestamp)
    saved = copy_mission_state(room)
    day = opening_mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    clock = extra.get(MEETING_CLOCK)
    has_clock = clock is not None
    if not has_clock:
        # Older OBS saves carry the full-mode template clock without any elapsed work.
        clock = {"day": day, "serial": 0}
        extra[MEETING_CLOCK] = clock
        template = const_json_loader[TMPL_JSON]["building"]["rooms"]["MEETING"][slot_id]
        if saved["infoShare"] == template["infoShare"].copy():
            room["infoShare"]["ts"] = 0

    stock = saved["ownStock"]
    cap = config["socialSlotNum"]
    target = config["socialResourceLimit"]
    reserved = clock.get("reserved")
    remaining = saved["processPoint"] or target
    if reserved is not None and len(stock) < cap:
        stock.append(reserved)
        del clock["reserved"]
        reserved = None

    building = player_data["building"]
    morale_chars = building["chars"]
    troop = player_data["troop"]["chars"]
    staff = [str(char_id) for char_id in slot["charInstIds"].copy() if char_id != -1]
    workers = [troop[char_id] for char_id in staff if char_id in troop]
    focused = sum(
        morale_chars[char_id]["ap"] > config["tiredApThreshold"]
        for char_id in staff if char_id in morale_chars
    )
    operating = slot["state"] == 2 and bool(workers)
    data = config["meetingData"]
    speed = data["phases"][slot["level"] - 1]["gatheringSpeed"]
    speed *= 1 + data["basicSpeedBuff"] * focused
    speed *= base_multiplier(player_data)
    if day > clock["day"]:
        clock["day"] = day
        if operating:
            room["dailyReward"] = new_opening_clue(player_data, clock, timestamp, workers)

    production_time = max(saved["lastUpdateTime"], timestamp)
    elapsed = production_time - saved["lastUpdateTime"]
    stopped_at = {}
    # The client stores whole points, so carry fractions between syncs in the save.
    remainder = clock.get("workRemainder", 0)
    if has_clock and reserved is None and saved["state"] == 1 and saved["speed"] > 0 and saved["processPoint"] > 0:
        work = round(elapsed * saved["speed"] + remainder, 6)
        whole_work = int(work)
        remaining -= whole_work
        initial_remainder = remainder
        remainder = round(work - whole_work, 6)
        completed = 0
        while remaining <= 0:
            clue = new_opening_clue(player_data, clock, timestamp, workers)
            remaining += target
            completed += 1
            if len(stock) >= cap:
                clock["reserved"] = clue
                reserved = clue
                points = saved["processPoint"] - initial_remainder + (completed - 1) * target
                stopped_at[slot_id] = min(timestamp, saved["lastUpdateTime"] + ceil(points / saved["speed"]))
                break
            stock.append(clue)
        if completed:
            player_data["status"]["socialPoint"] += 20 * completed

    running = operating and reserved is None
    if remainder and reserved is None:
        clock["workRemainder"] = remainder
    else:
        remainder = 0
        clock.pop("workRemainder", None)
    values = {
        "state": int(running),
        "speed": speed if running else 0,
        "processPoint": remaining if reserved is None else 0,
        "lastUpdateTime": production_time,
        "completeWorkTime": production_time + ceil((remaining - remainder) / speed) if running else -1,
    }
    if stock != room["ownStock"].copy():
        room["ownStock"] = stock
    for key, value in values.items():
        if key not in saved or saved[key] != value:
            room[key] = value
    info = room["infoShare"]
    if info["ts"] and not info["reward"]:
        _, end, party_id = info_share_window(player_data, info, timestamp)
        if end != info["ts"]:
            # Visitor receipts retain the unaccelerated end as the identity of the exchange.
            extra[INFO_SHARE_BASE_END] = party_id
            info["ts"] = end
        if end <= timestamp:
            info["reward"] = 1
    return stopped_at


def get_opening_meeting_action_room(player_data, timestamp):
    if not opening_building_available(player_data):
        return None
    meeting = opening_meeting_room(player_data)
    if meeting is None or meeting[0]["state"] != 2:
        return None
    sync_opening_meeting(player_data, timestamp)
    return meeting[1]


def claim_opening_daily_clue(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    clue = copy_mission_state(room["dailyReward"])
    if not clue:
        return {}
    stock = room["ownStock"].copy()
    if len(stock) >= const_json_loader[BUILDING_DATA]["socialSlotNum"]:
        return building_error("The clue stock is full", "building_clue_stock_full")
    stock.append(clue)
    room["ownStock"] = stock
    room["dailyReward"] = None
    return {}


def send_opening_clue(player_data, friend_id, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    response = publish_opening_clue(player_data, room, friend_id, clue_id, timestamp)
    if not response.get("result"):
        sync_opening_meeting(player_data, timestamp)
    return response


def claim_opening_clues_from_inbox(player_data, clue_ids, timestamp, *, receive=True):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    return take_opening_clues(player_data, room, clue_ids, timestamp, receive=receive)


def opening_clue_stocks(room):
    return {
        field: room[field].copy()
        for field in ("ownStock", "receiveStock")
    }


def equip_opening_clues(player_data, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    stocks = opening_clue_stocks(room)
    board = room["board"]
    count = 0
    for field in ("receiveStock", "ownStock"):
        stock = stocks[field]
        for clue in stock:
            if clue_id is not None and clue["id"] != clue_id:
                continue
            kind = clue["type"]
            if kind not in CLUE_TYPES or kind in board or clue["inUse"]:
                continue
            board[kind] = clue["id"]
            clue["inUse"] = 1
            count += 1
        if stock != room[field].copy():
            room[field] = stock
    if clue_id is None:
        return {"count": count}
    if not count:
        return building_error("The clue cannot be placed", "building_clue_unavailable")
    return {}


def remove_opening_board_clue(player_data, kind, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    board = room["board"]
    if kind not in board:
        return {}
    clue_id = board[kind]
    for field, stock in opening_clue_stocks(room).items():
        for clue in stock:
            if clue["id"] == clue_id:
                clue["inUse"] = 0
                room[field] = stock
                break
    del board[kind]
    return {}


def discard_opening_own_clue(player_data, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    stock = room["ownStock"].copy()
    for index, clue in enumerate(stock):
        if clue["id"] != clue_id:
            continue
        if clue["inUse"]:
            return building_error("The clue is on the board", "building_clue_in_use")
        del stock[index]
        room["ownStock"] = stock
        player_data["status"]["socialPoint"] += 5
        sync_opening_meeting(player_data, timestamp)
        break
    return {}


def start_opening_info_share(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    info = room["infoShare"]
    if info["ts"]:
        return building_error("Finish the current information exchange first", "building_exchange_active")
    board = room["board"]
    if any(kind not in board for kind in CLUE_TYPES):
        return building_error("The clue board is incomplete", "building_exchange_incomplete")

    ids = {board[kind] for kind in CLUE_TYPES}
    stocks = opening_clue_stocks(room)
    types_by_id = {clue["id"]: clue["type"] for stock in stocks.values() for clue in stock}
    if any(types_by_id.get(board[kind]) != kind for kind in CLUE_TYPES):
        return building_error("A clue is unavailable", "building_clue_unavailable")
    for field, stock in stocks.items():
        remaining = [clue for clue in stock if clue["id"] not in ids]
        if remaining != stock:
            room[field] = remaining
    for kind in CLUE_TYPES:
        del board[kind]
    info["ts"] = timestamp + info_share_duration()
    info["reward"] = 0
    sync_opening_meeting(player_data, timestamp)
    return {}


def claim_opening_info_share(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    info = room["infoShare"]
    if info["ts"] and info["reward"]:
        player_data["status"]["socialPoint"] += 210
        info["ts"] = 0
        info["reward"] = 0
        player_data.extra_save.save_obj.pop(INFO_SHARE_BASE_END, None)
    return {"list": []}
