"""rogue_6 保密等级: the 行动力 which enemies in the goal cost (battle_event_cost)."""
from ..battle_report import reported_counter


def pay_goal_cost(current, buffs, player_data, payload):
    """Take the 行动力 which the battle report says is lost, down to none left."""
    cost = 0
    for row in buffs:
        if row["key"] != "battle_event_cost":
            continue
        fields = {field["key"]: field for field in row["blackboard"].copy()}
        if fields["id"]["valueStr"] == "rogue_6_ap":
            counted = reported_counter(player_data, payload, fields["event_args"]["valueStr"])
            cost += int(fields["count"]["value"]) * counted
    grid = current["module"]["gridZone"]
    if (paid := min(cost, grid["stepRemain"])) > 0:
        grid["stepRemain"] -= paid
        # With none left the client asks by this flag, and the pursuit or the way back follows.
        grid["needConfirmStepZero"] = grid["stepRemain"] == 0
