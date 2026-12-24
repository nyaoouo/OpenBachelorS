from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from .rooms import building_error
from ..user.guide import opening_items
from ..mission.missions import opening_mission_day
from ..util.profile_store import opening_profile_id, write_opening_profile
from ..social.friends import (
    OPENING_SOCIAL_PATH,
    opening_friend_ids,
    opening_profile_by_uid,
    opening_social_context,
    read_opening_social,
)


CLUE_DELIVERIES = "clueDeliveries"
CLUE_RECEIPTS = "opening_clue_receipts"
CLUE_RECEIVE_DAY = "opening_clue_receive_day"
CLUE_LIFETIME = 10 * 24 * 3600
RECEIVE_REWARDS = (15, 10, 5)


def pending_opening_clues(player_data, state, uid, timestamp):
    receipts = player_data.extra_save.save_obj.get(CLUE_RECEIPTS, {})
    return {
        row["clue"]["id"]: row["clue"]
        for row in state.get(CLUE_DELIVERIES, {}).values()
        if row["target"] == uid and row["clue"]["ts"] > timestamp
        and row["clue"]["id"] not in receipts
    }


def refresh_opening_clue_flag(player_data, timestamp, state=None, uid=None):
    if state is None:
        state = read_opening_social()
        uid = state["uids"].get(opening_profile_id(player_data.opening_profile_path))
    flags = player_data["pushFlags"]
    waiting = int(bool(uid and pending_opening_clues(player_data, state, uid, timestamp)))
    if flags["hasClues"] != waiting:
        flags["hasClues"] = waiting


def reconcile_opening_clue_transfers(player_data, room, timestamp):
    state = read_opening_social()
    uid = state["uids"].get(opening_profile_id(player_data.opening_profile_path))
    if uid is None:
        return
    deliveries = state.get(CLUE_DELIVERIES, {})
    stock = room["ownStock"].copy()
    present = {clue["id"] for clue in stock}
    sent = set()
    expired_keys = []
    for key, row in deliveries.items():
        if row["sender"] != uid:
            continue
        clue_id = row["ownedId"]
        if clue_id in present:
            sent.add(clue_id)
        elif row["clue"]["ts"] <= timestamp:
            expired_keys.append(key)
    if sent:
        room["ownStock"] = [clue for clue in stock if clue["id"] not in sent]
        player_data["status"]["socialPoint"] += 20 * len(sent)
    if expired_keys:
        # A caller can run multiple clock passes on the same unsaved room.
        peer = opening_profile_by_uid(state, uid)
        slot_id = const_json_loader[BUILDING_DATA]["meetingSlotId"]
        rooms = peer["building"]["rooms"] if peer is not None else {}
        if "MEETING" in rooms and slot_id in rooms["MEETING"]:
            saved_stock = rooms["MEETING"][slot_id]["ownStock"].copy()
            saved_ids = {clue["id"] for clue in saved_stock}
            removable = [key for key in expired_keys if deliveries[key]["ownedId"] not in saved_ids]
            if removable:
                for key in removable:
                    del deliveries[key]
                write_opening_profile(OPENING_SOCIAL_PATH, state)
    refresh_opening_clue_flag(player_data, timestamp, state, uid)

    receipts = player_data.extra_save.save_obj.get(CLUE_RECEIPTS, {})
    expired = {clue_id for clue_id, deadline in receipts.items() if deadline <= timestamp}
    if not expired:
        return
    received = room["receiveStock"].copy()
    remaining = [clue for clue in received if clue["id"] not in expired]
    if len(remaining) != len(received):
        room["receiveStock"] = remaining
    board = room["board"]
    for kind, clue_id in list(opening_items(board)):
        if clue_id in expired:
            del board[kind]
    # An expired gift still in the ledger must remain consumed if the clock moves back.
    delivered_ids = {row["clue"]["id"] for row in deliveries.values() if row["target"] == uid}
    for clue_id in expired - delivered_ids:
        del receipts[clue_id]


def get_opening_clue_box(player_data, timestamp):
    state, uid = opening_social_context(player_data)
    refresh_opening_clue_flag(player_data, timestamp, state, uid)
    return {"box": list(pending_opening_clues(player_data, state, uid, timestamp).values())}


def publish_opening_clue(player_data, room, friend_id, clue_id, timestamp):
    state, uid = opening_social_context(player_data)
    deliveries = state.setdefault(CLUE_DELIVERIES, {})
    key = f"{uid}:{clue_id}"
    previous = deliveries.get(key)
    if previous is not None:
        if previous["target"] == friend_id:
            return {}
        return building_error("The clue has already been sent", "building_clue_unavailable")
    if friend_id not in opening_friend_ids(state, uid):
        return building_error("The player is not a friend", "building_clue_not_friend")
    friend = opening_profile_by_uid(state, friend_id)
    slot_id = const_json_loader[BUILDING_DATA]["meetingSlotId"]
    if friend is None:
        return building_error("The friend's meeting room is unavailable", "building_meeting_unavailable")
    building = friend["building"]
    slots = building["roomSlots"]
    rooms = building["rooms"]
    if (
        slot_id not in slots
        or slots[slot_id]["roomId"] != "MEETING"
        or slots[slot_id]["level"] <= 0
        or slots[slot_id]["state"] not in (1, 2)
        or "MEETING" not in rooms
        or slot_id not in rooms["MEETING"]
    ):
        return building_error("The friend's meeting room is unavailable", "building_meeting_unavailable")

    stock = room["ownStock"].copy()
    clue = next((entry for entry in stock if entry["id"] == clue_id and not entry["inUse"]), None)
    if clue is None:
        return building_error("The clue cannot be sent", "building_clue_unavailable")
    status = player_data["status"]
    gift = {
        **clue,
        "id": f"gift-{uid}-{clue_id}",
        "uid": int(uid),
        "name": status["nickName"],
        "nickNum": status["nickNumber"],
        "ts": timestamp + CLUE_LIFETIME,
    }
    # The recipient can see the committed delivery even if the sender profile save fails.
    deliveries[key] = {"sender": uid, "target": friend_id, "ownedId": clue_id, "clue": gift}
    write_opening_profile(OPENING_SOCIAL_PATH, state)
    reconcile_opening_clue_transfers(player_data, room, timestamp)
    return {}


def take_opening_clues(player_data, room, clue_ids, timestamp, *, receive):
    state, uid = opening_social_context(player_data)
    pending = pending_opening_clues(player_data, state, uid, timestamp)
    selected = [pending[clue_id] for clue_id in dict.fromkeys(clue_ids) if clue_id in pending]
    if selected:
        extra = player_data.extra_save.save_obj
        receipts = extra.setdefault(CLUE_RECEIPTS, {})
        for clue in selected:
            receipts[clue["id"]] = clue["ts"]
        if receive:
            day = opening_mission_day(timestamp)
            previous_day = extra.get(CLUE_RECEIVE_DAY)
            if previous_day is None or day > previous_day:
                room["received"] = 0
                extra[CLUE_RECEIVE_DAY] = day
            count = room["received"]
            gain = sum(RECEIVE_REWARDS[count:count + len(selected)])
            room["received"] = count + len(selected)
            room["receiveStock"] = room["receiveStock"].copy() + selected
            if gain:
                player_data["status"]["socialPoint"] += gain
    refresh_opening_clue_flag(player_data, timestamp, state, uid)
    return {}
