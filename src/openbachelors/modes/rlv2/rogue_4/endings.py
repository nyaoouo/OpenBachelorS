"""rogue_4 萨卡兹的无终奇语: what the settlement page shows for its side and ending floors."""
from .ending_3 import sarkaz_angel_portal_context


SARKAZ_ANGEL = "sarkazAngel"
SARKAZ_LOTUS = "sarkazLotus"
SARKAZ_IMPECCABLE = "sarkazImpeccable"


def end_zone(current, progress, level, zone, ending):
    portal = sarkaz_angel_portal_context(progress.get(SARKAZ_ANGEL), zone_index=zone)
    if portal is not None:
        return portal["floor"], portal["zoneId"]
    if progress.get("portalTrip", {}).get("zone") == zone:
        return progress["portalTrip"]["floor"], current["map"]["zones"][str(zone)]["id"]
    if (
        level == 6 and progress.get(SARKAZ_LOTUS, {}).get("phase") == "finale"
        or level in (6, 7) and progress.get(SARKAZ_IMPECCABLE, {}).get("phase") == "finale"
    ):
        return level, current["map"]["zones"][str(zone)]["id"]
    return None
