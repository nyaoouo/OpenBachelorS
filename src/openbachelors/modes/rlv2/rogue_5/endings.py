"""rogue_5 岁的界园志异: settlement zones for 岁兽残识 and the last two endings."""
from .ending_5 import ENDING, FINALE_ZONE
from .sky import SKY, in_sky


def end_zone(current, progress, level, zone, ending):
    if in_sky(current):
        return progress[SKY]["trip"]["floor"], current["map"]["zones"][str(zone)]["id"]
    zones = current["map"]["zones"]
    if level == 6 and str(zone) in zones and zones[str(zone)]["id"] == "zone_7":
        return level, "zone_7"
    game = current["game"]
    if not (
        game["mode"] == "NORMAL" and game["predefined"] is None and level in (6, 7) and ending in (None, ENDING)
    ):
        return None
    fifth = progress.get("yanRoute", {}).get("fifth")
    if (
        fifth is not None and (fifth["floor"], fifth["zoneIndex"], fifth["zoneId"]) == (level, zone, FINALE_ZONE)
        and str(zone) in zones and zones[str(zone)]["id"] == FINALE_ZONE
    ):
        return level, zones[str(zone)]["id"]
    return None
