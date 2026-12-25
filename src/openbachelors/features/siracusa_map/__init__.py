"""siracusa_map (act21side 叙拉古人): the mod which opens the opera page from the permanent map."""
from pathlib import Path

from ..base import Feature


CLIENT_SCRIPT = Path(__file__).with_name("client") / "index.js"


def _client_script() -> bytes | None:
    from ...util.player_data import is_opening_mode

    # The like route answers in opening mode only.
    return CLIENT_SCRIPT.read_bytes() if is_opening_mode() else None


ENTRY = Feature(id="siracusa_map", client_script=_client_script)
