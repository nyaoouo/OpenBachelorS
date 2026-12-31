"""deep_sea (act17side 愚人号): the mod for the chests of the permanent map and the compass counter of the rerun."""
from pathlib import Path

from ..base import Feature


CLIENT_SCRIPT = Path(__file__).with_name("client") / "index.js"


def _client_script() -> bytes | None:
    from ...util.player_data import is_opening_mode

    # The chest route answers in opening mode only.
    return CLIENT_SCRIPT.read_bytes() if is_opening_mode() else None


ENTRY = Feature(id="deep_sea", client_script=_client_script)
