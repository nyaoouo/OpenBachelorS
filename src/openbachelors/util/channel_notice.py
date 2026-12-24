import json
import logging
from collections import OrderedDict

from .admin_players import existing_player_path
from .channel_likes import POST_ID
from .profile_store import get_opening_profile_lock, write_opening_profile


logger = logging.getLogger(__name__)
MAX_PENDING = 512
_pending = OrderedDict()


def _read_ids(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except ValueError as error:
        logger.warning("Channel read state unavailable: %s", type(error).__name__)
        return None
    if not isinstance(data, list) or not all(isinstance(item, str) and POST_ID.fullmatch(item) for item in data):
        logger.warning("Channel read state has an unexpected shape")
        return None
    return data


async def unread_ids(player_id, post_ids, *, remember_page=False):
    profile = existing_player_path(player_id)
    async with get_opening_profile_lock(profile):
        if remember_page:
            # Only the first post on the unfiltered page can acknowledge the home notice.
            _pending[player_id] = post_ids
            _pending.move_to_end(player_id)
            if len(_pending) > MAX_PENDING:
                _pending.popitem(last=False)
        try:
            seen = _read_ids(profile.parent / "channel" / "read.json")
        except OSError as error:
            logger.warning("Could not read channel read state: %s", type(error).__name__)
            return set()
        if seen is None:
            return set()
        # IDs are opaque. The first overlap in feed order marks the start of older posts.
        new = set()
        for post_id in post_ids:
            if post_id in seen:
                break
            new.add(post_id)
        return new


async def mark_read(player_id, last_seen_id):
    profile = existing_player_path(player_id)
    async with get_opening_profile_lock(profile):
        page = _pending.get(player_id)
        if not page or page[0] != last_seen_id:
            return
        if not profile.is_file():
            return
        path = profile.parent / "channel" / "read.json"
        if _read_ids(path) != page:
            write_opening_profile(path, page)
        _pending.pop(player_id, None)
