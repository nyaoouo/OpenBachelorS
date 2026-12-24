import json
from pathlib import Path
from stat import S_ISDIR, S_ISREG


LEGACY_OPENING_STATE_EPOCH = 0
OPENING_STATE_EPOCH = 1
OPENING_STATE_EPOCH_PATH = Path("admin_data/obc-state-epoch.json")


def read_opening_state_epoch():
    path = OPENING_STATE_EPOCH_PATH
    if not S_ISDIR(path.parent.stat().st_mode):
        raise NotADirectoryError(path.parent)
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        # A legacy state root has no marker.
        return 0
    if not S_ISREG(mode):
        raise ValueError("Opening state epoch marker is not a regular file")

    marker = json.loads(path.read_bytes())
    if (
        not isinstance(marker, dict)
        or type(marker.get("schema")) is not int
        or marker["schema"] != 1
        or type(marker.get("epoch")) is not int
        or marker["epoch"] < 0
    ):
        raise ValueError("Invalid opening state epoch marker")
    return marker["epoch"]


def complete_opening_state_upgrade():
    from ..resource.publications import json_bytes, write_atomic

    current = read_opening_state_epoch()
    if current == LEGACY_OPENING_STATE_EPOCH:
        write_atomic(OPENING_STATE_EPOCH_PATH, json_bytes({"schema": 1, "epoch": OPENING_STATE_EPOCH}))
    elif current != OPENING_STATE_EPOCH:
        raise ValueError("Opening state is newer than this runtime")
    return OPENING_STATE_EPOCH
