from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from ..const.filepath import RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..depot.item_use import ItemUseError
from ..util.player_data import player_data_decorator


router = APIRouter(prefix="/reslock")
ITEM_TABLE = RES_EXCEL_DIRPATH + "item_table.json"


def _inventory_changes(source, target, item_id, count):
    available = source[item_id] if item_id in source else 0
    if available < count:
        raise ItemUseError("道具数量不足")
    target_count = target[item_id] if item_id in target else 0
    return {item_id: available - count}, {item_id: target_count + count}


def _consumable_changes(source, target, item_id, inst_id, count):
    if not isinstance(inst_id, str) or item_id not in source or inst_id not in source[item_id]:
        raise ItemUseError("道具实例不存在")
    origin = source[item_id][inst_id]
    if origin["count"] < count:
        raise ItemUseError("道具数量不足")

    expiry = origin["ts"]
    target_stack = target[item_id].copy() if item_id in target else {}
    target_id = next(
        (key for key, entry in target_stack.items() if entry["ts"] == expiry), None
    )
    if target_id is None:
        last_slot = max((int(key) for key in target_stack if key.isdecimal()), default=-1)
        target_id = str(last_slot + 1)
    previous = target_stack.get(target_id, {}).get("count", 0)

    return (
        {item_id: {inst_id: {"ts": expiry, "count": origin["count"] - count}}},
        {item_id: {target_id: {"ts": expiry, "count": previous + count}}},
    )


async def _move_resource(player_data, request, *, bucket, lock):
    if not player_data.is_opening:
        raise HTTPException(status_code=404)

    payload = await request.json()
    item_id, count = payload.get("itemId"), payload.get("count")
    catalog = const_json_loader[ITEM_TABLE]["items"]
    classification = "MATERIAL" if bucket == "inventory" else "CONSUME"
    definition = catalog[item_id] if isinstance(item_id, str) and item_id in catalog else None
    if (
        definition is None or not definition["canReslock"]
        or definition["classifyType"] != classification
    ):
        return JSONResponse({"result": 1, "error": "该道具不支持保险库操作"})
    if type(count) is not int or count <= 0:
        return JSONResponse({"result": 1, "error": "道具数量无效"})

    regular = player_data[bucket] if bucket in player_data else {}
    vault = player_data["reslock"] if "reslock" in player_data else {}
    locked = vault[bucket] if bucket in vault else {}
    source, target = (regular, locked) if lock else (locked, regular)
    try:
        if bucket == "inventory":
            remaining, received = _inventory_changes(source, target, item_id, count)
        else:
            remaining, received = _consumable_changes(source, target, item_id, payload.get("instId"), count)
    except ItemUseError as error:
        return JSONResponse({"result": 1, "error": str(error)})

    player_data[bucket] = remaining if lock else received
    player_data["reslock"] = {bucket: received if lock else remaining}
    return {}


@router.post("/lockInventory")
@player_data_decorator
async def reslock_lockInventory(player_data, request: Request):
    return await _move_resource(player_data, request, bucket="inventory", lock=True)


@router.post("/unlockInventory")
@player_data_decorator
async def reslock_unlockInventory(player_data, request: Request):
    return await _move_resource(player_data, request, bucket="inventory", lock=False)


@router.post("/lockConsumable")
@player_data_decorator
async def reslock_lockConsumable(player_data, request: Request):
    return await _move_resource(player_data, request, bucket="consumable", lock=True)


@router.post("/unlockConsumable")
@player_data_decorator
async def reslock_unlockConsumable(player_data, request: Request):
    return await _move_resource(player_data, request, bucket="consumable", lock=False)
