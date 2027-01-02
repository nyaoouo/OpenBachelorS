"""act3autochess 卫戍协议:规程: the running fight on disk, one for each account, so that it outlives the server."""

import json
import logging

from ...const.filepath import OPENING_SAV_DIRPATH
from ...gacha.schedule import write_atomic
from ...util.profile_store import get_opening_profile_path
from ...util.windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)


def _path(account, edition=None):
    name = f"auto_chess_fight_{edition}.json" if edition else "auto_chess_fight.json"
    return get_opening_profile_path(OPENING_SAV_DIRPATH, account).with_name(name)


def content(key, fight):
    values = {}
    for name in fight.KEPT:
        value = getattr(fight, name)
        # Pairs, since JSON would turn number keys into text.
        values[name] = list(value.items()) if isinstance(value, dict) else value
    return json.dumps({"key": key, "fight": values}, default=list).encode()


def write(account, data, edition=None):
    try:
        retry_windows_sharing(write_atomic, _path(account, edition), data)
    except OSError:
        logger.exception("Could not save a running fight")


def restore(account, key, fight, edition=None):
    """Give a new object of the fight what the saved one of the same `key` knew."""
    try:
        saved = json.loads(retry_windows_sharing(_path(account, edition).read_bytes))
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        logger.exception("Could not read a saved fight")
        return
    if saved["key"] == key:
        for name in fight.KEPT:
            setattr(fight, name, type(getattr(fight, name))(saved["fight"][name]))
