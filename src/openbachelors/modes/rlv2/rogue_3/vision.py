"""rogue_3 探索者的银凇止境, module VISION: 抗干扰指数 (modules.rogue_3.vision)."""
from ..base import ThemeModule
from .paradigm import vision_fell
from .relics import pay_change
from .rules import add_vision


VISION = "rogue_3_vision"
ENTRY = ThemeModule(id="VISION")


def lose_vision(run, current, count):
    """The index falls, down to 0; every loss of it goes through here."""
    module = current["module"]
    if "vision" in module and module["vision"]["value"] > 0:
        add_vision(current, -min(count, module["vision"]["value"]))
        vision_fell(run, current)
        pay_change(run, current, VISION)


def pay_floor_cost(run, current, zone_id):
    """难度12: the index falls on entering floors I, III and V."""
    for buff in run.get_difficulty_buff_lst(current["game"]["modeGrade"]):
        if buff["key"] != "zone_into_cost":
            continue
        fields = {field["key"]: field for field in buff["blackboard"]}
        if fields["id"]["valueStr"] == VISION and fields["zone"]["valueStr"] == zone_id:
            lose_vision(run, current, int(fields["count"]["value"]))
