"""The current month's task board, separate from the monthly squads and the expedition."""
from ...limit_reset import LimitReset
from .game import RUN_PROGRESS
from .month_mission import (
    RUN_MONTH_MISSION, _BOARD_OCCURRENCES, _SAVED_BOARDS, _period_and_occurrence, refresh_roguelike_month_board,
)


def _month(player_data, timestamp):
    if "rlv2" not in player_data or "outer" not in player_data["rlv2"]:
        return
    extra = player_data.extra_save.save_obj
    captured = extra.get(RUN_PROGRESS, {}).get(RUN_MONTH_MISSION)
    for theme, progress in player_data["rlv2"]["outer"]:
        occurrence = extra.get(_BOARD_OCCURRENCES, {}).pop(theme, None)
        if occurrence is None:
            _, occurrence = _period_and_occurrence(theme, timestamp)
        if occurrence is not None:
            extra.get(_SAVED_BOARDS, {}).pop(occurrence, None)
        if "mission" in progress:
            del progress["mission"]
        refresh_roguelike_month_board(progress, theme, timestamp, extra)
        # A run already under way must not earn points on the replacement board.
        if captured and captured["theme"] == theme:
            captured["slots"] = {}


ENTRY = LimitReset(id="rlv2_month", name="集成战略月度任务", month=_month)
