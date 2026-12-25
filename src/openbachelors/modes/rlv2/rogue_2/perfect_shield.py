"""rogue_2 水月与深蓝之树: the shield of the 危机感 talents after a perfect battle."""
from ..game import RUN_PROGRESS
from ..meta import opening_roguelike_talent_ids
from .san_check import WATER_RULES


# (talent, the life above which it pays); the two do not add up.
TALENTS = (("rogue_2_outbuff_25", 10), ("rogue_2_outbuff_27", 8))


def pay_perfect_shield(route, current, earn):
    """One shield for a won battle without a lost life, added to the battle's `earn`."""
    if earn["damage"] or WATER_RULES not in route.player_data.extra_save.save_obj[RUN_PROGRESS]:
        return
    talents = opening_roguelike_talent_ids(route.player_data, route.theme_id, current["game"])
    prop = current["player"]["property"]
    if any(talent in talents and prop["hp"]["current"] > life for talent, life in TALENTS):
        prop["shield"] += 1
        earn["shield"] += 1
