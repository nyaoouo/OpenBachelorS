import random


from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_roguelike import RUN_PROGRESS


BLACKFLOW_SCRAP = "blackflowScrap"
BLACKFLOW_WHEEL = "rogue_6_scrap_M_01"
BLACKFLOW_WHEEL_PRICE = 2
BLACKFLOW_MOSS = "rogue_6_scrap_G_07"
BLACKFLOW_MOSS_BALL = "rogue_6_scrap_G_08"
_SCRAP_BYPRODUCTS = {BLACKFLOW_MOSS: (BLACKFLOW_MOSS_BALL,) * 3}
BLACKFLOW_TRADE_CAPACITY = {"rogue_6_band_19": 2, "rogue_6_band_20": 4, "rogue_6_band_27": 4}
BLACKFLOW_TRADE_GIFT_BANDS = {"rogue_6_band_20", "rogue_6_band_27"}
BLACKFLOW_STARTING_SCRAP = {
    "rogue_6_band_5": (BLACKFLOW_MOSS,),
    "rogue_6_band_27": (BLACKFLOW_MOSS_BALL,) * 3,
}
BLACKFLOW_TRAVEL_FLUFF = "rogue_6_scrap_G_16"
BLACKFLOW_SUPPORTED_SCRAPS = frozenset(f"rogue_6_scrap_M_{number:02d}" for number in range(1, 17))
LOCAL_VEHICLES = {"rogue_6_scrap_M_04", "rogue_6_scrap_M_07"}
# Local approximation: observed informant draw counts (lubiao blackstream archive, n=5676), not official weights.
BLACKFLOW_INFORMANT_WEIGHTS = (
    ("rogue_6_scrap_M_04", 1363),
    ("rogue_6_scrap_M_08", 1403),
    ("rogue_6_scrap_M_09", 1384),
    ("rogue_6_scrap_M_10", 1338),
    ("rogue_6_scrap_M_11", 163),
    ("rogue_6_scrap_M_12", 25),
)
# Kinds of parts which events and battles draw from. Parts that are never random or come from better sources
# stay out: https://prts.wiki/w/拟造物质编目
PART_KINDS = ("MOVE", "PASSIVE", "GOODS")
_UNPAID_PARTS = {f"rogue_6_scrap_{part}" for part in (
    "M_08", "M_11", "M_12", "P_04", "P_05", "P_06", "P_08", "G_08", "G_09", "G_10", "G_11", "G_12", "G_16", "G_18",
)}
# Local chance: the wiki only says that a battle drops a part with a high probability.
BATTLE_PART_PERCENT = 80
PIONEER_ZONE_POOL = "pool_scrap_6"
PIONEER_START_POOLS = {
    "rogue_6_band_18": ("pool_scrap_3",),
    "rogue_6_band_26": ("pool_scrap_18",),
}
PIONEER_START_ITEMS = {"rogue_6_band_26": (BLACKFLOW_TRAVEL_FLUFF,)}
PIONEER_BANDS = frozenset({"rogue_6_band_17", *PIONEER_START_POOLS, *PIONEER_START_ITEMS})


def scrap_catalogue():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["scrap"]


def pioneer_pool_candidates(pool_id):
    """Pool membership by type and rarity; V079 defines no pool tables."""
    catalogue = scrap_catalogue()
    kinds = {"pool_scrap_3": ("MOVE",), "pool_scrap_6": ("MOVE", "PASSIVE"), "pool_scrap_18": ("MOVE",)}[pool_id]
    items = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]["items"]
    return sorted(
        item_id for item_id, kind in catalogue["scrapItemToType"]
        if kind in kinds and (pool_id != "pool_scrap_18" or items[item_id]["rarity"] == "RARE")
    )


def pioneer_scrap_draw(pool_id, seed, supported=None):
    """Draw from the supported part of the pool; the wheel when none is supported."""
    supported = BLACKFLOW_SUPPORTED_SCRAPS if supported is None else supported
    candidates = [item_id for item_id in pioneer_pool_candidates(pool_id) if item_id in supported]
    return random.Random(seed).choice(candidates) if candidates else BLACKFLOW_WHEEL


def informant_scrap_pick(roll):
    """The informant scrap whose weight interval holds `roll`, in [0, total weight)."""
    for item_id, weight in BLACKFLOW_INFORMANT_WEIGHTS:
        if roll < weight:
            return item_id
        roll -= weight
    raise ValueError("Informant roll out of range")


def informant_scrap_draw(seed):
    total = sum(weight for _, weight in BLACKFLOW_INFORMANT_WEIGHTS)
    return informant_scrap_pick(random.Random(seed).randrange(total))


def scrap_enrolled(item_id, start):
    """Whether a part is in the game for a run that began at `start`."""
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]
    enroll = details["archiveComp"]["scrap"]["scraps"][item_id]["enrollConditionId"]
    return not enroll or details["enrolls"][enroll]["enrollTime"] <= start


def part_pool(kind, start):
    """The sorted parts of one kind which events and battles draw from."""
    return sorted(
        item_id for item_id, item_kind in scrap_catalogue()["scrapItemToType"]
        if item_kind == kind and item_id not in _UNPAID_PARTS and scrap_enrolled(item_id, start)
    )


def battle_part_draw(seed, start, *, certain):
    """The part an ordinary, elite or event battle drops, or None."""
    rng = random.Random(seed)
    if certain or rng.randrange(100) < BATTLE_PART_PERCENT:
        return rng.choice(part_pool(rng.choice(PART_KINDS), start))


def scrap_use_count(item_id):
    """Moves a fresh scrap offers, from the table's `count`; scraps with no moves carry 0."""
    moves = scrap_catalogue()["moveScrapData"]
    return moves[item_id]["count"] if item_id in moves else 0


def blackflow_selected_band(current):
    relics = current["inventory"]["relic"]
    # The monthly team awards its fixed collectible before the selected squad.
    for slot in ("r_0", "r_1"):
        if slot in relics and relics[slot]["id"].startswith("rogue_6_band_"):
            return relics[slot]["id"]
    return None


def blackflow_scrap_capacity(band, *, grade=0):
    return 10 + BLACKFLOW_TRADE_CAPACITY.get(band, 0) - (2 if grade >= 7 else 0)


def new_blackflow_scrap(player_data, band=None, *, grade=0):
    progress = {"nextNumber": 1}
    if band in PIONEER_BANDS:
        progress["zoneGrants"] = {}
    player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_SCRAP] = progress
    return {
        "activeVehicle": {"isWalk": True}, "inventory": {},
        "limit": blackflow_scrap_capacity(band, grade=grade),
    }


def blackflow_scrap_progress(player_data):
    return player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(BLACKFLOW_SCRAP)


def can_add_blackflow_scraps(scrap, item_ids):
    """Check the paid items in insertion order, including their immediate byproducts."""
    free = scrap["limit"] - len(scrap["inventory"])
    for item_id in item_ids:
        if free <= 0:
            return False
        free -= 1 + len(_SCRAP_BYPRODUCTS.get(item_id, ()))
    return True


def add_blackflow_scrap(scrap, progress, item_id):
    inventory = scrap["inventory"]
    if len(inventory) >= scrap["limit"]:
        return
    catalogue = scrap_catalogue()
    kinds = {"MOVE": "moveScrapData", "GOODS": "goodsScrapData", "PASSIVE": "passiveScrapData"}
    definition = catalogue[kinds[catalogue["scrapItemToType"][item_id]]][item_id]
    for _, entry in inventory:
        if entry["id"] == BLACKFLOW_MOSS:
            entry["value"] += 1
        elif entry["id"] == "rogue_6_scrap_G_09":
            entry["value"] += 4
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
    if item_id not in acquired:
        acquired.append(item_id)
    for byproduct in _SCRAP_BYPRODUCTS.get(item_id, ()):
        add_blackflow_scrap(scrap, progress, byproduct)
    return inst_id


def vehicle_step_cost(item, origin, destination, target_type):
    if item["id"] not in BLACKFLOW_SUPPORTED_SCRAPS or not target_type or origin == destination:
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
    vehicle = scrap["activeVehicle"]
    inventory = scrap["inventory"]
    for slot in [slot for slot, item in inventory if item["id"] in LOCAL_VEHICLES]:
        if "instId" in vehicle and vehicle["instId"] == slot:
            walk_blackflow_vehicle(vehicle)
        del inventory[slot]


def current_blackflow_scrap(player_data):
    if not player_data.is_opening or blackflow_scrap_progress(player_data) is None:
        return None
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return None
    current = rogue["current"]
    if current["game"]["theme"] == "rogue_6" and "scrap" in current["module"]:
        return current["module"]["scrap"]


def walk_blackflow_vehicle(vehicle):
    vehicle["isWalk"] = True
    if "instId" in vehicle:
        del vehicle["instId"]


def change_blackflow_vehicle(player_data, payload):
    scrap = current_blackflow_scrap(player_data)
    walk = payload.get("toWalk")
    if scrap is None or walk not in (0, 1):
        return {"result": 1, "error": "Unavailable Blackflow vehicle change"}
    vehicle = scrap["activeVehicle"]
    if walk:
        if vehicle["isWalk"] and "instId" not in vehicle:
            return {}
        walk_blackflow_vehicle(vehicle)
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


def discard_blackflow_scrap(player_data, payload, refresh_recycle_goods=None):
    scrap = current_blackflow_scrap(player_data)
    inst_id = payload.get("instId")
    if scrap is None or not isinstance(inst_id, str):
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    current = player_data["rlv2"]["current"]
    inventory = scrap["inventory"]
    vehicle = scrap["activeVehicle"]
    if inst_id not in inventory:
        return {"result": 1, "error": "Unavailable Blackflow scrap"}
    del inventory[inst_id]
    if "instId" in vehicle and vehicle["instId"] == inst_id:
        walk_blackflow_vehicle(vehicle)
    if refresh_recycle_goods is not None:
        refresh_recycle_goods(current, scrap)
    return {}
