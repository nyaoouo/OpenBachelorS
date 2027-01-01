"""Period limits that the admin can reset on a saved account."""
from collections.abc import Callable
from dataclasses import dataclass

from .registry import Entry, Registry


@dataclass(frozen=True, kw_only=True)
class LimitReset(Entry):
    """What a module does when the admin resets the limits; no hook pays out or touches a running attempt."""

    name: str  # in the admin page
    # the admin resets the daily or the weekly limits: (player_data, timestamp)
    day: Callable[[object, int], None] | None = None
    # the admin resets the weekly limits, after every `day`: (player_data, timestamp)
    week: Callable[[object, int], None] | None = None
    # the admin resets only monthly limits: (player_data, timestamp)
    month: Callable[[object, int], None] | None = None
    # the admin resets only seasonal limits: (player_data, timestamp)
    season: Callable[[object, int], None] | None = None


def set_back(row, key, limit):
    """Lower the saved day or time `row[key]` to just before `limit`; an absent or older one stays."""
    if key in row and row[key] >= limit:
        row[key] = limit - 1


def _entries():
    from .activities import limit_reset as activities
    from .building import limit_reset as building
    from .campaign_v2 import limit_reset as campaign_v2
    from .gacha import limit_reset as gacha
    from .mission import limit_reset as mission
    from .modes.auto_chess_perm import limit_reset as auto_chess_perm
    from .modes.rlv2 import limit_reset as rlv2
    from .retro import limit_reset as retro
    from .shop import limit_reset as shop
    from .social import limit_reset as social
    from .special_operator import limit_reset as special_operator
    from .stages import siracusa_map
    from .tower import limit_reset as tower
    from .user import limit_reset as user

    return (
        *mission.ENTRIES,
        *user.ENTRIES,
        gacha.ENTRY,
        *shop.ENTRIES,
        social.ENTRY,
        *building.ENTRIES,
        campaign_v2.ENTRY,
        special_operator.ENTRY,
        retro.ENTRY,
        auto_chess_perm.ENTRY,
        siracusa_map.LIMIT_RESET,
        activities.ENTRY,
        rlv2.ENTRY,
        tower.ENTRY,
    )


LIMIT_RESETS: Registry[LimitReset] = Registry("limit reset", _entries)


def reset_limits(player_data, period, timestamp):
    """Only a weekly reset also resets daily limits."""
    for moment in (("day", "week") if period == "week" else (period,)):
        for hook in LIMIT_RESETS.hooks(moment):
            hook(player_data, timestamp)


def limit_reset_names():
    """The names of what each period resets."""
    return {
        "day": [entry.name for entry in LIMIT_RESETS if entry.day is not None],
        "week": [entry.name for entry in LIMIT_RESETS if entry.day is not None or entry.week is not None],
        "month": [entry.name for entry in LIMIT_RESETS if entry.month is not None],
        "season": [entry.name for entry in LIMIT_RESETS if entry.season is not None],
    }
