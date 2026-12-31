"""crisis 经典合约图标."""
from functools import cache
import json
from pathlib import Path

from ..modes.season_choice import season_choice
from ..resource.state import active_resources


@cache
def archive():
    rows = json.loads(Path("data/official_files.json").read_bytes())["files"]
    return next(row for row in rows if "icons" in row)


@cache
def icon_keys():
    row = archive()
    return {name: row["aliases"].get(name, name) for name in row["icons"]}


def requested():
    return season_choice("crisis") is not None


def published():
    active = active_resources()
    return active is not None and active.settings.get("classicIcons") == archive()["hash"]


def classic_icon(contract_id, near):
    return icon_keys().get(contract_id, near) if published() else near
