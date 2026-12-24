"""The moving engine parts (载具) of rogue_6 黑流树海: what each does beside its row of moveScrapData."""
from collections.abc import Callable
from dataclasses import dataclass

from ....const.json_const import false
from ....registry import Entry, Registry
from ..game import RUN_PROGRESS
from ..items import apply_run_resource


@dataclass(frozen=True, kw_only=True)
class Vehicle(Entry):
    """What one moving part does; the id is its scrap id. A run can give the parts listed here."""

    # it leaves the box with the floor, and 安眠一隅 gives no such part
    local: bool = False
    # a merchant of any run buys it while it has uses left; the others only one of an ordinary run
    sold_in_any_run: bool = False
    # a move which does not name the own cell goes to a drawn cell, and can reach 安眠一隅
    random_jump: bool = False
    # a move with it may not end on a completed node
    new_nodes_only: bool = False
    # the node type a floor's exit counts as for a move with it; None = the node's own
    exit_type: str | None = None
    # a move with it was spent, before the passive parts act: (manager, current)
    arrived: Callable | None = None


def _announce_jump(manager, current):
    manager.response.setdefault("pushMessage", []).append({"path": "rlv2VehicleRandMove", "payload": {}})


def _gain_hope(manager, current):
    apply_run_resource(current["player"]["property"], "POPULATION", 2)


def _gain_gold(manager, current):
    apply_run_resource(current["player"]["property"], "GOLD", 4)


def _gain_steps(manager, current):
    grid = current["module"]["gridZone"]
    grid["stepRemain"] += 3
    grid["needConfirmStepZero"] = false


def _open_shop(manager, current):
    # treasure.py draws through scrap.py, which reads this registry.
    from .treasure import BLACKFLOW_TREASURE_MARK, blackflow_treasure_enabled

    run = manager.player_data.extra_save.save_obj[RUN_PROGRESS]
    node = manager.get_current_node()
    node["type"] = manager.get_node_type_int(manager.theme_id, manager.NodeType.SHOP)
    if "realContent" in node:
        del node["realContent"]
    if "attach" in node:
        marks = node["attach"].copy()
        if BLACKFLOW_TREASURE_MARK in marks and blackflow_treasure_enabled(current, run):
            node["attach"] = [BLACKFLOW_TREASURE_MARK]
        else:
            del node["attach"]


_ENTRIES = (
    Vehicle(id="rogue_6_scrap_M_01", sold_in_any_run=True),
    Vehicle(id="rogue_6_scrap_M_02"),
    Vehicle(id="rogue_6_scrap_M_03"),
    Vehicle(id="rogue_6_scrap_M_04", local=True),
    Vehicle(id="rogue_6_scrap_M_05"),
    Vehicle(id="rogue_6_scrap_M_06"),
    Vehicle(id="rogue_6_scrap_M_07", local=True, random_jump=True, arrived=_announce_jump),
    Vehicle(id="rogue_6_scrap_M_08"),
    Vehicle(id="rogue_6_scrap_M_09", arrived=_gain_hope),
    Vehicle(id="rogue_6_scrap_M_10", arrived=_gain_gold),
    Vehicle(id="rogue_6_scrap_M_11"),
    Vehicle(id="rogue_6_scrap_M_12", arrived=_gain_steps),
    Vehicle(id="rogue_6_scrap_M_13", exit_type="EVACUATE"),
    Vehicle(id="rogue_6_scrap_M_14"),
    Vehicle(id="rogue_6_scrap_M_15"),
    Vehicle(id="rogue_6_scrap_M_16", new_nodes_only=True, arrived=_open_shop),
)
VEHICLES: Registry[Vehicle] = Registry("rlv2-vehicles", lambda: _ENTRIES)
VEHICLE_SCRAPS = frozenset(vehicle.id for vehicle in _ENTRIES)


def is_local_vehicle(item_id):
    vehicle = VEHICLES.get(item_id)
    return vehicle is not None and vehicle.local


def jumps_at_random(item_id):
    vehicle = VEHICLES.get(item_id)
    return vehicle is not None and vehicle.random_jump
