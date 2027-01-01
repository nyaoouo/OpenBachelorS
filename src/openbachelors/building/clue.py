from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from .rooms import building_error
from .visit import CLUE_DATA
from ..user.guide import mapping_items
from ..mission.missions import mission_day, record_opening_mission_progress
from ..util.profile_store import profile_id, write_opening_profile
from ..social.friends import (
    OPENING_SOCIAL_PATH,
    friend_ids,
    profile_by_uid,
    social_context,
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
        uid = state["uids"].get(profile_id(player_data.opening_profile_path))
    flags = player_data["pushFlags"]
    waiting = int(bool(uid and pending_opening_clues(player_data, state, uid, timestamp)))
    if flags["hasClues"] != waiting:
        flags["hasClues"] = waiting


def reconcile_opening_clue_transfers(player_data, room, timestamp):
    state = read_opening_social()
    uid = state["uids"].get(profile_id(player_data.opening_profile_path))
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
        player_data["status"]["socialPoint"] += const_json_loader[CLUE_DATA]["transferBonus"] * len(sent)
        record_opening_mission_progress(player_data, "SendClue", len(sent))
    if expired_keys:
        # A caller can run multiple clock passes on the same unsaved room.
        peer = profile_by_uid(state, uid)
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
    for kind, clue_id in list(mapping_items(board)):
        if clue_id in expired:
            del board[kind]
    # An expired gift still in the ledger must remain consumed if the clock moves back.
    delivered_ids = {row["clue"]["id"] for row in deliveries.values() if row["target"] == uid}
    for clue_id in expired - delivered_ids:
        del receipts[clue_id]


def get_opening_clue_box(player_data, timestamp):
    state, uid = social_context(player_data)
    refresh_opening_clue_flag(player_data, timestamp, state, uid)
    return {"box": list(pending_opening_clues(player_data, state, uid, timestamp).values())}


def _recipient_room(friend):
    from .meeting import meeting_room

    meeting = meeting_room(friend) if friend is not None else None
    if meeting and meeting[0]["level"] > 0 and meeting[0]["state"] in (1, 2):
        return meeting[1]


def _sent_today(row, timestamp):
    # The shared gift keeps its expiry, including after the recipient collects it.
    return mission_day(row["clue"]["ts"] - CLUE_LIFETIME) == mission_day(timestamp)


def friend_clue_info(profile, state, viewer, peer, timestamp):
    room = _recipient_room(profile)
    board = [kind for kind, _ in mapping_items(room["board"])] if room is not None else []
    received, sent = 0, []
    for row in state.get(CLUE_DELIVERIES, {}).values():
        if row["clue"]["ts"] <= timestamp:
            continue
        if row["sender"] == peer and row["target"] == viewer:
            received += 1
        if row["sender"] == viewer and row["target"] == peer and _sent_today(row, timestamp):
            sent.append(row["clue"]["type"])
    return {"board": board, "clueSendToMe": received, "clueReceiveFromMe": sent}


def _queue_gift(state, uid, status, friend_id, clue, timestamp):
    clue_id = clue["id"]
    gift = {
        **clue,
        "id": f"gift-{uid}-{clue_id}",
        "uid": int(uid),
        "name": status["nickName"],
        "nickNum": status["nickNumber"],
        "ts": timestamp + CLUE_LIFETIME,
    }
    state.setdefault(CLUE_DELIVERIES, {})[f"{uid}:{clue_id}"] = {
        "sender": uid, "target": friend_id, "ownedId": clue_id, "clue": gift,
    }


def publish_opening_clue(player_data, room, friend_id, clue_id, timestamp):
    state, uid = social_context(player_data)
    previous = state.get(CLUE_DELIVERIES, {}).get(f"{uid}:{clue_id}")
    if previous is not None:
        if previous["target"] == friend_id:
            return {}
        return building_error("The clue has already been sent", "building_clue_unavailable")
    if friend_id not in friend_ids(state, uid):
        return building_error("The player is not a friend", "building_clue_not_friend")
    if _recipient_room(profile_by_uid(state, friend_id)) is None:
        return building_error("The friend's meeting room is unavailable", "building_meeting_unavailable")
    stock = room["ownStock"].copy()
    clue = next((entry for entry in stock if entry["id"] == clue_id and not entry["inUse"]), None)
    if clue is None:
        return building_error("The clue cannot be sent", "building_clue_unavailable")
    _queue_gift(state, uid, player_data["status"], friend_id, clue, timestamp)
    # The recipient can see the committed delivery even if the sender profile save fails.
    write_opening_profile(OPENING_SOCIAL_PATH, state)
    reconcile_opening_clue_transfers(player_data, room, timestamp)
    return {}


def publish_duplicate_clues(player_data, room, timestamp):
    """Keep one loose owned clue per category and give the rest to friends missing it."""
    stock = {}
    for clue in room["ownStock"].copy():
        if not clue["inUse"]:
            stock.setdefault(clue["type"], []).append(clue)
    recipients = {kind: [] for kind, clues in stock.items() if len(clues) > 1}
    if not recipients:
        return {"count": 0, "soptAdd": 0}
    state, uid = social_context(player_data)
    delivered = {
        (row["target"], row["clue"]["type"]) for row in state.get(CLUE_DELIVERIES, {}).values()
        if row["sender"] == uid and _sent_today(row, timestamp)
    }
    sent = {}
    for friend_id in friend_ids(state, uid):
        friend = profile_by_uid(state, friend_id)
        target = _recipient_room(friend)
        if target is None:
            continue
        pending = pending_opening_clues(friend, state, friend_id, timestamp)
        waiting = {gift["type"] for gift in pending.values()}
        for kind, candidates in recipients.items():
            if kind not in target["board"] and kind not in waiting and (friend_id, kind) not in delivered:
                candidates.append(friend_id)
                sent[friend_id] = 0
    # Give the least widely needed clues first so the others can reach different friends.
    for kind in sorted(recipients, key=lambda key: len(recipients[key])):
        clues = stock[kind]
        for friend_id in sorted(recipients[kind], key=sent.get)[:len(clues) - 1]:
            _queue_gift(state, uid, player_data["status"], friend_id, clues.pop(), timestamp)
            sent[friend_id] += 1
    count = sum(sent.values())
    if count:
        write_opening_profile(OPENING_SOCIAL_PATH, state)
        reconcile_opening_clue_transfers(player_data, room, timestamp)
    return {"count": count, "soptAdd": count * const_json_loader[CLUE_DATA]["transferBonus"]}


def take_opening_clues(player_data, room, clue_ids, timestamp, *, receive):
    state, uid = social_context(player_data)
    pending = pending_opening_clues(player_data, state, uid, timestamp)
    selected = [pending[clue_id] for clue_id in dict.fromkeys(clue_ids) if clue_id in pending]
    if selected:
        extra = player_data.extra_save.save_obj
        receipts = extra.setdefault(CLUE_RECEIPTS, {})
        for clue in selected:
            receipts[clue["id"]] = clue["ts"]
        if receive:
            day = mission_day(timestamp)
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
