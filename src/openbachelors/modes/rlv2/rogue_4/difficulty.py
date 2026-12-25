"""rogue_4 萨卡兹的无终奇语: what the difficulty rows hand out on a floor."""


def floor_gifts(run, current, zone_id):
    """(item or pool id, count) of the zone_into_reward rows of this run's difficulty for a floor."""
    for buff in run.get_difficulty_buff_lst(current["game"]["modeGrade"]):
        fields = {field["key"]: field for field in buff["blackboard"]}
        if buff["key"] == "zone_into_reward" and fields["zone"]["valueStr"] == zone_id:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])
