from ..registry import Registry
from ..util.faketime import faketime
from . import act24side, act36side, act45side, act53side, act54side, act55side
from .base import Activity, SideStoryPlay, in_window, table_rows
from .by_type import checkin_only, ministory, switch_only


ACTIVITIES: Registry[Activity] = Registry("activities", lambda: (checkin_only.ENTRY, switch_only.ENTRY))
# Own play of a side story, live also while the administrator reopens it; act24side comes before act36side
SIDE_STORIES: Registry[SideStoryPlay] = Registry(
    "side-stories",
    lambda: (
        act45side.ENTRY, act53side.ENTRY, act54side.ENTRY, act55side.ENTRY, act24side.ENTRY, act36side.ENTRY,
        ministory.ENTRY,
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
    for activity, activity_id in live_activities(timestamp):
        if activity.refresh is not None:
            activity.refresh(player_data, activity_id, timestamp)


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
