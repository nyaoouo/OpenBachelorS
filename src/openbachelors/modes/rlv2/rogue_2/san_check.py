"""rogue_2 水月与深蓝之树, module SANCHECK: 灯火 (modules.rogue_2.sanCheck)."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..base import ThemeModule
from ..game import roguelike_theme
from ..relics import relic_fields
from .challenge import WATER_PERCEPTION


# Run progress: {"version", "mutation"}; only a run which has it follows the lamp and die rules of every floor.
WATER_RULES = "mizukiWater"
BATTLE_LOSS = "battle_san_scale"


def initialize_water(current, sanity, dice=1):
    current["module"]["san"] = {"sanity": sanity}
    current["module"]["dice"] = {"id": "rogue_2_dice_1", "count": dice}


def start_lamp(preset, difficulty_buffs):
    """The lamp of a new run."""
    if preset == WATER_PERCEPTION:
        return 70
    lamp = 100
    for buff in difficulty_buffs:
        fields = {row["key"]: row for row in buff["blackboard"]}
        if buff["key"] == "immediate_cost" and fields["id"]["valueStr"] == "rogue_2_san":
            lamp -= int(fields["count"]["value"])
    return lamp


def lamp_range(current):
    """The sanRanges row of the lamp as it stands."""
    ranges = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_2"]["sanCheck"]["sanRanges"]
    lamp = current["module"]["san"]["sanity"]
    return min((row for _, row in ranges if lamp <= row["sanMax"]), key=lambda row: row["sanMax"])


def change_water_lamp(current, amount):
    lamp = current["module"]["san"]
    before = lamp["sanity"]
    lamp["sanity"] = max(0, min(100, before + amount))
    return lamp["sanity"] - before


def _battle_loss(current, loss):
    """The loss after the held 灯油; local: two of them add up, as other shares of the table do."""
    scales = relic_fields(roguelike_theme("rogue_2"), current["inventory"], BATTLE_LOSS)
    return round(loss * max(0, 1 + sum(fields["scale"]["value"] for fields in scales)))


def settle_battle_lamp(current, life, *, hit_loss):
    """Lower the lamp after a battle by the life it left, shield not counted."""
    if type(life) not in (int, float) or not 0 <= life < float("inf"):
        return None
    hp = current["player"]["property"]["hp"]
    loss = _battle_loss(current, hit_loss * (life < hp["current"]) + 5 * (life * 2 < hp["max"]))
    if loss:
        change_water_lamp(current, -loss)
    return life


def settle_ordinary_lamp(current, progress, preset, life):
    """The loss of a run which follows the water rules; 深度排异 has its own."""
    if WATER_RULES in progress and preset != WATER_PERCEPTION:
        settle_battle_lamp(current, life, hit_loss=5)


ENTRY = ThemeModule(id="SANCHECK")
