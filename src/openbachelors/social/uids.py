import asyncio
import logging
import re

from . import friends
from ..admin.players import existing_player_path, profile_view
from ..building.clue import CLUE_DELIVERIES
from ..building.meeting import MEETING_CLOCK, meeting_room
from ..building.visit import PARTY_REWARDS, VISITS
from ..const.filepath import OPENING_SAV_DIRPATH
from ..util.profile_store import (
    get_opening_profile_lock,
    iter_opening_profiles,
    load_opening_profile,
    write_opening_profile,
)


logger = logging.getLogger(__name__)
UID_MOVES = "uidMoves"
renumber_lock = asyncio.Lock()


def _renamed_keys(values, moves):
    return {moves.get(uid, uid): value for uid, value in values.items()}


def _publish_moves(state, moves):
    """Renames the uids in the shared file and leaves the moves there until every save has followed."""
    def moved(uid):
        return moves.get(uid, uid)

    state["uids"] = {name: moved(uid) for name, uid in state["uids"].items()}
    state["friends"] = [sorted(map(moved, pair)) for pair in state["friends"]]
    state["requests"] = [[moved(sender), moved(target)] for sender, target in state["requests"]]
    if "starFriendList" in state:
        state["starFriendList"] = {
            moved(uid): list(map(moved, stars)) for uid, stars in state["starFriendList"].items()
        }
    if CLUE_DELIVERIES in state:
        deliveries = {}
        for row in state[CLUE_DELIVERIES].values():
            row["sender"], row["target"] = moved(row["sender"]), moved(row["target"])
            row["clue"]["uid"] = int(row["sender"])
            deliveries[f"{row['sender']}:{row['ownedId']}"] = row
        state[CLUE_DELIVERIES] = deliveries
    if VISITS in state:
        state[VISITS] = _renamed_keys(state[VISITS], moves)
        for records in state[VISITS].values():
            for record in records:
                record["uid"] = moved(record["uid"])
    # A save that has not followed an earlier move goes straight to the newest uid.
    state[UID_MOVES] = {old: moved(uid) for old, uid in state.get(UID_MOVES, {}).items()} | moves
    write_opening_profile(friends.OPENING_SOCIAL_PATH, state)


def _move_clues(room, clock, moves):
    changed = False
    for field in ("ownStock", "receiveStock"):
        stock = room[field].copy()
        if any(str(clue["uid"]) in moves for clue in stock):
            # Clue ids keep the old number: they are opaque and a running client still holds them.
            room[field] = [{**clue, "uid": int(moves.get(str(clue["uid"]), clue["uid"]))} for clue in stock]
            changed = True
    for clue in (room["dailyReward"] if "dailyReward" in room else None, clock.get("reserved")):
        if clue is not None and str(clue["uid"]) in moves:
            clue["uid"] = int(moves[str(clue["uid"])])
            changed = True
    return changed


def _move_profile(profile, moves):
    view = profile_view(profile)
    changed = False
    if view["status"]["uid"] in moves:
        view["status"]["uid"] = moves[view["status"]["uid"]]
        changed = True
    extra = profile["extra"]
    meeting = meeting_room(view)
    if meeting is not None and _move_clues(meeting[1], extra.get(MEETING_CLOCK, {}), moves):
        changed = True
    for holder, key in (
        (extra, friends.FRIEND_VISITS), (extra, friends.FRIEND_ALIASES), (extra.get(PARTY_REWARDS, {}), "received"),
    ):
        if key in holder and not moves.keys().isdisjoint(holder[key]):
            holder[key] = _renamed_keys(holder[key], moves)
            changed = True
    return changed


async def _move_profiles():
    """Safe to repeat: a new uid is never one of the old ones in the pending moves."""
    moves = friends.read_opening_social().get(UID_MOVES)
    if moves is None:
        return
    complete = True
    for _, path in iter_opening_profiles(OPENING_SAV_DIRPATH):
        async with get_opening_profile_lock(path):
            try:
                profile = await load_opening_profile(path)
                if profile is not None and _move_profile(profile, moves):
                    write_opening_profile(path, profile)
            except (OSError, TypeError, ValueError, KeyError):
                logger.exception("Could not rename the player uids in %s", path)
                complete = False
    if complete:
        state = friends.read_opening_social()
        del state[UID_MOVES]
        write_opening_profile(friends.OPENING_SOCIAL_PATH, state)


async def migrate_opening_uids():
    async with renumber_lock:
        state = friends.read_opening_social()
        if friends.RANDOM_UIDS not in state:
            old = set(state["uids"].values())
            moves = {}
            for uid in state["uids"].values():
                moves[uid] = friends.draw_opening_uid(old.union(moves.values()))
            state[friends.RANDOM_UIDS] = True
            _publish_moves(state, moves)
            logger.info("Gave %d players a random uid", len(moves))
        await _move_profiles()


def player_uid(player_id):
    if not existing_player_path(player_id).is_file():
        raise FileNotFoundError("未找到该开荒存档")
    return friends.get_opening_public_uid(player_id)


async def change_player_uid(player_id, uid):
    uid = uid.strip()
    if not re.fullmatch(r"[0-9]{1,9}", uid) or int(uid) == 0:
        raise ValueError("UID 需为 1 至 999999999 的数字。")
    uid = str(int(uid))
    async with renumber_lock:
        old = player_uid(player_id)
        if uid == old:
            return uid
        state = friends.read_opening_social()
        if uid in state["uids"].values() or uid in state.get(UID_MOVES, {}):
            raise ValueError("该 UID 已被其他玩家使用。")
        _publish_moves(state, {old: uid})
        await _move_profiles()
    return uid
