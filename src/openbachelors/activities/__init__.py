from ..util.faketime import faketime
from . import checkin, switch
from .base import Activity, check_activities, in_window, table_rows


ACTIVITIES: tuple[Activity, ...] = (checkin.ACTIVITY, switch.ACTIVITY)
check_activities(ACTIVITIES)


def _handlers():
    return {name: activity for activity in ACTIVITIES for name in activity.types}


def live_activities(timestamp: int) -> list[tuple[Activity, str]]:
    """(handler, activity id) of every supported activity inside its table window."""
    handlers = _handlers()
    return [
        (handlers[row["type"]], activity_id)
        for activity_id, row in table_rows()
        if row["type"] in handlers and in_window(row, timestamp) and handlers[row["type"]].supported(activity_id)
    ]


def refresh_activities(player_data, timestamp: int) -> None:
    """Bring the live activities up to date; the state of ended ones stays as the record of what was claimed."""
    for activity, activity_id in live_activities(timestamp):
        if activity.refresh is not None:
            activity.refresh(player_data, activity_id, timestamp)


def overview_items() -> list[dict]:
    """Overview rows for live activities that stay closed; events with stages and no module are reported elsewhere."""
    timestamp, handlers = int(faketime()), _handlers()
    items = []
    for activity_id, row in table_rows():
        if not in_window(row, timestamp):
            continue
        handler = handlers.get(row["type"])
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
