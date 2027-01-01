"""rogue_6 赤金条: one which reaches the goal brings 光彩松露 after the battle (https://prts.wiki/w/赤金条)."""
from ..battle_report import enemy_totals, report_stats


GOLD_BAR = "enemy_2142_shsggd"
TRUFFLE = "rogue_6_scrap_G_11"


def add_goal_part(current, player_data, payload, stage_id, reward):
    """A won battle: one more row on its reward when the report counts the bar in the goal."""
    if "scrap" not in current["module"]:
        return
    stats = report_stats(player_data, payload, stage_id, True)
    if GOLD_BAR in enemy_totals(stats, "REACH_EXIT", 2, "DEADLIKE_REACH_EXIT", 4):
        groups = reward["rewards"]
        groups.append({"index": len(groups), "done": False, "items": [{"sub": 0, "id": TRUFFLE, "count": 1}]})
