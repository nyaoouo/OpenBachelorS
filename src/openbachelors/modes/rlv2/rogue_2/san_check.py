"""rogue_2 水月与深蓝之树, module SANCHECK: 灯火 (modules.rogue_2.sanCheck)."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..base import ThemeModule
from ..game import roguelike_theme
from ..relics import relic_fields
from .challenge import DEEP_REJECTION
from .hidden_road import show_hidden_roads


# Run progress: {"version", "mutation"}; only a run which has it follows the lamp and die rules of every floor.
WATER_RULES = "mizukiWater"
BATTLE_LOSS = "battle_san_scale"
# 回响：探索, under which every loss of lamp on the floor counts twice.
EXPLORATION = "rogue_2_variation_1"


def initialize_water(current, sanity, dice=1):
    current["module"]["san"] = {"sanity": sanity}
    current["module"]["dice"] = {"id": "rogue_2_dice_1", "count": dice}


def start_lamp(difficulty_buffs):
    """The lamp of a new run."""
    lamp = economy("lamp.start")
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


def lamp_loss(current, count):
    """What a loss of so much lamp takes on the floor under the cursor."""
    zones, zone = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
    doubled = zone in zones and EXPLORATION in zones[zone]["variation"].copy()
    return count * 2 if doubled else count


def change_water_lamp(current, amount):
    if amount < 0:
        amount = -lamp_loss(current, -amount)
    lamp = current["module"]["san"]
    before = lamp["sanity"]
    lamp["sanity"] = max(0, min(100, before + amount))
    if lamp["sanity"] != before:
        show_hidden_roads(current)
    return lamp["sanity"] - before


def _battle_loss(current, loss):
    """The loss after the held 灯油; local: two of them add up, as other shares of the table do."""
    scales = relic_fields(roguelike_theme("rogue_2"), current["inventory"], BATTLE_LOSS)
    return round(loss * max(0, 1 + sum(fields["scale"]["value"] for fields in scales)))


def settle_battle_lamp(current, life):
    """Lower the lamp after a battle by the life it left, shield not counted."""
    if type(life) not in (int, float) or not 0 <= life < float("inf"):
        return None
    hp = current["player"]["property"]["hp"]
    loss = _battle_loss(current, economy("lamp.hit_loss") * (life < hp["current"]) + 5 * (life * 2 < hp["max"]))
    if loss:
        change_water_lamp(current, -loss)
    return life


def settle_ordinary_lamp(current, progress, preset, life):
    """The loss of a run which follows the water rules; 深度排异 settles it with the report."""
    if WATER_RULES in progress and preset not in DEEP_REJECTION:
        settle_battle_lamp(current, life)


ENTRY = ThemeModule(id="SANCHECK")
