"""rogue_2 水月与深蓝之树, module SANCHECK: 灯火 (modules.rogue_2.sanCheck)."""
from ..base import ThemeModule


WATER_REROLL_AVAILABLE = "waterSanRerollAvailable"
WATER_SELF_REVIEW = "rogue_2_outbuff_36"


def initialize_water(current, sanity):
    current["module"]["san"] = {"sanity": sanity}
    current["module"]["dice"] = {"id": "rogue_2_dice_1", "count": 1}


def change_water_lamp(current, amount):
    lamp = current["module"]["san"]
    before = lamp["sanity"]
    lamp["sanity"] = max(0, min(100, before + amount))
    return lamp["sanity"] - before


def settle_water_perception_lamp(current, life):
    if type(life) not in (int, float) or not 0 <= life < float("inf"):
        return None
    hp = current["player"]["property"]["hp"]
    loss = 10 * (life < hp["current"]) + 5 * (life * 2 < hp["max"])
    if loss:
        change_water_lamp(current, -loss)
    return life


ENTRY = ThemeModule(id="SANCHECK")
