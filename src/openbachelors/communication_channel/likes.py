import json
import logging
import re
import time

from ..admin.players import existing_player_path
from ..util.profile_store import get_opening_profile_lock, write_opening_profile


logger = logging.getLogger(__name__)
POST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
VERSION = 1
MAX_LIKES = 1000
MAX_SNAPSHOT = 64 * 1024


class LikesUnreadable(Exception):
    pass


class LikesFull(Exception):
    pass


def _paths(player_id):
    profile = existing_player_path(player_id)
    return profile, profile.parent / "channel" / "likes.json"


def _valid(record):
    return (
        isinstance(record, dict)
        and isinstance(record.get("id"), str)
        and POST_ID.fullmatch(record["id"]) is not None
        and type(record.get("likedAt")) is int
        and (record.get("post") is None or isinstance(record["post"], dict))
    )


def _load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version": VERSION, "likes": []}
    except (OSError, ValueError) as error:
        logger.warning("Channel likes file is unreadable: %s", type(error).__name__)
        raise LikesUnreadable from None
    version = data.get("version") if isinstance(data, dict) else None
    if type(version) is not int or version != VERSION or not isinstance(data.get("likes"), list) or not all(
        _valid(record) for record in data["likes"]
    ):
        logger.warning("Channel likes file has an unexpected shape")
        raise LikesUnreadable
    return data


def _write(profile, path, data):
    # The profile lock is held, so a missing profile means the save was moved away.
    if not profile.is_file():
        raise FileNotFoundError("未找到该开荒存档")
    write_opening_profile(path, data)


def _fit(post):
    if post is None or len(json.dumps(post, ensure_ascii=False).encode("utf-8")) > MAX_SNAPSHOT:
        return None
    return post


async def list_likes(player_id):
    profile, path = _paths(player_id)
    async with get_opening_profile_lock(profile):
        try:
            return _load(path)["likes"]
        except LikesUnreadable:
            return []


async def refresh(player_id, snapshots):
    profile, path = _paths(player_id)
    async with get_opening_profile_lock(profile):
        try:
            data = _load(path)
        except LikesUnreadable:
            return set()
        changed = False
        for record in data["likes"]:
            snapshot = _fit(snapshots.get(record["id"]))
            if snapshot is not None and record["post"] != snapshot:
                record["post"] = snapshot
                changed = True
        if changed:
            try:
                _write(profile, path, data)
            except OSError as error:
                logger.warning("Channel likes refresh failed: %s", type(error).__name__)
        return {record["id"] for record in data["likes"]}


async def add_like(player_id, post_id, post):
    profile, path = _paths(player_id)
    snapshot = _fit(post)
    if post is not None and snapshot is None:
        logger.warning("Channel like snapshot is over %d bytes and was not stored", MAX_SNAPSHOT)
    async with get_opening_profile_lock(profile):
        data = _load(path)
        likes = data["likes"]
        record = next((item for item in likes if item["id"] == post_id), None)
        if record is None:
            if len(likes) >= MAX_LIKES:
                raise LikesFull
            likes.insert(0, {"id": post_id, "likedAt": int(time.time()), "post": snapshot})
        elif record["post"] is None and snapshot is not None:
            record["post"] = snapshot
        else:
            return
        _write(profile, path, data)


async def remove_like(player_id, post_id):
    profile, path = _paths(player_id)
    async with get_opening_profile_lock(profile):
        data = _load(path)
        kept = [record for record in data["likes"] if record["id"] != post_id]
        if len(kept) != len(data["likes"]):
            data["likes"] = kept
            _write(profile, path, data)
