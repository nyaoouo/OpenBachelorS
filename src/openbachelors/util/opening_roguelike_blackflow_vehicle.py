from .const_json_loader import ConstJsonLike
from .opening_roguelike_blackflow_scrap import (
    BLACKFLOW_SUPPORTED_SCRAPS,
    scrap_catalogue,
    walk_blackflow_vehicle,
    vehicle_step_cost,
)


def _active_vehicle(scrap):
    if scrap is None or "activeVehicle" not in scrap or "inventory" not in scrap:
        return None
    vehicle = scrap["activeVehicle"]
    if "instId" not in vehicle or vehicle["isWalk"]:
        return None
    inst_id = vehicle["instId"]
    inventory = scrap["inventory"]
    if not isinstance(inst_id, str) or inst_id not in inventory:
        return None
    item = inventory[inst_id]
    if item["id"] in BLACKFLOW_SUPPORTED_SCRAPS and item["useCnt"] > 0:
        return inst_id, item


def _is_grid_position(position):
    return isinstance(position, (dict, ConstJsonLike)) and all(
        axis in position and type(position[axis]) is int for axis in ("x", "y")
    )


def blackflow_vehicle_landing(
    scrap, *, origin_id, origin_pos, destination_id, destination_pos, target_type,
):
    if (
        not isinstance(origin_id, str) or not origin_id
        or not isinstance(destination_id, str) or not destination_id or origin_id == destination_id
        or not _is_grid_position(origin_pos) or not _is_grid_position(destination_pos)
        or not isinstance(target_type, str) or not target_type
    ):
        return None
    if (origin_pos["x"], origin_pos["y"]) == (destination_pos["x"], destination_pos["y"]):
        return None
    active = _active_vehicle(scrap)
    if active is None:
        return None
    inst_id, item = active
    step = vehicle_step_cost(item, origin_pos, destination_pos, target_type)
    if step is not None:
        return {"instId": inst_id, "step": step}


def blackflow_vehicle_spend(scrap, landing, *, breaks=False):
    """Use the active vehicle once; it leaves the inventory after its last use, or after any use when it `breaks`."""
    if not isinstance(landing, dict):
        return None
    active = _active_vehicle(scrap)
    if active is None:
        return None
    inst_id, item = active
    if landing.get("instId") != inst_id:
        return None
    step = scrap_catalogue()["moveScrapData"][item["id"]]["step"]
    if type(landing.get("step")) is not int or landing["step"] != step:
        return None

    remaining = item["useCnt"] - 1
    if remaining > 0 and not breaks:
        item["useCnt"] = remaining
        return {}
    del scrap["inventory"][inst_id]
    walk_blackflow_vehicle(scrap["activeVehicle"])
    return {"inventory": [inst_id], "activeVehicle": ["instId"]}
