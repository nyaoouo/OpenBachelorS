from functools import cache

from ..registry import Registry
from ..util.faketime import faketime
from . import (
    act12side, act13side, act20side,
    act17side, act21side, act24side, act25side, act27side, act29side, act32side, act35side, act36side, act38side, act42side, act44side,
    act45side, act46side, act53side, act54side, act55side,
)
from .base import Activity, SideStoryPlay, in_window, table_rows
from .by_type import (
    act3d0, act4d0, act5d0, act9d0, act42d0, act_dp, act_football, april_fool, arcade, ark_hub, bless_only, boss_rush, checkin_access, checkin_only, checkin_video, checkin_vs,
    collection, enemy_duel, flip_only, float_parade, grid_gacha, grid_gacha_v2, halfidle_verify1, interlock,
    login_only, ministory, multiplay_v3, pray_only, reward_only, switch_only, unique_only, vec_break_v2,
)


def _activities():
    # Imported at call time: the mode imports the missions, which import this package.
    from ..modes.auto_chess_perm import missions

    return (
        checkin_only.ENTRY, switch_only.ENTRY, login_only.ENTRY, pray_only.ENTRY, bless_only.ENTRY,
        checkin_video.ENTRY, checkin_access.ENTRY, checkin_vs.ENTRY, unique_only.ENTRY, reward_only.ENTRY,
        april_fool.ENTRY, collection.ENTRY, flip_only.ENTRY, float_parade.ENTRY, grid_gacha.ENTRY, grid_gacha_v2.ENTRY, missions.ACTIVITY,
    )


ACTIVITIES: Registry[Activity] = Registry("activities", _activities)
# Own play of a side story, live also while the administrator reopens it; act24side comes before act36side
SIDE_STORIES: Registry[SideStoryPlay] = Registry(
    "side-stories",
    lambda: (
        act12side.ENTRY, act13side.ENTRY, act20side.ENTRY,
        act45side.ENTRY, act46side.ENTRY, act53side.ENTRY, act54side.ENTRY, act55side.ENTRY, act17side.ENTRY, act21side.ENTRY,
        act24side.ENTRY, act25side.ENTRY, act27side.ENTRY, act29side.ENTRY, act32side.ENTRY, act35side.ENTRY, act36side.ENTRY, act38side.ENTRY,
        act42side.ENTRY, act44side.ENTRY,
        act3d0.ENTRY, act4d0.ENTRY, act5d0.ENTRY, act9d0.ENTRY, act42d0.ENTRY, halfidle_verify1.ENTRY, interlock.ENTRY, multiplay_v3.ENTRY, ark_hub.ENTRY,
        ministory.ENTRY, arcade.ENTRY, boss_rush.ENTRY, vec_break_v2.ENTRY, act_dp.ENTRY, enemy_duel.ENTRY, act_football.ENTRY,
    ),
)


def live_activities(timestamp: int) -> list[tuple[Activity, str]]:
    """(handler, activity id) of every supported activity inside its table window."""
    return [
        (activity, activity_id)
        for activity_id, row in table_rows()
        if (activity := ACTIVITIES.get(row["type"])) is not None and in_window(row, timestamp)
        and activity.supported(activity_id)
    ]


def refresh_activities(player_data, timestamp: int) -> None:
    """Bring the live activities up to date; the state of ended ones stays as the record of what was claimed."""
    live = live_activities(timestamp)
    for activity, activity_id in live:
        if activity.refresh is not None:
            activity.refresh(player_data, activity_id, timestamp)
    for activity in ACTIVITIES:
        if activity.close and not any(page is activity for page, _ in live):
            activity.close(player_data, timestamp)


@cache
def _mission_pages():
    return tuple(
        (activity, activity_id, row) for activity_id, row in table_rows()
        if (activity := ACTIVITIES.get(row["type"])) is not None and activity.claim_missions is not None
    )


def refresh_activity_missions(player_data, timestamp: int, *, settled_run=None) -> None:
    """Refresh only pages with their own mission counters and claims."""
    from ..mission.missions import hint_activity_missions

    for activity, activity_id, row in _mission_pages():
        if in_window(row, timestamp) and activity.refresh is not None and activity.supported(activity_id):
            missions = player_data["mission"]["missions"]
            before = missions["ACTIVITY"].copy() if "ACTIVITY" in missions else {}
            if settled_run is not None and activity.roguelike_settled is not None:
                activity.roguelike_settled(player_data, activity_id, *settled_run)
            activity.refresh(player_data, activity_id, timestamp)
            hint_activity_missions(player_data, before, missions["ACTIVITY"].copy())


def claim_activity_missions(player_data, mission_ids, activity_id=None) -> list:
    """The items of a claim on the live pages that pay their missions themselves."""
    items, timestamp = [], int(faketime())
    for activity, owner, row in _mission_pages():
        if activity_id is not None and owner != activity_id:
            if activity.mission_alias is None or not activity.mission_alias(player_data, activity_id):
                continue
        if in_window(row, timestamp) and activity.supported(owner):
            items += activity.claim_missions(player_data, owner, mission_ids, timestamp)
    return items


def overview_items() -> list[dict]:
    """Overview rows for live activities that stay closed; events with stages and no module are reported elsewhere."""
    timestamp = int(faketime())
    items = []
    for activity_id, row in table_rows():
        if not in_window(row, timestamp):
            continue
        handler = ACTIVITIES.get(row["type"])
        if handler is None and row["hasStage"] is not True:
            problem = "没有本地代码"
        elif handler is not None and not handler.supported(activity_id):
            problem = "含本地无法处理的表数据或奖励"
        else:
            continue
        items.append({
            "id": f"activity-unsupported:{activity_id}", "state": "off",
            "reason": f"当前活动「{row['name']}」（{row['type']}）{problem}，保持关闭。",
        })
    return items
