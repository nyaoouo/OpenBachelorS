"""rogue_6 沉沦者的黑流树海: its 行动奖励, what 襁褓生灵 add to it, and the 襁褓生灵 taken there."""
from random import Random

from ...run_economy import economy
from ..base import InitSupport
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..incident_events import option
from ..init_support import SUPPORT
from ..items import apply_run_resource
from ..relic_draw import draw_relics
from ..relic_gifts import FLOOR_ENTERED, zone_rows
from ..relics import set_relic_layers
from .scrap import add_scrap, pioneer_scrap_draw, scrap_progress


BOX, STEPS, VEHICLE_POOL, FLOOR_POOL = "rogue_6_max_weight", "rogue_6_ap", "pool_vehicle", "pool_treasure"
# Run progress: what 襁褓三头犬 and 襁褓羽蛇 of the run before add to the page, (more choices, option ids).
LEGACY_SUPPORT = "legacySupport"
# Run progress: change of the 零件箱 and parts from the page, given once the box exists.
BOX_CHANGE, WAITING_PARTS = "supportBox", "supportParts"
FLOOR_LAYERS = "layer_zone_in_up_elite_down"

INIT_SUPPORT = InitSupport(
    scene="scene_ro6_startbuff_enter",
    options=(
        option("choice_ro6_startbuff_1", (("pool_relic_normal", 1),)),
        option("choice_ro6_startbuff_2", (("rogue_6_gold", 8),)),
        option("choice_ro6_startbuff_3", ((BOX, 2),), (("rogue_6_gold", 6),)),
        option("choice_ro6_startbuff_4", (("pool_relic", 1),), (("rogue_6_hpmax", 2),)),
        option("choice_ro6_startbuff_5", ((VEHICLE_POOL, 1),)),
        option("choice_ro6_startbuff_6", (("pool_relic_rare", 1),), ((BOX, 1),)),
        *(option(f"choice_ro6_startbuff_{6 + number}", ((f"rogue_6_start_{number}", 1),)) for number in range(1, 7)),
    ),
)


class InitSupportMixin:
    """The box and its parts come with the first floor, so that what the page gives of them waits until then."""

    def init_support_extras(self, progress):
        return progress.get(LEGACY_SUPPORT, (0, ()))

    def can_pay(self, current, cost):
        prop = current["player"]["property"]
        if cost["type"] == "GOLD":
            return prop["gold"] >= cost["count"]
        return cost["type"] != "HPMAX" or prop["hp"]["max"] > cost["count"]

    def pay_node_cost(self, current, cost):
        self.credit_node_reward(current, {**cost, "count": -cost["count"]}, "scene")

    def credit_node_reward(self, current, reward, source):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if reward["type"] == "RELIC":
            self.add_run_relic(reward["id"])
        elif reward["type"] == "SCRAP":
            progress.setdefault(WAITING_PARTS, []).append(reward["id"])
        elif reward["id"] == BOX:
            progress[BOX_CHANGE] = progress.get(BOX_CHANGE, 0) + reward["count"]
        else:
            apply_run_resource(current["player"]["property"], reward["type"], reward["count"])

    def resolve_node_pool(self, pool_id, key):
        return pioneer_scrap_draw("MOVE", key, start=self.player_data["rlv2"]["current"]["game"]["start"])

    def unpack_init_support(self, current):
        """Once the box of a new run exists: what the page and its relics put into it."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if SUPPORT not in progress:
            return
        scrap = current["module"]["scrap"]
        scrap["limit"] += progress.get(BOX_CHANGE, 0)
        for item_id in progress.get(WAITING_PARTS, ()):
            add_scrap(scrap, scrap_progress(self.player_data), item_id)
        theme = roguelike_theme(self.theme_id)
        for slot, held in list(current["inventory"]["relic"]):
            if theme["items"][held["id"]]["type"] == "RELIC":
                self.pay_pickup(current, slot, held["id"])

    def zone_steps(self, current):
        """The 行动力 which held relics add in the zone under the cursor."""
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        rows = zone_rows(roguelike_theme(self.theme_id), current["inventory"], FLOOR_ENTERED, zone["id"])
        return sum(count for item_id, count in rows if item_id == STEPS)

    def zone_reached(self, current):
        """Once on each new zone, the first among them: its 行动力, relics and the layer which counts the floors."""
        theme, index = roguelike_theme(self.theme_id), current["player"]["cursor"]["zone"]
        floor = self.logical_floor(index)
        set_relic_layers(theme, current, FLOOR_LAYERS, lambda fields: floor)
        current["module"]["gridZone"]["stepRemain"] += self.zone_steps(current)
        zone_id = current["map"]["zones"][str(index)]["id"]
        rows = zone_rows(theme, current["inventory"], FLOOR_ENTERED, zone_id)
        if count := sum(count for item_id, count in rows if item_id == FLOOR_POOL):
            rng = Random(f"{self.procedural_seed()}:{zone_id}:zone-relics")
            with self.shown_on_arrival(current):
                for item_id, _ in draw_relics(rng, self.relic_candidates(current), count, economy("free.relic_rarity")):
                    self.add_run_relic(item_id)
                    record_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="relic")
