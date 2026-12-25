import random


from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ..base import ThemeModule
from ..game import RUN_PROGRESS
from .goods_scrap import BLACKFLOW_MOSS_BALL, GOODS
from .move_scrap import VEHICLE_SCRAPS, is_local_vehicle
from .passive_scrap import PASSIVE_SCRAPS
from ....util.run_random import weighted_sample


BLACKFLOW_SCRAP = "blackflowScrap"
BLACKFLOW_WHEEL = "rogue_6_scrap_M_01"
BLACKFLOW_WHEEL_PRICE = 2
BLACKFLOW_MOSS = "rogue_6_scrap_G_07"
BLACKFLOW_TRADE_CAPACITY = {"rogue_6_band_19": 2, "rogue_6_band_20": 4, "rogue_6_band_27": 4}
BLACKFLOW_TRADE_GIFT_BANDS = {"rogue_6_band_20", "rogue_6_band_27"}
BLACKFLOW_STARTING_SCRAP = {
    "rogue_6_band_5": (BLACKFLOW_MOSS,),
    "rogue_6_band_27": (BLACKFLOW_MOSS_BALL,) * 3,
}
BLACKFLOW_TRAVEL_FLUFF = "rogue_6_scrap_G_16"


def scrap_weights(**counts):
    return {f"rogue_6_scrap_{part}": count for part, count in counts.items()}


# observed counts, lubiao.wiki, not official weights: the set without the add-on. first_step is 先行一步,
# MOVE to GOODS are the kinds of 货从口出. pool_scrap_18 was seen with the add-on only.
# final is 险路尽头 and evacuate 险路小径. duel_left and duel_middle are the parts 狭路相逢 offers for those enemies.
BLACKFLOW_BASE_WEIGHTS = {
    "pool_scrap_3": scrap_weights(
        M_01=743, M_02=733, M_03=812, M_04=198, M_05=374, M_06=181, M_07=185, M_08=83, M_09=89, M_10=89, M_11=14,
    ),
    "pool_scrap_6": scrap_weights(
        M_01=132, M_02=122, M_03=139, M_04=24, M_05=39, M_06=33, M_07=52, M_08=23, M_09=39, M_10=54, M_11=5, M_12=6,
        P_01=105, P_02=100, P_03=105, P_04=20, P_05=26, P_06=24,
    ),
    "pool_scrap_7": scrap_weights(G_09=596, G_10=701, G_11=306),
    "pool_scrap_8": scrap_weights(M_01=648, M_02=590, M_03=659, M_04=163, M_05=137, M_06=142, M_07=142),
    "pool_scrap_9": scrap_weights(G_02=556, G_03=281, G_04=273, G_05=601, G_06=306, G_07=566),
    "pool_scrap_18": scrap_weights(M_08=931, M_09=924, M_10=923, M_11=237, M_12=50, M_13=456, M_14=253, M_16=217),
    "first_step": scrap_weights(
        M_01=722, M_02=690, M_03=723, M_04=175, M_05=374, M_06=178, M_07=189, M_08=95, M_09=78, M_10=85, M_11=14,
    ),
    "battle": scrap_weights(
        G_01=802, G_02=41, G_03=22, G_04=21, G_05=85, G_06=50, G_07=42, G_08=677, M_01=482, M_02=478, M_03=299,
        M_04=38, M_05=27, M_06=26, M_07=118, M_08=48, M_09=82, M_10=79, M_11=4, P_01=664, P_02=636, P_03=668,
        P_04=143, P_05=124, P_06=142,
    ),
    "battle_elite": scrap_weights(
        G_01=799, G_08=614, M_01=444, M_02=424, M_03=282, M_04=60, M_07=89, M_08=56, M_09=117, M_10=118, M_11=2,
        P_01=671, P_02=673, P_03=698, P_04=216, P_05=198, P_06=195,
    ),
    "battle_boss": scrap_weights(M_01=2635, M_02=2651, M_03=1862, M_05=1926, M_06=1878),
    "final": scrap_weights(M_01=300, M_02=297, M_03=198, M_05=197, M_06=227),
    "evacuate": scrap_weights(M_08=72, M_09=83, M_10=78, M_11=24, M_12=4),
    "informant": scrap_weights(M_04=1363, M_08=1403, M_09=1384, M_10=1338, M_11=163, M_12=25),
    "MOVE": scrap_weights(M_03=128, M_05=56, M_06=51, M_09=15, M_10=11, M_11=5),
    "PASSIVE": scrap_weights(P_01=75, P_02=64, P_03=77, P_04=14, P_05=9, P_06=7),
    "GOODS": scrap_weights(G_02=50, G_03=50, G_04=21, G_05=41, G_06=43, G_07=20, G_09=12, G_10=13),
    "dance_goods": scrap_weights(
        G_01=200, G_02=112, G_03=55, G_04=55, G_05=205, G_06=115, G_07=108, G_09=34, G_10=27,
    ),
    "dance_move": scrap_weights(
        M_01=114, M_02=106, M_03=120, M_04=36, M_05=62, M_06=27, M_07=24, M_08=14, M_09=20, M_10=7, M_11=5,
    ),
    "duel_left": scrap_weights(
        G_01=12, G_02=11, G_03=2, G_04=2, G_05=16, G_06=11, G_07=6, M_01=11, M_02=13, M_03=5, M_04=5, M_05=1, M_06=3,
        M_07=2, M_08=2, M_09=4, M_10=2, P_01=2, P_02=4, P_03=3,
    ),
    "duel_middle": scrap_weights(
        G_03=379, G_04=380, G_05=100, G_06=304, G_09=87, G_10=98, M_07=61, M_08=191, M_09=214, M_10=190, M_11=8,
        M_12=6,
    ),
}


def _with_addon(draw, **counts):
    return {**BLACKFLOW_BASE_WEIGHTS[draw], **scrap_weights(**counts)}


# observed counts, lubiao.wiki, not official weights: the set with the add-on. Where it samples under 1000 draws, its
# add-on parts are scaled onto the older counts; ordinary battles, which it lacks, take those of emergency battles.
BLACKFLOW_ADDON_WEIGHTS = {
    "pool_scrap_3": scrap_weights(
        M_01=252, M_02=265, M_03=260, M_04=61, M_05=126, M_06=59, M_07=65, M_08=28, M_09=29, M_10=29, M_11=10,
        M_13=80, M_14=40, M_15=123,
    ),
    "pool_scrap_6": scrap_weights(
        M_01=143, M_02=191, M_03=154, M_04=22, M_05=43, M_06=40, M_07=47, M_08=22, M_09=55, M_10=36, M_11=2, M_12=7,
        M_13=30, M_14=9, M_15=89, M_16=7, P_01=127, P_02=103, P_03=95, P_04=31, P_05=21, P_06=28, P_07=21, P_08=21,
        P_09=83,
    ),
    "pool_scrap_7": _with_addon("pool_scrap_7", G_16=344, G_18=200),
    "pool_scrap_8": _with_addon("pool_scrap_8", M_15=187),
    "pool_scrap_9": _with_addon("pool_scrap_9", G_13=285, G_15=214),
    "pool_scrap_18": BLACKFLOW_BASE_WEIGHTS["pool_scrap_18"],
    "first_step": _with_addon("first_step", M_13=172, M_14=80, M_15=332),
    "battle": _with_addon("battle", G_13=417, M_13=15, M_15=618, P_09=201),
    "battle_elite": _with_addon(
        "battle_elite", G_13=407, M_13=15, M_14=30, M_15=603, M_16=15, P_07=30, P_08=15, P_09=196,
    ),
    "battle_boss": BLACKFLOW_BASE_WEIGHTS["battle_boss"],
    "final": _with_addon("final", M_13=7),
    "evacuate": _with_addon("evacuate", M_13=42, M_14=13, M_16=18),
    "informant": _with_addon("informant", M_13=711, M_14=155, M_16=207),
    "MOVE": _with_addon("MOVE", M_14=28, M_15=28),
    "PASSIVE": _with_addon("PASSIVE", P_09=27),
    "GOODS": _with_addon("GOODS", G_13=23, G_14=23, G_15=11, G_16=23, G_19=45),
    # 被歌颂的影子 was seen without parts of the add-on.
    "dance_goods": BLACKFLOW_BASE_WEIGHTS["dance_goods"],
    "dance_move": BLACKFLOW_BASE_WEIGHTS["dance_move"],
    "duel_left": scrap_weights(
        G_01=101, G_02=38, G_03=29, G_04=32, G_05=102, G_06=46, G_07=36, G_13=47, G_14=24, G_15=91, G_17=24, G_19=38,
        M_01=104, M_02=98, M_03=40, M_04=21, M_05=23, M_06=24, M_07=23, M_08=12, M_09=16, M_10=10, M_15=50, P_01=37,
        P_02=22, P_03=17, P_07=17, P_08=12,
    ),
    "duel_middle": scrap_weights(
        G_03=169, G_04=197, G_05=44, G_06=110, G_09=42, G_10=54, G_16=53, G_17=127, G_18=59, M_07=31, M_08=99, M_09=81,
        M_10=98, M_11=5, M_12=3, M_13=61, M_14=25, M_16=6,
    ),
}
# A part of the add-on; a run which has it draws by the second set.
ADDON_PART = "rogue_6_scrap_M_13"
# Kinds of parts which events draw from.
PART_KINDS = ("MOVE", "PASSIVE", "GOODS")
# observed, lubiao.wiki: 3070 of 9107 ordinary wins of floor I offered a part; every harder battle does.
BATTLE_PART_PERCENT = 34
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


def draw_weights(draw, start=None):
    """{part: count} of one draw for a run which began at `start`; without it, with the add-on."""
    if start is None or scrap_enrolled(ADDON_PART, start):
        return BLACKFLOW_ADDON_WEIGHTS[draw]
    return {part: count for part, count in BLACKFLOW_BASE_WEIGHTS[draw].items() if scrap_enrolled(part, start)}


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
    if certain or rng.randrange(100) < BATTLE_PART_PERCENT:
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
