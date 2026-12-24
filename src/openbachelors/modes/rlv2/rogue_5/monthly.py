"""rogue_5 岁的界园志异: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import normal_endings


CANDLE_TASK = "rogue_5_task_14"


def _candle_unlocked(progress):
    if progress is None:
        return False
    endings = normal_endings(progress)
    return "ro5_ending_2" in endings and endings["ro5_ending_2"] > 0


def _route_tasks_open(detail, progress):
    endings = normal_endings(progress)
    return any(ending in endings and endings[ending] > 0 for ending, _ in detail["endings"])


def _task_open(row, progress, route_tasks):
    return row["id"] != CANDLE_TASK or _candle_unlocked(progress)


def _task_counted(task_id, game, progress, run_progress):
    # Only the local NORMAL 0 route produces candle facts.
    return task_id != CANDLE_TASK or (
        game["mode"] == "NORMAL" and game["modeGrade"] == 0 and _candle_unlocked(progress)
    )


_ACTION_FACTS = {
    "CopperDraw": ("yan_copper_draw", "yan_copper_redraw"),
    "CandleCharacter": ("yan_candle",),
}


def _task_count(row, facts, detail):
    kinds = _ACTION_FACTS.get(row["template"])
    return None if kinds is None else sum(fact["kind"] in kinds for fact in facts)


MONTHLY = Monthly(
    squad_relics=("fight_15", "blockg_2", "legacy_18", "legacy_46", "fight_2", "legacy_80", "fight_4", "legacy_57"),
    route_tasks={
        "CopperDraw": lambda row: True,
        "CandleCharacter": lambda row: row["id"] == CANDLE_TASK,
    },
    route_tasks_open=_route_tasks_open,
    task_open=_task_open,
    task_counted=_task_counted,
    task_count=_task_count,
)
