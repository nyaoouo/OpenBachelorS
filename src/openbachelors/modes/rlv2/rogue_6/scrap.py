import random


from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ...run_economy import economy
from ..base import ThemeModule
from ..game import RUN_PROGRESS
from .goods_scrap import BLACKFLOW_MOSS_BALL, GOODS
from .move_scrap import VEHICLE_SCRAPS, is_local_vehicle
from .passive_scrap import PASSIVE_SCRAPS
from ....util.run_random import weighted_sample


BLACKFLOW_SCRAP = "blackflowScrap"
BLACKFLOW_WHEEL = "rogue_6_scrap_M_01"
BLACKFLOW_MOSS = "rogue_6_scrap_G_07"
BLACKFLOW_TRADE_CAPACITY = {"rogue_6_band_19": 2, "rogue_6_band_20": 4, "rogue_6_band_27": 4}
BLACKFLOW_TRADE_GIFT_BANDS = {"rogue_6_band_20", "rogue_6_band_27"}
BLACKFLOW_STARTING_SCRAP = {
    "rogue_6_band_5": (BLACKFLOW_MOSS,),
    "rogue_6_band_27": (BLACKFLOW_MOSS_BALL,) * 3,
}
BLACKFLOW_TRAVEL_FLUFF = "rogue_6_scrap_G_16"


# A part of the add-on; a run which has it draws by the second set.
ADDON_PART = "rogue_6_scrap_M_13"
# Kinds of parts which events draw from.
PART_KINDS = ("MOVE", "PASSIVE", "GOODS")
# 牙齿: a battle that gives a part offers one more to pick from.
MORE_PARTS = "rogue_6_outbuff_36"
PIONEER_ZONE_POOL = "pool_scrap_6"
PIONEER_START_POOLS = {
    "rogue_6_band_18": ("pool_scrap_3",),
    "rogue_6_band_26": ("pool_scrap_18",),
}
PIONEER_START_ITEMS = {"rogue_6_band_26": (BLACKFLOW_TRAVEL_FLUFF,)}
PIONEER_BANDS = frozenset({"rogue_6_band_17", *PIONEER_START_POOLS, *PIONEER_START_ITEMS})


def scrap_catalogue():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["scrap"]


def scrap_enrolled(item_id, start):
    """Whether a part is in the game for a run that began at `start`."""
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]
    enroll = details["archiveComp"]["scrap"]["scraps"][item_id]["enrollConditionId"]
    return not enroll or details["enrolls"][enroll]["enrollTime"] <= start


def _addon_weights(draw):
    """The set with the add-on: a row of its own, else the set without it and what the add-on adds."""
    own = economy("parts.addon_weights")
    if draw in own:
        return own[draw]
    return {**economy("parts.pool_weights")[draw], **economy("parts.addon_extra_weights").get(draw, {})}


def draw_weights(draw, start=None):
    """{part: count} of one draw for a run which began at `start`; without it, with the add-on."""
    if start is None or scrap_enrolled(ADDON_PART, start):
        return _addon_weights(draw)
    return {part: count for part, count in economy("parts.pool_weights")[draw].items() if scrap_enrolled(part, start)}


def pioneer_scrap_draw(pool_id, seed, supported=None, *, start=None):
    """Draw from the supported part of the pool by its observed counts; the wheel when none is supported."""
    if supported is None:
        goods = {key for key, _ in scrap_catalogue()["goodsScrapData"]}
        supported = VEHICLE_SCRAPS | PASSIVE_SCRAPS | goods
    weights = {key: count for key, count in draw_weights(pool_id, start).items() if key in supported}
    return weighted_sample(random.Random(seed), weights)[0] if weights else BLACKFLOW_WHEEL


def informant_scrap_draw(seed, start=None):
    return weighted_sample(random.Random(seed), draw_weights("informant", start))[0]


def battle_part_draw(seed, start, *, certain, elite=False, boss=False, parts=1):
    """The parts to pick one from after a battle, or none."""
    rng = random.Random(seed)
    if certain or rng.randrange(100) < economy("parts.battle_percent"):
        draw = "battle_boss" if boss else "battle_elite" if elite else "battle"
        return weighted_sample(rng, draw_weights(draw, start), parts)
    return []


def scrap_use_count(item_id):
    """Moves a fresh scrap offers, from the table's `count`; scraps with no moves carry 0."""
    moves = scrap_catalogue()["moveScrapData"]
    return moves[item_id]["count"] if item_id in moves else 0


def selected_band(current):
    relics = current["inventory"]["relic"]
    # The monthly team awards its fixed collectible before the selected squad.
    for slot in ("r_0", "r_1"):
        if slot in relics and relics[slot]["id"].startswith("rogue_6_band_"):
            return relics[slot]["id"]
    return None


def scrap_capacity(band, *, grade=0):
    return 10 + BLACKFLOW_TRADE_CAPACITY.get(band, 0) - (2 if grade >= 7 else 0)


def new_scrap(player_data, band=None, *, grade=0):
    progress = {"nextNumber": 1}
    if band in PIONEER_BANDS:
        progress["zoneGrants"] = {}
    player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_SCRAP] = progress
    return {
        "activeVehicle": {"isWalk": True}, "inventory": {},
        "limit": scrap_capacity(band, grade=grade),
    }


def scrap_progress(player_data):
    return player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_SCRAP)


def parts_gained(run_progress):
    """How many parts a run has handed out, by the numbering of `add_scrap`."""
    return run_progress[BLACKFLOW_SCRAP]["nextNumber"] - 1 if BLACKFLOW_SCRAP in run_progress else 0


def add_scrap(scrap, progress, item_id):
    """Add a part, also above the limit: the client then blocks every move until parts are thrown away."""
    inventory = scrap["inventory"]
    catalogue = scrap_catalogue()
    kinds = {"MOVE": "moveScrapData", "GOODS": "goodsScrapData", "PASSIVE": "passiveScrapData"}
    definition = catalogue[kinds[catalogue["scrapItemToType"][item_id]]][item_id]
    for _, entry in inventory:
        held = GOODS.get(entry["id"])
        if held is not None and held.acquired_gain:
            entry["value"] += held.acquired_gain
    number = progress["nextNumber"]
    while f"s_{number}" in inventory:
        number += 1
    inst_id = f"s_{number}"
    progress["nextNumber"] = number + 1
    inventory[inst_id] = {
        "instId": inst_id, "id": item_id, "value": definition["sellPrice"],
        "useCnt": scrap_use_count(item_id), "ts": int(faketime()),
    }
    acquired = progress.setdefault("acquired", [])
    progress.setdefault("gainTypes", []).append(catalogue["scrapItemToType"][item_id])
    if item_id not in acquired:
        acquired.append(item_id)
    good = GOODS.get(item_id)
    for byproduct in good.byproducts if good is not None else ():
        add_scrap(scrap, progress, byproduct)
    return inst_id


def vehicle_step_cost(item, origin, destination, target_type):
    if item["id"] not in VEHICLE_SCRAPS or not target_type or origin == destination:
        return None
    catalogue = scrap_catalogue()
    move = catalogue["moveScrapData"][item["id"]]
    if item["useCnt"] <= 0:
        return None
    kinds = move["node"].copy()
    battle = target_type in ("BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "BATTLE_SAVAGE")
    if not (
        "ALL" in kinds or target_type in kinds or ("BATTLES" in kinds and battle)
        or ("EVENTS" in kinds and not battle and target_type not in ("EMPTY", "UNKNOWN"))
        or ("BATTLE_SHOP" in kinds and target_type == "SHOP")
    ):
        return None
    column = destination["x"] - origin["x"]
    row = destination["y"] - origin["y"]
    if move["rangeType"] == "FULL_MAP":
        return move["step"]
    if move["rangeType"] == "FULL_ROW_COL":
        return move["step"] if not column or not row else None
    if move["rangeType"] != "RANGE":
        return None
    for _, offset in catalogue["moveScrapRangeData"][move["range"]]["grids"]:
        if offset["col"] == column and offset["row"] == row:
            return move["step"]


def expire_zone_vehicles(scrap):
    for slot in [slot for slot, item in scrap["inventory"] if is_local_vehicle(item["id"])]:
        drop_part(scrap, slot)


def current_scrap(player_data):
    if not player_data.is_opening or scrap_progress(player_data) is None:
        return None
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return None
    current = rogue["current"]
    if current["game"]["theme"] == "rogue_6" and "scrap" in current["module"]:
        return current["module"]["scrap"]


def drop_part(scrap, slot):
    """Take a part out of the box; the vehicle in use is left with it."""
    del scrap["inventory"][slot]
    vehicle = scrap["activeVehicle"]
    if "instId" in vehicle and vehicle["instId"] == slot:
        walk_vehicle(vehicle)


def walk_vehicle(vehicle):
    vehicle["isWalk"] = True
    if "instId" in vehicle:
        del vehicle["instId"]


def change_vehicle(player_data, payload):
    scrap = current_scrap(player_data)
    walk = payload.get("toWalk")
    if scrap is None or walk not in (0, 1):
        return {"result": 1, "error": "Unavailable Blackflow vehicle change"}
    vehicle = scrap["activeVehicle"]
    if walk:
        if vehicle["isWalk"] and "instId" not in vehicle:
            return {}
        walk_vehicle(vehicle)
        return {}

    inventory = scrap["inventory"]
    inst_id = payload.get("scrapInstId")
    if not isinstance(inst_id, str) or inst_id not in inventory:
        return {"result": 1, "error": "Unavailable Blackflow vehicle"}
    item = inventory[inst_id]
    moves = scrap_catalogue()["moveScrapData"]
    item_id = item["id"]
    if item_id not in moves or item["useCnt"] <= 0:
        return {"result": 1, "error": "Unavailable Blackflow vehicle"}
    if not vehicle["isWalk"] and "instId" in vehicle and vehicle["instId"] == inst_id:
        return {}
    vehicle["isWalk"] = False
    vehicle["instId"] = inst_id
    return {}


def discard_part(player_data, payload, refresh_recycle_goods=None):
    scrap = current_scrap(player_data)
    inst_id = payload.get("instId")
    if scrap is None or not isinstance(inst_id, str):
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    current = player_data["rlv2"]["current"]
    inventory = scrap["inventory"]
    if inst_id not in inventory:
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    drop_part(scrap, inst_id)
    if refresh_recycle_goods is not None:
        refresh_recycle_goods(current, scrap)
    return {}


ENTRY = ThemeModule(id="SCRAP")
