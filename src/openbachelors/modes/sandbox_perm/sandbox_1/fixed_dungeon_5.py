from functools import partial

from .rift_map import build_rift_dungeon
from .rift_registry import Rift, fixed_reservation
from .special import special_error
from .story_act2 import _entity_defeated


FIXED_RIFT5_ID = "fixed_dungeon_5"
FIXED_RIFT5_MAP_ID = "sandbox_1_rift_fixed_5"
FIXED_RIFT5_ORDER_NODE = "n7A2B"
FIXED_RIFT5_ORDER_STAGE = "sandbox_1_04"
FIXED_RIFT5_CENTER_NODE = "nEBAE"
FIXED_RIFT5_TARGET_NODE = "n0253"
FIXED_RIFT5_TARGET_STAGE = "sandbox_1_19"
FIXED_RIFT5_BOSS_ID = "enemy_7024_clking"
FIXED_RIFT5_BOSS_UID = 1
MAX_DAYS = 8

_NODES = (
    ("nEBAE", 32, 14, 0, 0),
    ("nD759", 75, 3, -30, 1),
    ("nA136", 17, 3, 70, 1),
    ("n0253", 19, 7, 20, 1),
)
_EDGES = (
    ("nEBAE", "nD759"),
    ("nEBAE", "nA136"),
    ("nEBAE", "n0253"),
)


def build_fixed_rift5_dungeon(min_distances):
    return build_rift_dungeon(
        FIXED_RIFT5_MAP_ID, _NODES, _EDGES, min_distances, max_days=MAX_DAYS, raids={},
        port_node=FIXED_RIFT5_CENTER_NODE,
    )


def fixed_rift5_boss_outcome(rows, expected_uid, *, hunted=None):
    if not rows or isinstance(rows, dict):
        if not rows and isinstance(hunted, list) and hunted in ([str(expected_uid)], [FIXED_RIFT5_BOSS_ID]):
            return "defeated"
        return "alive"
    if not isinstance(rows, list) or len(rows) != 1:
        return None
    row = rows[0]
    if not isinstance(row, dict):
        return None
    uid = row.get("uid")
    if type(uid) is not int or uid != expected_uid or row.get("enemyId") != FIXED_RIFT5_BOSS_ID:
        return None
    outcome = row.get("outcome")
    return outcome if outcome in ("defeated", "alive") else None


def fixed_rift5_unavailable(used_days, *, day):
    return tuple(sorted(
        int(instance) for instance, last_day in used_days.items() if 0 <= day - last_day <= 1
    ))


def fixed_rift5_award(*, core_complete):
    if not core_complete:
        return [], 0
    return [
        {"id": "sandbox_1_dimensioncoin", "count": 35},
        {"id": "sandbox_1_diamond", "count": 3},
        {"id": "sandbox_1_condiment", "count": 2},
        {"id": "sandbox_1_gold", "count": 350},
    ], 2500


def _build(detail, state, min_distances):
    dungeon = build_fixed_rift5_dungeon(min_distances)
    state["usedDays"] = {}
    return dungeon


def _battle_started(rift, dungeon, attempt):
    if attempt["visit"]:
        return
    rift["usedDays"].update({str(operator): attempt["day"] for operator in attempt["operators"]})
    if (
        (attempt["node"], attempt["stageId"]) == (FIXED_RIFT5_TARGET_NODE, FIXED_RIFT5_TARGET_STAGE)
        and not attempt["raidIds"] and not rift["coreComplete"]
    ):
        attempt["performerUid"] = FIXED_RIFT5_BOSS_UID


def _battle_reported(world, rift, attempt, output, *, won, retreat):
    rows = output.get("uniEnemyDeathDetail")
    hunted = output.get("huntedUniEnemies")
    outcome = None
    if won and "performerUid" in attempt and (rows or hunted):
        outcome = fixed_rift5_boss_outcome(rows, attempt["performerUid"], hunted=hunted)
        if outcome is None:
            return special_error("Invalid Reclamation rift performer outcome")
    # The client reports a leader of a level among the entities only, also in the battles after he fell.
    fell = (won or retreat) and "performerUid" in attempt and _entity_defeated(
        output.get("entityStatus"), (FIXED_RIFT5_BOSS_ID,),
    )
    if outcome == "defeated" or fell:
        rift["coreComplete"] = True
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [1, 1]


def _unavailable(state, *, day):
    return fixed_rift5_unavailable(state["usedDays"], day=day)


ENTRY = Rift(
    id=FIXED_RIFT5_ID,
    reservation=partial(
        fixed_reservation, FIXED_RIFT5_ID, FIXED_RIFT5_MAP_ID, "boss_hunt_7",
        climate="sandbox_1_climate_03", effect="sandbox_1_special_05",
    ),
    order_answers=(("order_rift_fixed", ("3.2", "5.2")),),
    state_key="opening_reclamation_v2_fixed_rift5", order=(FIXED_RIFT5_ORDER_NODE, FIXED_RIFT5_ORDER_STAGE),
    previous="fixed_dungeon_4", map_id=FIXED_RIFT5_MAP_ID, build=_build, clear_award=fixed_rift5_award,
    rift_battle_started=_battle_started, battle_reported=_battle_reported, unavailable=_unavailable,
)
