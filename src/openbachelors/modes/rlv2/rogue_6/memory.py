"""追忆 of 愈创之心: floor IV once more, on another map, in place of the next floor."""
from ..game import RUN_PROGRESS
from ..recruit import mark_relic_spent
from .incidents import MEMORY
from .rules import BLACKFLOW_MEMORY, MEMORY_ZONE
from .weather import WEATHER_FERTILE, WEATHER_NEW_LAND


_FLOOR = 4


def memory_floors(progress):
    """How many more floors the run has seen by 追忆 (PRTS: the second floor IV counts as a new one)."""
    return int(BLACKFLOW_MEMORY in progress)


class MemoryMixin:
    """The second floor IV has a zone index and draws of its own; its record says whether the run stands on it."""

    def in_memory(self):
        record = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_MEMORY)
        return record is not None and record["inside"]

    def procedural_seed(self):
        seed = super().procedural_seed()
        return f"{seed}:memory" if seed is not None and self.in_memory() else seed

    def logical_floor(self, zone_index):
        if zone_index in (MEMORY_ZONE["index"], MEMORY_ZONE["side"]):
            return _FLOOR
        return super().logical_floor(zone_index)

    def side_zone_index(self, index):
        """The side floor of the second floor IV leaves the one of the first floor IV on the map."""
        return MEMORY_ZONE["side"] if self.in_memory() else super().side_zone_index(index)

    def open_memory(self):
        """The slot of a held 追忆 which has not worked yet, else None."""
        relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
        return next(
            (slot for slot, relic in relics if relic["id"] == MEMORY and ("spent" not in relic or not relic["spent"])),
            None,
        )

    def next_zone(self, zone_index):
        if zone_index == MEMORY_ZONE["index"]:
            return super().next_zone(self.get_zone_idx(_FLOOR - 1))
        if self.has_route_rules() and zone_index == self.get_zone_idx(_FLOOR - 1) and self.open_memory():
            return MEMORY_ZONE["index"], _FLOOR
        return super().next_zone(zone_index)

    def add_procedural_floor(self, floor, seed, index=None):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if index == MEMORY_ZONE["index"]:
            current, slot = self.player_data["rlv2"]["current"], self.open_memory()
            mark_relic_spent(current, slot)
            # The client's relic row shows a used relic by this field.
            current["inventory"]["relic"][slot]["used"] = True
            progress[BLACKFLOW_MEMORY] = {"inside": True}
        elif BLACKFLOW_MEMORY in progress:
            progress[BLACKFLOW_MEMORY]["inside"] = False
        super().add_procedural_floor(floor, self.procedural_seed(), index)

    def build_layout(self, index, floor, seed, types, *, destination=None):
        zone = super().build_layout(index, floor, seed, types, destination=destination)
        if index == MEMORY_ZONE["index"]:
            zone["id"] = MEMORY_ZONE["id"]
        return zone

    def wanted_contents(self, floor):
        """An event of the endings that was played on an earlier floor does not come again."""
        rows = super().wanted_contents(floor)
        if not self.in_memory():
            return rows
        current = self.player_data["rlv2"]["current"]
        grids = current["module"]["gridZone"]["zones"]
        played = {
            node["realContent"]["scene"] for _, zone in current["map"]["zones"] for _, node in zone["nodes"]
            if "realContent" in node and grids[zone["id"]]["nodes"][node["index"]]["state"] == 2
        }
        return [row for row in rows if row["kind"] != "incident" or row["realContent"]["scene"] not in played]

    def natural_weathers(self):
        """The weathers that come to a floor by themselves; None for the usual ones."""
        return (WEATHER_NEW_LAND, WEATHER_FERTILE) if self.in_memory() else None
