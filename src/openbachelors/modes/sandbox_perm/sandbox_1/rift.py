from copy import deepcopy
from math import ceil

from ....util import run_random as random
from ....mission.missions import copy_mission_state
from .fixed_dungeon_1 import (
    FIXED_RIFT_ID,
    FIXED_RIFT_MAP_ID,
    FIXED_RIFT_ORDER_NODE,
    build_fixed_rift_dungeon,
    fixed_rift_award,
)
from .fixed_dungeon_2 import (
    FIXED_RIFT2_ID,
    FIXED_RIFT2_MAP_ID,
    FIXED_RIFT2_ORDER_NODE,
    FIXED_RIFT2_ORDER_STAGE,
    FIXED_RIFT2_RAID_GROUP,
    MAX_DAYS as FIXED_RIFT2_MAX_DAYS,
    build_fixed_rift2_dungeon,
    fixed_rift2_award,
    fixed_rift2_wave,
)
from .fixed_dungeon_3 import (
    FIXED_RIFT3_ID,
    FIXED_RIFT3_MAP_ID,
    FIXED_RIFT3_ORDER_NODE,
    FIXED_RIFT3_ORDER_STAGE,
    FIXED_RIFT3_RAID_GROUP,
    FIXED_RIFT3_RAID_ID,
    build_fixed_rift3_dungeon,
    fixed_rift3_award,
)
from .fixed_dungeon_4 import (
    FIXED_RIFT4_ID,
    FIXED_RIFT4_MAP_ID,
    FIXED_RIFT4_MESSENGER_UIDS,
    FIXED_RIFT4_ORDER_NODE,
    FIXED_RIFT4_ORDER_STAGE,
    FIXED_RIFT4_RAID_GROUP,
    build_fixed_rift4_dungeon,
    fixed_rift4_award,
)
from .fixed_dungeon_5 import (
    FIXED_RIFT5_ID,
    FIXED_RIFT5_MAP_ID,
    FIXED_RIFT5_ORDER_NODE,
    FIXED_RIFT5_ORDER_STAGE,
    build_fixed_rift5_dungeon,
    fixed_rift5_award,
    fixed_rift5_unavailable,
)
from .hunt_dungeon_1 import (
    HUNT_RIFT_FIRST_GIFT,
    HUNT_PREY,
    HUNT_RIFT_ID,
    HUNT_RIFT_MAP_ID,
    HUNT_RIFT_TARGET_GROUP,
    HUNT_RIFT_TARGET_STAGE,
    HUNT_RIFT_TARGET_TYPE,
    hunt_rift_award,
    hunt_rift_prey,
    hunt_rift_reservation,
    hunt_rift_runes,
    launcher_supplied,
    place_hunt_prey,
)
from .layout import DAY, WEEK, fill_layouts, renew_blocks
from .progress import _record_v2_craft_units, record_v2_achievement
from .random_dungeon_1 import (
    RANDOM_RIFT_ID,
    RANDOM_RIFT_RAID_GROUP,
    RANDOM_RIFT_TARGET_STAGE,
    RANDOM_RIFT_TARGET_TYPE,
    random_rift_award,
    random_rift_reservation,
    random_rift_runes,
)
from .runes import refresh_event_runes
from .special import BATTLE_ATTEMPT_KEY, reveal_v2_neighbors, special_error
from .upgrades import block_upgrades
from .variant_rift_map import (
    VARIANT_TARGET_RAID_ID, build_variant_rift_dungeon, choose_variant_map, variant_layout,
)
from .weather import set_rift_weather


FIXED_RIFT_STATE = "opening_reclamation_v2_fixed_rift"
_FIXED_RIFT2_STATE = "opening_reclamation_v2_fixed_rift2"
_RIFT_STATES = {
    FIXED_RIFT_ID: FIXED_RIFT_STATE,
    FIXED_RIFT2_ID: _FIXED_RIFT2_STATE,
    FIXED_RIFT3_ID: "opening_reclamation_v2_fixed_rift3",
    FIXED_RIFT4_ID: "opening_reclamation_v2_fixed_rift4",
    FIXED_RIFT5_ID: "opening_reclamation_v2_fixed_rift5",
}
RIFT_EXTRA_FIELDS = tuple(_RIFT_STATES.values())
VARIANT_RIFT_STATE = "opening_reclamation_v2_variant_rifts"
FIXED_RIFT2_REVISIT_STATE = "opening_reclamation_v2_fixed_rift2_revisit"
_ORDER_SOURCE = "opening-rift-order"
_REAR_NODE = "n918E"
_REAR_STAGE = "sandbox_1_33"
_REVISIT_NPC = "npc_rift_mscskt"
_FIRST_HUNT_NPC = "npc_rift_xbamai_temp"
_RIFT_BADGE = 4
_RIFT_MAIN_SOURCE = 3
# The answers of the order dialogs that book a rift; the later pages replace an earlier booking.
_BOOKINGS = {
    "order_rift_random": {"1.1": RANDOM_RIFT_ID, "1.2": RANDOM_RIFT_ID},
    "order_rift_hunt": {"1.1": HUNT_RIFT_ID, "1.2": HUNT_RIFT_ID},
    "order_rift_hunt_temp1": {"1.1": HUNT_RIFT_ID, "1.2": HUNT_RIFT_ID},
    "order_rift_fixed": {
        "2.1": FIXED_RIFT2_ID, "2.2": FIXED_RIFT3_ID, "3.1": FIXED_RIFT4_ID, "3.2": FIXED_RIFT5_ID,
        "4.1": FIXED_RIFT2_ID, "4.2": FIXED_RIFT3_ID, "5.1": FIXED_RIFT4_ID, "5.2": FIXED_RIFT5_ID,
    },
}
_VARIANT_MAPS = {
    RANDOM_RIFT_ID: (RANDOM_RIFT_TARGET_STAGE, RANDOM_RIFT_TARGET_TYPE, RANDOM_RIFT_RAID_GROUP),
    HUNT_RIFT_ID: (HUNT_RIFT_TARGET_STAGE, HUNT_RIFT_TARGET_TYPE, HUNT_RIFT_TARGET_GROUP),
}
_VARIANT_RESERVATIONS = {RANDOM_RIFT_ID: random_rift_reservation, HUNT_RIFT_ID: hunt_rift_reservation}
_VARIANT_RUNES = {RANDOM_RIFT_ID: random_rift_runes, HUNT_RIFT_ID: hunt_rift_runes}
_VARIANT_AWARDS = {RANDOM_RIFT_ID: random_rift_award, HUNT_RIFT_ID: hunt_rift_award}
_REVEAL_TARGET = "sandbox_1_subquest_05"
_UPGRADE_TARGET = "sandbox_1_subquest_04"
_SUB_TARGETS = {"sandbox_1_subquest_03": 50, _UPGRADE_TARGET: 2, _REVEAL_TARGET: 4, "sandbox_1_subquest_07": 30}
_PREVIOUS_RIFTS = {
    FIXED_RIFT2_ID: FIXED_RIFT_ID,
    FIXED_RIFT3_ID: FIXED_RIFT2_ID,
    FIXED_RIFT4_ID: FIXED_RIFT3_ID,
    FIXED_RIFT5_ID: FIXED_RIFT4_ID,
}
_TARGET_COUNTS = {
    FIXED_RIFT2_ID: FIXED_RIFT2_MAX_DAYS - 1, FIXED_RIFT4_ID: len(FIXED_RIFT4_MESSENGER_UIDS),
}
_AWARDS = {
    FIXED_RIFT_ID: fixed_rift_award,
    FIXED_RIFT2_ID: fixed_rift2_award,
    FIXED_RIFT3_ID: fixed_rift3_award,
    FIXED_RIFT4_ID: fixed_rift4_award,
    FIXED_RIFT5_ID: fixed_rift5_award,
}
_FIXED_RIFT_SEQUENCE = "opening_reclamation_v2_fixed_rift_sequence"
_ORDER_STAGE = "sandbox_1_02"
_FIXED_RESERVATION = {
    "rift": FIXED_RIFT_ID, "mainTarget": "wild_hunt_2", "subTarget": "",
    "climate": "sandbox_1_climate_01", "terrain": "sandbox_1_landscape_01",
    "map": FIXED_RIFT_MAP_ID, "enemy": "sandbox_1_enemy_none", "effect": "",
    "difficulty": "", "team": "",
}
_FIXED2_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT2_ID, "mainTarget": "defend_base_2",
    "climate": "sandbox_1_climate_02", "map": FIXED_RIFT2_MAP_ID, "effect": "sandbox_1_special_02",
}
_FIXED3_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT3_ID, "mainTarget": "thief_cap_1",
    "map": FIXED_RIFT3_MAP_ID, "effect": "sandbox_1_special_03",
}
_FIXED4_RESERVATION = {
    **_FIXED2_RESERVATION, "rift": FIXED_RIFT4_ID, "mainTarget": "miner_convoy_1",
    "map": FIXED_RIFT4_MAP_ID, "effect": "sandbox_1_special_04",
}
_FIXED5_RESERVATION = {
    **_FIXED_RESERVATION, "rift": FIXED_RIFT5_ID, "mainTarget": "boss_hunt_7",
    "climate": "sandbox_1_climate_03", "map": FIXED_RIFT5_MAP_ID, "effect": "sandbox_1_special_05",
}
_ORDERS = {
    (FIXED_RIFT_ORDER_NODE, _ORDER_STAGE): _FIXED_RESERVATION,
    (FIXED_RIFT2_ORDER_NODE, FIXED_RIFT2_ORDER_STAGE): _FIXED2_RESERVATION,
    (FIXED_RIFT3_ORDER_NODE, FIXED_RIFT3_ORDER_STAGE): _FIXED3_RESERVATION,
    (FIXED_RIFT4_ORDER_NODE, FIXED_RIFT4_ORDER_STAGE): _FIXED4_RESERVATION,
    (FIXED_RIFT5_ORDER_NODE, FIXED_RIFT5_ORDER_STAGE): _FIXED5_RESERVATION,
}


def refresh_v2_rift(theme):
    if "riftInfo" not in theme or theme["riftInfo"] is None:
        theme["riftInfo"] = {
            "isUnlocked": False, "randomRemain": 0, "reserveTimes": {},
            "completedDifficultyLevel": {}, "teamLv": 1, "fixFinish": [],
            "reservation": None, "gameInfo": None, "settleInfo": None,
        }
    elif "reserveTimes" not in theme["riftInfo"]:
        # The client's order dialogs fail without it.
        theme["riftInfo"]["reserveTimes"] = {}


def upgrade_hunt_prey(theme, extra):
    """Give a hunting rift of an older save its prey as the rare animal."""
    status = theme["status"]
    if "isRift" in status and status["isRift"] and "rift" in theme and theme["rift"]:
        attempt = extra.get(BATTLE_ATTEMPT_KEY)
        # A battle that began against the prey of an older save is settled as a raid first.
        if not attempt or "finish" in attempt or VARIANT_TARGET_RAID_ID not in attempt["raidIds"]:
            place_hunt_prey(theme["rift"])


def settlement_lost(info):
    """Whether an older version dropped the reservation, without which the client cannot close the settlement page."""
    return _settlement_open(info) and ("reservation" not in info or info["reservation"] is None)


def _settlement_open(info):
    return "settleInfo" in info and info["settleInfo"] is not None


def _reserved_rift(world):
    state = world.theme["riftInfo"]
    # A settled rift keeps its reservation for the settlement page until that is closed.
    if _settlement_open(state):
        return None
    return state["reservation"] if "reservation" in state else None


def _rift_state(world, rift_id):
    if rift_id in _VARIANT_MAPS:
        prepared = world.extra.get(VARIANT_RIFT_STATE, {}).get("prepared", {})
        return prepared if prepared.get("rift") == rift_id else {}
    return world.extra.get(_RIFT_STATES.get(rift_id), {})


def _revisit_preparation(world, reservation):
    if reservation["rift"] not in _PREVIOUS_RIFTS or "instId" not in reservation:
        return
    revisit = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}).get("prepared")
    if revisit and revisit["reservation"] == reservation.copy():
        return revisit


def _open_revisit_receipt(revisit):
    return next((receipt for receipt in revisit.get("receipts", {}).values() if receipt["display"]), None)


def active_rift(world):
    status = world.theme["status"]
    if (
        "isRift" not in status or not status["isRift"]
        or "rift" not in world.theme or world.theme["rift"] is None
    ):
        return
    reservation = _reserved_rift(world)
    if reservation is not None and "rift" in reservation:
        state = _revisit_preparation(world, reservation) or _rift_state(world, reservation["rift"])
        if state.get("phase") == "active" and state["id"] == reservation["instId"]:
            return state


def _original_rear_pins(nodes):
    if _REAR_NODE not in nodes:
        return {}
    return {
        row["id"]: row for row in nodes[_REAR_NODE].copy()
        if (row.get("src") or {}).get("id") != _ORDER_SOURCE
    }


def _project_rift_orders(theme, orders):
    from .story_progress import sync_reclamation_pins

    main = theme["main"]
    day = main["game"]["day"]
    npcs = main["npc"]["node"]
    original_npcs = _original_rear_pins(npcs)
    sync_reclamation_pins(npcs, (
        (_REAR_NODE, {"id": npc, "type": 1, "enable": True, "dialog": {"2": {}}, "badge": 0})
        for npc, _ in orders if npc not in original_npcs
    ), day, source=_ORDER_SOURCE)
    # Older saves also hold event pins, which close the camp's rear.
    sync_reclamation_pins(main["event"]["node"], (), day, source=_ORDER_SOURCE)


def _has_rift_display(info):
    return any(key in info and info[key] is not None for key in ("gameInfo", "settleInfo"))


def fixed_rifts_complete(theme):
    info = theme["riftInfo"]
    return "fixFinish" in info and _RIFT_STATES.keys() <= set(info["fixFinish"].copy())


def hunt_rift_open(theme, game_const):
    """Tell whether the hunting notes of 狩闻匣 wait at the camp's rear."""
    report = theme["main"]["report"]
    return (
        theme["status"]["ver"] >= 3 and theme["main"]["game"]["day"] > game_const["daysBetweenAssessment"]
        and "settle" in report and report["settle"] is not None
    )


def bind_rift_order_visit(world, node_id, stage_id):
    if node_id != _REAR_NODE:
        return {}
    info = world.theme["riftInfo"]
    if _has_rift_display(info):
        _project_rift_orders(world.theme, ())
        return {}
    npcs = []
    if fixed_rifts_complete(world.theme):
        npcs.append("npc_rift_mailbox")
        if stage_id == _REAR_STAGE:
            npcs.append(_REVISIT_NPC)
    main = world.theme["main"]
    day = main["game"]["day"]
    if hunt_rift_open(world.theme, world.game_const):
        original_hunt = _original_rear_pins(main["npc"]["node"]).get("npc_rift_xbamai", {})
        gifted = world.extra.get(VARIANT_RIFT_STATE, {}).get("gifted") or original_hunt.get("enable")
        npcs.append("npc_rift_xbamai" if gifted else _FIRST_HUNT_NPC)
    orders = [(npc, world.detail["npcData"][npc]["dialogIds"]["REACT"]) for npc in npcs]
    if not orders:
        return {}
    _project_rift_orders(world.theme, orders)
    # The client offers an order only while its value here is below 1.
    next_order = world.extra.get(VARIANT_RIFT_STATE, {}).get("nextOrderDay", {})
    info["reserveTimes"] = {rift_id: int(day < next_order.get(rift_id, 0)) for rift_id in _VARIANT_MAPS}
    return {"riftOrders": orders}


def finish_rift_order_visit(world, attempt, talks, *, won, retreat):
    if not (won or retreat):
        return
    orders = dict(attempt.get("riftOrders", ()))
    rift_id = None
    for npc, _, choices, finished in talks:
        if npc not in orders or not choices:
            continue
        if npc == _FIRST_HUNT_NPC and finished:
            _give_first_hunt_supplies(world, world.extra.setdefault(VARIANT_RIFT_STATE, {}))
        # Like the client, keep only the last order of a visit.
        rift_id = _BOOKINGS[orders[npc]].get(choices[-1], rift_id)
    if rift_id in _VARIANT_MAPS:
        _book_variant_rift(world, rift_id)
    elif rift_id:
        fields = next(row for row in _ORDERS.values() if row["rift"] == rift_id)
        _book_rear_rift(world, FIXED_RIFT2_REVISIT_STATE, fields)


def expire_rift_order_visit(snapshot):
    snapshot.get(VARIANT_RIFT_STATE, {}).pop("visit", None)
    _project_rift_orders(snapshot, ())


def _unlock_variant_rifts(info, state):
    if not info["isUnlocked"]:
        state["unlocked"] = True
        info["isUnlocked"] = True


def _give_first_hunt_supplies(world, state):
    from .economy import add_balance, add_food

    cook = world.theme["cook"]
    tactical = world.theme["build"]["tactical"]
    for item, count in HUNT_RIFT_FIRST_GIFT:
        if item == "sandbox_1_food_52":
            add_food(cook, item, count)
        elif item == "sandbox_1_stamina":
            cook["drink"] += count
        else:
            add_balance(tactical, item, count)
    state["gifted"] = True
    _unlock_variant_rifts(world.theme["riftInfo"], state)


def _cancel_reservation(world):
    for key in (VARIANT_RIFT_STATE, FIXED_RIFT2_REVISIT_STATE):
        world.extra.get(key, {}).pop("prepared", None)
    for key in _RIFT_STATES.values():
        state = world.extra.get(key, {})
        if state.get("phase") == "prepared":
            state["phase"] = "replaced"


def _book_rear_rift(world, key, fields):
    _cancel_reservation(world)
    inst_id = world.extra.get(_FIXED_RIFT_SEQUENCE, 0) + 1
    world.extra[_FIXED_RIFT_SEQUENCE] = inst_id
    day = world._game()["day"]
    interval = world.game_const["daysBetweenAssessment"]
    reservation = {**fields, "instId": inst_id}
    world.extra.setdefault(key, {})["prepared"] = {
        "phase": "prepared", "id": inst_id, "rift": reservation["rift"],
        "readyDay": day + (-day % interval), "reservation": reservation.copy(),
    }
    world.theme["riftInfo"]["reservation"] = reservation


def _book_variant_rift(world, rift_id):
    state = world.extra.setdefault(VARIANT_RIFT_STATE, {})
    day = world._game()["day"]
    if day < state.get("nextOrderDay", {}).get(rift_id, 0):
        return
    map_id = choose_variant_map(world.detail["mapData"], hunt=rift_id == HUNT_RIFT_ID)
    fields = _VARIANT_RESERVATIONS[rift_id]()
    fields.update(map=map_id, subTarget=random.choice(_rift_sub_targets(rift_id, map_id)))
    if "_reach_" in map_id:
        fields["terrain"] = "sandbox_1_landscape_02"
    _book_rear_rift(world, VARIANT_RIFT_STATE, fields)
    info = world.theme["riftInfo"]
    _project_completed_level(info, state, rift_id)
    state.setdefault("nextOrderDay", {})[rift_id] = day + world.game_const["daysBetweenAssessment"]
    _unlock_variant_rifts(info, state)


def _project_completed_level(info, variants, rift_id):
    # The client serializes completedDifficultyLevel as difficultyLvMax. Preserve higher imported limits.
    if "completedDifficultyLevel" not in info or rift_id not in info["completedDifficultyLevel"]:
        return
    if "difficultyLvMax" not in info:
        info["difficultyLvMax"] = {}
    wire = info["difficultyLvMax"]
    level = info["completedDifficultyLevel"][rift_id]
    previous = wire[rift_id] if rift_id in wire else None
    if previous is None or level > previous:
        variants.setdefault("wireBefore", {}).setdefault(rift_id, previous)
        wire[rift_id] = level


def _rift_sub_targets(rift_id, map_id):
    if rift_id == RANDOM_RIFT_ID:
        return ("sandbox_1_subquest_03", _UPGRADE_TARGET)
    if map_id == HUNT_RIFT_MAP_ID:
        return (_REVEAL_TARGET, "sandbox_1_subquest_07")
    return (_REVEAL_TARGET,)


def variant_rift_runes(state):
    rift_id = state.get("rift")
    pressure = _VARIANT_RUNES[rift_id](state["difficultyLevel"]) if rift_id in _VARIANT_RUNES else ()
    return pressure + tuple(state.get("teamRunes", ()))


def capture_rift_target(world, state, attempt, output, group):
    if "subTarget" not in state or attempt.get("riftObjective") != 1:
        return False
    prey = state["rift"] == HUNT_RIFT_ID
    enemy, number = HUNT_PREY[group] if prey else ("enemy_7020_xbtor", 27)
    reported = output.get("uniEnemyDeathDetail")
    if not isinstance(reported, dict) or len(reported) != 1:
        return False
    # The client keys a raid enemy by the uid of its raid; the other two are older local forms.
    key, outcome = next(iter(reported.items()))
    if key not in (VARIANT_TARGET_RAID_ID, enemy, "1") or type(outcome) is not int or outcome not in (1, 2):
        return False
    launcher = "sandbox_1_tactical_43"
    stock = world.theme["build"]["tactical"]
    if not launcher_supplied(state):
        if not attempt.get("riftLauncher") or launcher not in stock or stock[launcher] <= 0:
            return False
        stock[launcher] -= 1
    animal = number + (10 if outcome == 2 else 0)
    state["capture"] = f"sandbox_1_animal_{animal}"
    return True


def update_rift_objectives(world, rift, dungeon, output, *, won, retreat, kills=0):
    attempt = world.extra[BATTLE_ATTEMPT_KEY]
    if attempt["visit"] or "finish" in attempt:
        return
    # Raids pay nothing that was gathered; only the hunted prey leaves its meat.
    if (won or retreat) and (not attempt["raidIds"] or "riftObjective" in attempt):
        _collect_loot(rift, output, ("FOODMAT",) if attempt["raidIds"] else ("BUILDINGMAT", "FOODMAT", "SPECIALMAT", "COIN"))
    if "subTarget" not in rift:
        return
    info = world.theme["riftInfo"]["gameInfo"]
    current, total = info["subProgress"].copy()
    if rift["subTarget"] == _UPGRADE_TARGET:
        # Facilities stand after a lost battle too.
        info["subProgress"] = [min(max(current, _upgraded_blocks(world, dungeon)), total), total]
    if not (won or retreat):
        return
    if "riftObjective" in attempt and rift["coreComplete"]:
        reveal_v2_neighbors(dungeon["map"], attempt["node"])
    if rift["subTarget"] == _REVEAL_TARGET:
        _count_revealed(world, rift, dungeon)
    elif rift["subTarget"] != _UPGRADE_TARGET and type(kills) is int and kills > 0:
        info["subProgress"] = [min(current + kills, total), total]


def _collect_loot(rift, output, kinds):
    from ....const.filepath import SANDBOX_PERM_TABLE
    from ....util.const_json_loader import const_json_loader

    drops = output.get("entityDroppedThisLevel")
    if not isinstance(drops, dict):
        return
    table = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    for item, amount in drops.items():
        if type(amount) is not int or amount <= 0 or not item.startswith("sandbox_1_") or item not in table:
            continue
        if table[item]["itemType"] in kinds:
            loot = rift.setdefault("loot", {})
            loot[item] = loot.get(item, 0) + amount


def _upgraded_blocks(world, dungeon):
    stages = dungeon["stage"]["node"]
    return sum(bool(block_upgrades(world.detail, node, stages[key])) for key, node in dungeon["map"]["node"])


def _count_revealed(world, rift, dungeon):
    info = world.theme["riftInfo"]["gameInfo"]
    _, total = info["subProgress"].copy()
    info["subProgress"] = [min(_visible_nodes(dungeon) - rift["initialVisible"], total), total]


def explore_rift_block(world, node_id, state):
    """An encounter opens the way like a won battle."""
    rift, dungeon = active_rift(world), world.theme["rift"]
    stage = dungeon["stage"]["node"][node_id]
    stage["state"] = max(stage["state"], state)
    reveal_v2_neighbors(dungeon["map"], node_id)
    if rift.get("subTarget") == _REVEAL_TARGET:
        _count_revealed(world, rift, dungeon)


def _visible_nodes(dungeon):
    return sum(node["state"] >= 2 for _, node in dungeon["map"]["node"])


def prepare_fixed_rift(world, node_id, stage_id):
    fields = _ORDERS.get((node_id, stage_id))
    if fields is None:
        return
    rift_id = fields["rift"]
    info = world.theme["riftInfo"]
    finished = info["fixFinish"].copy() if "fixFinish" in info else []
    if rift_id in finished or any(key in info and info[key] is not None for key in ("gameInfo", "settleInfo")):
        return
    day = world._game()["day"]
    previous_id = _PREVIOUS_RIFTS.get(rift_id)
    if previous_id is not None:
        previous = _rift_state(world, previous_id)
        if previous_id not in finished or (previous.get("score") and day < previous["day"] + 3):
            return

    state = _rift_state(world, rift_id)
    reservation = _reserved_rift(world)
    if state.get("phase") == "prepared" and reservation is not None:
        return
    if reservation is not None and (
        "rift" not in reservation or reservation["rift"] != rift_id
        or any(key in reservation and reservation[key] != fields[key]
               for key in ("map", "mainTarget"))
    ):
        return

    carried = reservation.copy() if reservation is not None else {}
    sequence = world.extra.get(_FIXED_RIFT_SEQUENCE, 0)
    inst_id = carried.get("instId", sequence + 1)
    if type(inst_id) is not int:
        return
    world.extra[_FIXED_RIFT_SEQUENCE] = max(sequence, inst_id)
    if "fixFinish" not in info:
        info["fixFinish"] = []
    info["reservation"] = {**fields, **carried, "instId": inst_id}
    interval = world.game_const["daysBetweenAssessment"]
    prepared = {"phase": "prepared", "id": inst_id, "readyDay": day + (-day % interval)}
    if "unlockBefore" in state:
        prepared["unlockBefore"] = state["unlockBefore"]
    elif "isUnlocked" not in info or not info["isUnlocked"]:
        prepared["unlockBefore"] = {"isUnlocked": info["isUnlocked"]} if "isUnlocked" in info else {}
    info["isUnlocked"] = True
    world.extra[_RIFT_STATES[rift_id]] = prepared


def team_level_from_tech(detail, unlocked):
    techs = detail["developmentData"]
    return 1 + sum(key in techs and techs[key]["techType"] == "DUNGEON" for key in set(unlocked))


def legacy_rift_info(world, snapshot):
    info = copy_mission_state(world.theme["riftInfo"])
    if "unlock" in snapshot.get("tech", {}):
        info["teamLv"] = team_level_from_tech(world.detail, snapshot["tech"]["unlock"])
    current_revisit = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {})
    reservation = info.get("reservation")
    if reservation and _revisit_preparation(world, reservation):
        info["reservation"] = None
    if _open_revisit_receipt(current_revisit):
        info["gameInfo"] = None
        info["settleInfo"] = None

    unlocked = any(key in snapshot for key in RIFT_EXTRA_FIELDS)
    for rift_id, key in _RIFT_STATES.items():
        state = world.extra.get(key, {})
        saved = snapshot.get(key, {})
        # Without a public projection, use only local evidence for each visit.
        if not unlocked and "unlockBefore" in state:
            info.pop("isUnlocked", None)
            info.update(state["unlockBefore"])
        if saved.get("score"):
            if rift_id not in info["fixFinish"]:
                info["fixFinish"].append(rift_id)
        elif state.get("score"):
            info["fixFinish"] = [item for item in info["fixFinish"] if item != rift_id]
        same_visit = saved.get("id") == state.get("id")
        if state.get("display") and (not same_visit or not saved.get("display")):
            info["gameInfo"] = None
            info["settleInfo"] = None
        reservation = info.get("reservation")
        if (
            reservation and reservation.get("rift") == rift_id
            and reservation.get("instId") == state.get("id")
            and (not same_visit or saved.get("phase") != "prepared")
        ):
            info["reservation"] = None
    if unlocked:
        info["isUnlocked"] = True
    _restore_legacy_variant_info(world, snapshot, info, fixed_unlocked=unlocked)
    _restore_legacy_revisit_info(snapshot.get(FIXED_RIFT2_REVISIT_STATE, {}), info)
    return info


def _restore_legacy_revisit_info(saved, info):
    reservation = saved.get("prepared", {}).get("reservation")
    if reservation is not None and info.get("reservation") is None:
        info["reservation"] = reservation.copy()
    receipt = _open_revisit_receipt(saved)
    if receipt and not _has_rift_display(info):
        info["gameInfo"] = deepcopy(receipt["gameInfo"])
        info["settleInfo"] = deepcopy(receipt["settleInfo"])


def _restore_legacy_variant_info(world, snapshot, info, *, fixed_unlocked):
    current = world.extra.get(VARIANT_RIFT_STATE, {})
    saved = snapshot.get(VARIANT_RIFT_STATE, {})
    if saved.get("unlocked"):
        info["isUnlocked"] = True
    elif current.get("unlocked") and not fixed_unlocked:
        info["isUnlocked"] = False

    live_reservation = current.get("prepared", {}).get("reservation")
    saved_reservation = saved.get("prepared", {}).get("reservation")
    if saved_reservation is not None:
        info["reservation"] = saved_reservation.copy()
    elif live_reservation is not None and (info.get("reservation") or {}).get("instId") == live_reservation["instId"]:
        info["reservation"] = None

    display = saved.get("display")
    if display:
        info["gameInfo"] = copy_mission_state(display["gameInfo"])
        info["settleInfo"] = copy_mission_state(display["settleInfo"])
    elif current.get("display"):
        info["gameInfo"] = None
        info["settleInfo"] = None

    for rift_id, original in current.get("completionBefore", {}).items():
        completed = info.setdefault("completedDifficultyLevel", {})
        level = saved.get("completed", {}).get(rift_id, original)
        if level is None:
            completed.pop(rift_id, None)
        else:
            completed[rift_id] = level
    info.setdefault("completedDifficultyLevel", {}).update(saved.get("completed", {}))
    for rift_id, original in (current.get("wireBefore", {}) | saved.get("wireBefore", {})).items():
        level = info["completedDifficultyLevel"].get(rift_id)
        wire = info.setdefault("difficultyLvMax", {})
        if level is None and original is None:
            wire.pop(rift_id, None)
        else:
            wire[rift_id] = max(value for value in (level, original) if value is not None)


def fixed_rift_score(world, week):
    score = 0
    for key in RIFT_EXTRA_FIELDS:
        state = world.extra.get(key, {})
        if state.get("day") in week:
            score += state.get("score", 0)
    variants = world.extra.get(VARIANT_RIFT_STATE, {})
    return score + sum(row["score"] for row in variants.get("receipts", {}).values() if row["day"] in week)


def _raid_counts(world, kind, group_id):
    groups = world.detail["rushEnemyData"]["rushEnemyGroupConfigs"][kind]
    group = next(row for _, row in groups if row["enemyGroupKey"] == group_id)
    return [enemy["count"] for _, enemy in group["enemy"]]


def _local_variant_booking(world, reservation):
    rift_id = reservation["rift"]
    if rift_id in _VARIANT_MAPS and "instId" in reservation:
        state = _rift_state(world, rift_id)
        if (
            state.get("phase") == "prepared" and state["id"] == reservation["instId"]
            and state["reservation"] == reservation.copy()
        ):
            return state


def _available_pressure(world, rift_id, difficulty):
    table = world.detail["riftDifficultyData"]
    if not isinstance(difficulty, str) or difficulty not in table:
        return
    row = table[difficulty]
    if row["riftId"] != rift_id or rift_id not in _VARIANT_RUNES:
        return
    level = row["difficultyLevel"]
    runes = _VARIANT_RUNES[rift_id](level)
    if runes is None or any(key not in world.detail["runeDatas"] for key in runes):
        return
    info = world.theme["riftInfo"]
    completed = info["completedDifficultyLevel"] if "completedDifficultyLevel" in info else {}
    highest = completed[rift_id] + 1 if rift_id in completed else 0
    if "difficultyLvMax" in info and rift_id in info["difficultyLvMax"]:
        highest = max(highest, info["difficultyLvMax"][rift_id])
    if level <= highest:
        return level


def set_rift_difficulty(world, request):
    error = world._require_main_world()
    if error:
        return error
    reservation = _reserved_rift(world)
    difficulty = request.get("difficulty")
    if reservation is None or "rift" not in reservation:
        return special_error("Reclamation rift difficulty is unavailable")
    rift_id = reservation["rift"]
    if _available_pressure(world, rift_id, difficulty) is None:
        return special_error("Reclamation rift difficulty is locked")
    local = _local_variant_booking(world, reservation)
    reservation["difficulty"] = difficulty
    if local is not None:
        local["reservation"]["difficulty"] = difficulty
    return {}


def set_rift_team(world, request):
    error = world._require_main_world()
    if error:
        return error
    reservation = _reserved_rift(world)
    team = request.get("team")
    if reservation is None or not isinstance(team, str) or (team and team not in world.detail["riftTeamBuffData"]):
        return special_error("Reclamation rift team is unavailable")
    local = _revisit_preparation(world, reservation) or _local_variant_booking(world, reservation)
    if local is not None:
        local["reservation"]["team"] = team
    reservation["team"] = team
    return {}


def _team_effects(world, team):
    if not team:
        return [], 0
    if team not in world.detail["riftTeamBuffData"]:
        return
    info = world.theme["riftInfo"]
    level = info["teamLv"] if "teamLv" in info else 1
    if "tech" in world.theme:
        unlocked = world.theme["tech"]["unlock"].copy()
        level = max(level, team_level_from_tech(world.detail, unlocked))
    level = min(level, len(world.detail["riftTeamBuffData"][team]))
    runes = [
        f"sandbox_1_{team}_lv{n:02d}" for n in range(1, level + 1)
        if not (team == "explorer" and n == 4)
    ]
    if level > 1:
        slots = level if level == 6 else level - 1
        runes.append(f"sandbox_1_rift_add_placeable_char_{slots}")
    if all(key in world.detail["runeDatas"] for key in runes):
        return runes, 2 if team == "explorer" and level >= 4 else 0


def _forward_camp_stages(world, dungeon):
    """The forward camp's stage in the main world and in the rift, or None without a usable camp."""
    from .base import is_forward_camp

    main = world.theme["main"]
    portable = world.detail["mapData"][world._game()["mapId"]]["monthModeNodeId"]
    center = world.detail["mapData"][dungeon["game"]["mapId"]]["centerNodeId"]
    main_nodes = main["map"]["node"]
    rift_nodes = dungeon["map"]["node"]
    if (
        portable not in main_nodes or center not in rift_nodes
        or not is_forward_camp(main_nodes[portable]) or not is_forward_camp(rift_nodes[center])
        or "stage" not in main or portable not in main["stage"]["node"]
        or "building" not in main["stage"]["node"][portable]
    ):
        return
    return main["stage"]["node"][portable], dungeon["stage"]["node"][center]


def _carry_forward_camp(world, dungeon):
    stages = _forward_camp_stages(world, dungeon)
    if stages:
        stages[1]["building"] = stages[0]["building"].copy()


def _return_forward_camp(world, dungeon, *, carried):
    from .base import record_deployed_facilities

    stages = _forward_camp_stages(world, dungeon)
    if not stages:
        return
    before = stages[0]["building"].copy()
    after = stages[1]["building"].copy()
    if not carried:
        # Older rifts may have begun with an empty camp: keep the main one and add what is new.
        taken = [row["pos"] for row in before]
        after = before + [row for row in after if row["pos"] not in taken]
    stages[0]["building"] = after
    old, new = ({(tuple(row["pos"]), row["key"]) for row in rows if row["hpRatio"] > 0} for rows in (before, after))
    portable = world.detail["mapData"][world._game()["mapId"]]["monthModeNodeId"]
    record_deployed_facilities(world, world.theme["main"]["map"]["node"][portable], old, after, new - old)


def create_rift(world, _request):
    if active_rift(world):
        return {}
    error = world._require_day_transition()
    if error:
        return error
    reservation = _reserved_rift(world)
    info = world.theme["riftInfo"]
    if reservation is None or "rift" not in reservation:
        return special_error("Reclamation rift map data is unavailable")
    rift_id = reservation["rift"]
    revisit = _revisit_preparation(world, reservation)
    state = revisit or _rift_state(world, rift_id)
    if (
        state.get("phase") != "prepared" or reservation["instId"] != state["id"]
        or (revisit is None and rift_id in info["fixFinish"].copy())
    ):
        return special_error("Reclamation rift map data is unavailable")
    game = world._game()
    day = game["day"]
    if (
        day < state["readyDay"] or day % world.game_const["daysBetweenAssessment"]
        or game["ap"] != 0 or world.checkpoints.get("assessment_day") == day
    ):
        return special_error("Enter the Reclamation rift before the next assessment")

    map_id = reservation["map"]
    if map_id not in world.detail["mapData"]:
        return special_error("Reclamation rift map data is unavailable")
    effects = _team_effects(world, reservation["team"])
    if effects is None:
        return special_error("Reclamation rift team effects are unavailable")
    team_runes, revealed = effects
    graph = world.detail["mapData"][map_id]
    distances = {node_id: row["minDistance"] for node_id, row in graph["nodes"]}
    if rift_id in _VARIANT_MAPS:
        stage_id, node_type, raid_group = _VARIANT_MAPS[rift_id]
        level = _available_pressure(world, rift_id, reservation["difficulty"])
        if level is None or not _local_variant_booking(world, reservation):
            return special_error("Reclamation rift pressure or reservation is unavailable")
        target = reservation["mainTarget"]
        sub_target = reservation["subTarget"]
        hunt = rift_id == HUNT_RIFT_ID
        if hunt:
            raid_group = hunt_rift_prey(level)
        layout = variant_layout(map_id, graph, hunt=hunt)
        if (
            not layout or target not in world.detail["riftMainTargetData"]
            or target != _VARIANT_RESERVATIONS[rift_id]()["mainTarget"]
            or sub_target not in ("", *_rift_sub_targets(rift_id, map_id))
            or (sub_target and sub_target not in world.detail["riftSubTargetData"])
        ):
            return special_error("Reclamation rift map or objective is unavailable")
        max_days = world.detail["riftMainTargetData"][target]["targetDayCount"] - int(hunt and level == 7)
        resources = [number for pressure, number in ((2, 97), (4, 3), (6, 4)) if hunt and level >= pressure]
        dungeon = build_variant_rift_dungeon(
            distances, map_id=map_id, rift_id=rift_id, target_stage_id=stage_id, target_node_type=node_type,
            max_days=max_days, raid_group_key=raid_group, raid_counts=_raid_counts(world, "NORMAL", raid_group),
            layout=layout, bounds=graph["mapConfig"]["cameraBoundMax"], resource_stages=resources, encounter=hunt,
        )
        if hunt:
            from .encounters import add_rift_encounter

            add_rift_encounter(dungeon, world.detail)
            place_hunt_prey(dungeon)
        if any(row["stageId"] not in world.detail["stageData"] for row in dungeon["map"]["node"].values()):
            return special_error("Reclamation rift stage is unavailable")
        state.update(difficultyLevel=level, targetNode=layout[2])
        if sub_target:
            state["subTarget"] = sub_target
    elif rift_id == FIXED_RIFT2_ID:
        dungeon = build_fixed_rift2_dungeon(distances, _raid_counts(world, "NORMAL", FIXED_RIFT2_RAID_GROUP))
    elif rift_id == FIXED_RIFT3_ID:
        dungeon = build_fixed_rift3_dungeon(distances, _raid_counts(world, "THIEF", FIXED_RIFT3_RAID_GROUP))
    elif rift_id == FIXED_RIFT4_ID:
        counts = _raid_counts(world, "MESSENGER", FIXED_RIFT4_RAID_GROUP)
        dungeon = build_fixed_rift4_dungeon(distances, counts)
    elif rift_id == FIXED_RIFT5_ID:
        dungeon = build_fixed_rift5_dungeon(distances)
        state["usedDays"] = {}
    else:
        dungeon = build_fixed_rift_dungeon(distances)
    if revealed:
        hidden = [key for key, node in dungeon["map"]["node"].items() if node["state"] < 2]
        for key in random.sample(hidden, min(len(hidden), revealed)):
            dungeon["map"]["node"][key]["state"] = 2
    if team_runes:
        state["teamRunes"] = team_runes
    _carry_forward_camp(world, dungeon)
    fill_layouts(dungeon)
    set_rift_weather(dungeon, reservation["climate"], graph["centerNodeId"])
    world.theme["rift"] = dungeon
    world.theme["status"]["isRift"] = True
    refresh_event_runes(world.theme, world.detail)
    troop = world.theme["troop"]
    state.update(phase="active", parentUsedChar=troop["usedChar"].copy(), coreComplete=False, campCarried=True)
    troop["usedChar"] = []
    info["gameInfo"] = {
        "status": 0, "mainProgress": [0, _TARGET_COUNTS.get(rift_id, 1)],
        "subProgress": [], "mainFail": False, "pin": None,
    }
    if rift_id in _VARIANT_MAPS:
        if "subTarget" in state:
            state["initialVisible"] = _visible_nodes(world.theme["rift"])
            info["gameInfo"]["subProgress"] = [0, _SUB_TARGETS[state["subTarget"]]]
        info["gameInfo"]["pin"] = {
            "nodeId": state["targetNode"], "badge": _RIFT_BADGE,
            "src": {"type": _RIFT_MAIN_SOURCE, "id": reservation["mainTarget"]},
        }
    info["settleInfo"] = None
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)
    return {}


def _rift_battle_pending(world):
    attempt = world.extra.get(BATTLE_ATTEMPT_KEY)
    return attempt and "finish" not in attempt


def discard_rift_ap(world):
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")
    world.theme["rift"]["game"]["ap"] = 0
    return {}


def _advance_fixed_rift3_thief(world, rift):
    raids = rift["enemy"]["enemyRush"]
    if FIXED_RIFT3_RAID_ID not in raids:
        return
    thief = raids[FIXED_RIFT3_RAID_ID]
    if thief["state"]:
        return
    path = thief["path"].copy()
    if len(path) > 1:
        thief["path"] = path[1:]
    else:
        del raids[FIXED_RIFT3_RAID_ID]
        world.theme["riftInfo"]["gameInfo"]["mainFail"] = True


def next_rift_day(world):
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")
    rift = world.theme["rift"]
    game = rift["game"]
    if game["ap"] != 0:
        return special_error("Reclamation Algorithm decisions remain")
    day = game["day"]
    map_id = game["mapId"]
    max_days = rift["map"]["season"]["total"]
    if day == max_days:
        return settle_rift(world, {})
    if map_id == FIXED_RIFT2_MAP_ID:
        state = active_rift(world)
        if state.get("defendedDay") != day:
            return special_error("Defend the Reclamation rift camp before the next night")
        state["coreComplete"] = day == max_days - 1
        world.theme["riftInfo"]["gameInfo"]["mainProgress"] = [day, max_days - 1]
        counts = _raid_counts(world, "NORMAL", FIXED_RIFT2_RAID_GROUP)
        for raid_id, raid in fixed_rift2_wave(day + 1, counts).items():
            rift["enemy"]["enemyRush"][raid_id] = raid
    elif map_id == FIXED_RIFT3_MAP_ID:
        _advance_fixed_rift3_thief(world, rift)
    week = day % world.game_const["daysBetweenAssessment"] == 0
    renew_blocks(rift, (DAY, WEEK) if week else (DAY,))
    game["day"] = day + 1
    game["maxDay"] = max_days
    game["ap"] = game["maxAp"]
    rift["map"]["season"]["remain"] = max_days - day
    if "rareAnimal" in rift["enemy"]:
        for _, animal in rift["enemy"]["rareAnimal"]:
            animal["day"] = max_days - day
    used = []
    if map_id == FIXED_RIFT5_MAP_ID:
        state = active_rift(world)
        used = list(fixed_rift5_unavailable(state["usedDays"], day=day + 1))
    world.theme["troop"]["usedChar"] = used
    return {}


def settle_rift(world, _request, *, final_battle=None):
    from .economy import add_balance, add_food

    state = active_rift(world)
    variants = world.extra.get(VARIANT_RIFT_STATE, {})
    revisits = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {})
    if not state:
        status = world.theme["status"]
        has_receipt = variants.get("receipts") or revisits.get("receipts") or any(
            world.extra.get(key, {}).get("phase") == "settled" for key in RIFT_EXTRA_FIELDS
        )
        if _reserved_rift(world) is None and has_receipt and ("isRift" not in status or not status["isRift"]):
            return {}
        return special_error("Reclamation rift settlement data is unavailable")
    if _rift_battle_pending(world):
        return special_error("Reclamation Algorithm battle is still active")

    theme = world.theme
    info = theme["riftInfo"]
    done = state["coreComplete"]
    finished = info["fixFinish"].copy()
    reservation = info["reservation"]
    rift_id = reservation["rift"]
    if done and rift_id == RANDOM_RIFT_ID:
        record_v2_achievement(world, "achieve_3_16")
        if state["difficultyLevel"] == 6:
            record_v2_achievement(world, "achieve_3_17")
    if done and rift_id == HUNT_RIFT_ID and state["difficultyLevel"] == 7:
        record_v2_achievement(world, "achieve_3_32")
    if done and rift_id == HUNT_RIFT_ID and "capture" in state:
        _record_v2_craft_units(world, "beastsCaught", 1)
    if done:
        from .progress import record_opening_reclamation_rift_clear

        record_opening_reclamation_rift_clear(world.player_data, "sandbox_1", theme)
    revisit = _revisit_preparation(world, reservation)
    bonus = []
    coins = theme["bank"]["coin"]
    for item_id, count in state.get("loot", {}).items():
        add_balance(coins if item_id in coins else theme["bag"]["material"], item_id, count)
    if revisit is not None:
        items, score = [], 0
    elif rift_id in _VARIANT_MAPS:
        level = state["difficultyLevel"]
        legacy = "subTarget" not in state and level <= 1
        items, score = _VARIANT_AWARDS[rift_id](level, core_complete=done, legacy=legacy)
        if "capture" in state:
            add_balance(theme["build"]["animal"], state["capture"], 1)
        if done:
            if "subTarget" in state:
                current, target = info["gameInfo"]["subProgress"].copy()
                if current == target:
                    hunt = rift_id == HUNT_RIFT_ID
                    reward_key = "preyQuestRewardId" if hunt else "subTargetRewardId"
                    count = min(10, 4 + level) * (10 if hunt else 1)
                    bonus = [{"id": world.detail["riftConst"][reward_key], "count": count}]
                    score += score // 4
            if "completedDifficultyLevel" not in info:
                info["completedDifficultyLevel"] = {}
            levels = info["completedDifficultyLevel"]
            previous = levels[rift_id] if rift_id in levels else None
            if previous is None or level > previous:
                variants.setdefault("completionBefore", {}).setdefault(rift_id, previous)
                variants.setdefault("completed", {})[rift_id] = level
                levels[rift_id] = level
                _project_completed_level(info, variants, rift_id)
    else:
        items, score = _AWARDS[rift_id](core_complete=done and rift_id not in finished)
    for item in (*items, *bonus):
        item_id = item["id"]
        if item_id in world.detail["foodData"]:
            add_food(theme["cook"], item_id, item["count"])
            continue
        balance = coins if item_id in coins else theme["bag"]["material"]
        add_balance(balance, item_id, item["count"])
    if items and rift_id not in _VARIANT_MAPS:
        finished.append(rift_id)
        info["fixFinish"] = finished
        if _RIFT_STATES.keys() <= set(finished):
            record_v2_achievement(world, "achieve_3_15")

    info["gameInfo"]["status"] = 1
    info["gameInfo"]["mainFail"] = not done
    if rift_id in _VARIANT_MAPS:
        info["gameInfo"]["pin"] = None
    # The page prints the health of the camp as whole percent.
    port_hp = ceil(state.get("portHp", 10000) / 100)
    info["settleInfo"] = {"reward": {"main": items, "sub": bonus}, "portHp": port_hp}
    theme["troop"]["usedChar"] = state["parentUsedChar"]
    theme["status"]["isRift"] = False
    refresh_event_runes(theme, world.detail)
    # Only the forward camp keeps what was built or broken in the rift.
    _return_forward_camp(world, theme["rift"], carried=state.get("campCarried"))
    settled = {
        "phase": "settled", "id": state["id"], "day": world._game()["day"],
        "score": score, "display": True,
    }
    if "unlockBefore" in state:
        settled["unlockBefore"] = state["unlockBefore"]
    if final_battle is not None:
        settled["lastBattle"] = {
            "id": final_battle["id"], "stageId": final_battle["stageId"],
            "reply": final_battle["finish"],
        }
    if revisit is not None:
        settled["gameInfo"] = copy_mission_state(info["gameInfo"])
        settled["settleInfo"] = copy_mission_state(info["settleInfo"])
        revisits.setdefault("receipts", {})[str(settled["id"])] = settled
        revisits.pop("prepared")
    elif rift_id in _VARIANT_MAPS:
        variants["receipts"] = {
            **{key: row for key, row in variants.get("receipts", {}).items()
               if row["day"] > settled["day"] - world.game_const["daysBetweenAssessment"]},
            str(state["id"]): {"day": settled["day"], "score": score},
        }
        variants["display"] = {
            "gameInfo": copy_mission_state(info["gameInfo"]),
            "settleInfo": copy_mission_state(info["settleInfo"]),
        }
        variants.pop("prepared")
    else:
        world.extra[_RIFT_STATES[rift_id]] = settled
    world.extra.pop(BATTLE_ATTEMPT_KEY, None)
    return {}


def replay_finished_rift_battle(world, result):
    revisits = world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}).get("receipts", {})
    for state in (_rift_state(world, FIXED_RIFT2_ID), *revisits.values()):
        battle = state.get("lastBattle")
        if (
            battle and state["day"] == world._game()["day"]
            and result.get("battleId") == battle["id"]
            and result.get("stageId") in (None, "", battle["stageId"])
        ):
            return dict(battle["reply"])


def close_rift(world, _request):
    if "isRift" in world.theme["status"] and world.theme["status"]["isRift"]:
        return special_error("The active Reclamation rift needs its original outcome data")
    state = world.theme["riftInfo"]
    if _settlement_open(state):
        state["settleInfo"] = None
        # The settlement page reads the booking and the blocks of the settled rift until now.
        state["reservation"] = None
        world.theme["rift"] = None
        revisit = _open_revisit_receipt(world.extra.get(FIXED_RIFT2_REVISIT_STATE, {}))
        if revisit is not None:
            state["gameInfo"] = None
            revisit["display"] = False
        variant = world.extra.get(VARIANT_RIFT_STATE, {})
        if variant.pop("display", None) is not None:
            state["gameInfo"] = None
        for key in RIFT_EXTRA_FIELDS:
            local = world.extra.get(key, {})
            if local.get("display"):
                state["gameInfo"] = None
                local["display"] = False
    return {}
