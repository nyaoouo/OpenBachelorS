"""rogue_3 探索者的银凇止境, module VISION: 抗干扰指数 (modules.rogue_3.vision)."""
from ...run_economy import economy
from ..base import ThemeModule
from ..game import RUN_PROGRESS, record_roguelike_fact
from .paradigm import vision_fell
from .relics import pay_change
from .rules import add_vision


VISION = "rogue_3_vision"
ENTRY = ThemeModule(id="VISION")


def note_vision(run, current):
    """After a gain of an investigation: a fact for each new highest value of the index, which its task reads."""
    if current["game"]["mode"] != "CHALLENGE" or "vision" not in current["module"]:
        return
    value = current["module"]["vision"]["value"]
    facts = run.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
    if value > max((fact.get("vision", 0) for fact in facts), default=0):
        record_roguelike_fact(run.player_data, "vision_peak", vision=value)


def lose_vision(run, current, count):
    """The index falls, down to 0; every loss of it goes through here."""
    module = current["module"]
    if "vision" in module and module["vision"]["value"] > 0:
        add_vision(current, -min(count, module["vision"]["value"]))
        vision_fell(run, current)
        pay_change(run, current, VISION)


def pay_floor_cost(run, current, zone_id):
    """难度12: the index falls on entering floors I, III and V; an investigation can take from it on each floor."""
    if loss := economy("explore.vision_loss"):
        lose_vision(run, current, loss)
    for buff in run.get_difficulty_buff_lst(current["game"]["modeGrade"]):
        if buff["key"] != "zone_into_cost":
            continue
        fields = {field["key"]: field for field in buff["blackboard"]}
        if fields["id"]["valueStr"] == VISION and fields["zone"]["valueStr"] == zone_id:
            lose_vision(run, current, int(fields["count"]["value"]))
