"""rogue_2 水月与深蓝之树: what the settlement page shows for its side and ending floors."""
from .ending_4 import MIZUKI_ASCENSION
from .portal import ZONE_BASE


def end_zone(current, progress, level, zone, ending):
    if zone >= ZONE_BASE:
        return zone - ZONE_BASE, current["map"]["zones"][str(zone)]["id"]
    if level == 6 and MIZUKI_ASCENSION in progress:
        return level, current["map"]["zones"][str(zone)]["id"]
    return None
