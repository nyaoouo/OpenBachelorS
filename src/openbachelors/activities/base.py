from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..const.filepath import ACTIVITY_TABLE
from ..util.const_json_loader import const_json_loader

if TYPE_CHECKING:
    from fastapi import APIRouter


@dataclass(frozen=True)
class Activity:
    types: tuple[str, ...]                 # activity_table types this module serves
    supported: Callable[[str], bool]       # the rows it needs are readable; never raises
    refresh: Callable[[object, str, int], None] | None = None  # state for login, sync and day change
    router: APIRouter | None = None        # routes only this module uses


def check_activities(activities: Iterable[Activity]) -> None:
    seen = set()
    for activity in activities:
        for name in activity.types:
            if name in seen:
                raise RuntimeError(f"Activity registry: duplicate type {name!r}")
            seen.add(name)


def table_rows():
    return const_json_loader[ACTIVITY_TABLE]["basicInfo"]


def in_window(row, timestamp: int) -> bool:
    return row["startTime"] <= timestamp <= row["rewardEndTime"]
