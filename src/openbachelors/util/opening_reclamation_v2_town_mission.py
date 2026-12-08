from .helper import client_bool


STONE_MISSION_NODE = "n9B77"
STONE_MISSION_STAGE = "sandbox_1_29"
STONE_MISSION_EVENT = "mission_stone_m2"
STONE_MISSION_SCENE = "scene_stone_m2_enter"
STONE_MISSION_CHOICES = {
    "choice_stone_m2_1": "mission_stone_m2_1",
    "choice_stone_m2_2": "mission_stone_m2_2",
}
STONE_ITEM = "sandbox_1_stone"
STONE_RETURN = 20

_STATION = "trap_465_xbstation"
_STATION_POSITION = (5, 7)


def stone_station_opened(rows):
    for row in rows or ():
        key = row.get("key") or {}
        if key.get("entityId") not in (_STATION, f"{_STATION}#1"):
            continue
        position = key.get("position") or {}
        if (position.get("row"), position.get("col")) != _STATION_POSITION:
            continue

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
