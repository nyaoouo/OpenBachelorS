from ....util.helper import client_bool


# Main-map node, level, mission pin and status position of its 号令点.
TOWNS = {
    "n0446": ("sandbox_1_28", "mission_wood_m2", (5, 9)),
    "n9B77": ("sandbox_1_29", "mission_stone_m2", (5, 7)),
    "n42D8": ("sandbox_1_30", "mission_wood_stone_m2", (5, 9)),
    "nCF3F": ("sandbox_1_31", "mission_iron_m2", (6, 10)),
}
STONE_MISSION_NODE = "n9B77"


def station_opened(rows, station, expected):
    for row in rows or ():
        key = row.get("key") or {}
        if key.get("entityId") not in (station, f"{station}#1"):
            continue
        position = key.get("position") or {}
        if (position.get("row"), position.get("col")) != expected:
            return False

        value = row.get("value") or {}
        hp_ratio = value.get("hpRatio")
        is_dead = client_bool(value.get("isDead"))
        if type(hp_ratio) is int and 0 <= hp_ratio <= 10000:
            if hp_ratio > 0 or is_dead is False:
                return False
        elif is_dead is not True:
            return False
    # A valid town victory stands in for an omitted station report in the local mode.
    return True
