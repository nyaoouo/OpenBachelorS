"""rogue_2 水月与深蓝之树: what the difficulty rows hand out on a floor."""


def floor_gifts(route, current):
    """The ids of the zone_into_reward rows of this run's difficulty for the floor under the cursor."""
    zone_id = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["id"]
    for buff in route.get_difficulty_buff_lst(current["game"]["modeGrade"]):
        fields = {row["key"]: row for row in buff["blackboard"]}
        if buff["key"] == "zone_into_reward" and fields["zone"]["valueStr"] == zone_id:
            yield fields["id"]["valueStr"]
