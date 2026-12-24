from functools import partial

from ....util.helper import client_bool
from .raids import active_raids, settle_raids
from .rift_map import build_rift_dungeon, group_counts, rift_raid
from .rift_registry import Rift, fixed_reservation
from .special import special_error


FIXED_RIFT2_ID = "fixed_dungeon_2"
FIXED_RIFT2_MAP_ID = "sandbox_1_rift_fixed_2"
FIXED_RIFT2_ORDER_NODE = "n71D1"
FIXED_RIFT2_ORDER_STAGE = "sandbox_1_57"
FIXED_RIFT2_CENTER_NODE = "nEBAE"
FIXED_RIFT2_CENTER_STAGE = "sandbox_1_32"
FIXED_RIFT2_RAID_GROUP = "normal_group1"
MAX_DAYS = 6

_PORT = "trap_447_xbmcv"
_PORT_POSITION = (7, 11)
_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 75, 3, 80, 1),
    ("n6779", 45, 5, 12, 1),
    ("nAA49", 57, 6, -42, 1),
    ("nA136", 17, 5, 130, 2),
    ("n5C41", 79, 3, 110, 2),
    ("n5098", 73, 3, -45, 2),
    ("n34E2", 74, 3, 50, 2),
    ("n41EE", 12, 6, 10, 2),
    ("n4C91", 67, 7, -35, 3),
    ("n1943", 50, 6, 140, 3),
    ("n8E7E", 23, 7, 15, 3),
)
_EDGES = (
    ("nEBAE", "nD759"),
    ("nEBAE", "n6779"),
    ("nEBAE", "nAA49"),
    ("nD759", "nA136"),
    ("nD759", "n5C41"),
    ("n5C41", "n1943"),
    ("n6779", "n34E2"),
    ("n6779", "n41EE"),
    ("n6779", "nA136"),
    ("n41EE", "n8E7E"),
    ("nAA49", "n5098"),
    ("n5098", "n4C91"),
)


def build_fixed_rift2_dungeon(min_distances, raid_counts):
    return build_rift_dungeon(
        FIXED_RIFT2_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS,
        raids=fixed_rift2_wave(1, raid_counts), port_node=FIXED_RIFT2_CENTER_NODE,
    )


def fixed_rift2_wave(day, raid_counts):
    if type(day) is not int or not 1 <= day < MAX_DAYS:
        return {}
    return {
        f"er_{day}": rift_raid(
            FIXED_RIFT2_ID, FIXED_RIFT2_RAID_GROUP, [FIXED_RIFT2_CENTER_NODE], raid_counts, day=day,
        ),
    }


def fixed_rift2_port_observation(entity_status):
    observation = None
    for entity in entity_status or ():
        key = entity.get("key") or {}
        if key.get("entityId") not in (_PORT, f"{_PORT}#1"):
            continue
        position = key.get("position") or {}
        if (position.get("row"), position.get("col")) != _PORT_POSITION:
            continue

        value = entity.get("value") or {}
        hp_ratio, is_dead = value.get("hpRatio"), client_bool(value.get("isDead"))
        if is_dead is True or (type(hp_ratio) is int and hp_ratio == 0):
            observation = {"hpRatio": 0, "isDead": True}
        elif is_dead is False and type(hp_ratio) is int and 0 < hp_ratio <= 10000:
            observation = {"hpRatio": hp_ratio, "isDead": False}
    return observation


def fixed_rift2_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 15},
        {"id": "sandbox_1_condiment", "count": 1},
        {"id": "sandbox_1_gold", "count": 150},
    ], 1500


def _build(detail, state, min_distances):
    return build_fixed_rift2_dungeon(min_distances, group_counts(detail, "NORMAL", FIXED_RIFT2_RAID_GROUP))


def _raid_battle(world, rift, dungeon, attempt, output, *, won, retreat):
    raids = dungeon["enemy"]["enemyRush"]
    raid_ids = attempt["raidIds"]
    before = sum(row[0] for uid in raid_ids for _, row in raids[uid]["enemy"])
    active = [
        uid for uid in active_raids(dungeon, FIXED_RIFT2_CENTER_NODE)
        if uid in raid_ids and raids[uid]["groupKey"] == FIXED_RIFT2_RAID_GROUP
        and raids[uid]["day"] == attempt["day"] and raids[uid]["src"]["id"] == FIXED_RIFT2_ID
    ]
    if (
        attempt["node"] != FIXED_RIFT2_CENTER_NODE
        or attempt["stageId"] != FIXED_RIFT2_CENTER_STAGE or len(active) != 1
    ):
        return [before, before], False

    port = fixed_rift2_port_observation(output.get("entityStatus"))
    if port is None:
        return [before, before], False
    stage = dungeon["stage"]["node"][FIXED_RIFT2_CENTER_NODE]
    row = stage["port"][0].copy()
    stage["port"] = [{**row, "hpRatio": port["hpRatio"], "isDead": int(port["isDead"])}]
    rift["portHp"] = port["hpRatio"]
    if not won or port["isDead"]:
        return [before, before], port["isDead"]

    counts, _ = settle_raids(raids, active, output.get("rushEnemies") or {}, won)
    if not counts[1]:
        rift["defendedDay"] = attempt["day"]
    return counts, False


def _day_ending(world, state, dungeon, day):
    max_days = dungeon["map"]["season"]["total"]
    if state.get("defendedDay") != day:
        return special_error("Defend the Reclamation rift camp before the next night")
    state["coreComplete"] = day == max_days - 1
    world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [day, max_days - 1]
    counts = group_counts(world.detail, "NORMAL", FIXED_RIFT2_RAID_GROUP)
    for raid_id, raid in fixed_rift2_wave(day + 1, counts).items():
        dungeon["enemy"]["enemyRush"][raid_id] = raid


ENTRY = Rift(
    id=FIXED_RIFT2_ID,
    reservation=partial(
        fixed_reservation, FIXED_RIFT2_ID, FIXED_RIFT2_MAP_ID, "defend_base_2",
        climate="sandbox_1_climate_02", effect="sandbox_1_special_02",
    ),
    order_answers=(("order_rift_fixed", ("2.1", "4.1")),),
    state_key="opening_reclamation_v2_fixed_rift2", order=(FIXED_RIFT2_ORDER_NODE, FIXED_RIFT2_ORDER_STAGE),
    previous="fixed_dungeon_1", map_id=FIXED_RIFT2_MAP_ID, target_count=MAX_DAYS - 1,
    map_rune="sandbox_1_dungeon_specialbuff_01", build=_build, clear_award=fixed_rift2_award,
    raid_battle=_raid_battle, day_ending=_day_ending,
)
