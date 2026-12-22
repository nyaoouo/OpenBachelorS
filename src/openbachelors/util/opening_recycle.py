import random
from collections import Counter
from math import ceil

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier
from .opening_base_skills import base_skill_context, morale_display, room_result
from .opening_building import building_error, inventory_count, opening_building_available
from .opening_building_medals import record_opening_recycle_medals
from .opening_drops import grant_battle_item


EXTRA_POOL_POINTS = "opening_recycle_extra_points"
EXTRA_BOOST_WORK = "opening_recycle_boost_work"


def recycle_wait(points, speed, boost_time, boost_speed):
    boosted = min(boost_time, points / (speed + boost_speed))
    remaining = max(0, points - boosted * (speed + boost_speed))
    return ceil(boosted + remaining / speed)


def recycle_boost_work(extra, slot_id, seconds):
    if not seconds:
        return 0
    return extra.get(EXTRA_BOOST_WORK, {}).get(slot_id, seconds)


def save_recycle_boost_work(extra, slot_id, work, multiplier):
    # The client countdown uses whole real seconds, while materials grant base-time work.
    seconds = ceil(work / multiplier)
    if work != seconds:
        extra.setdefault(EXTRA_BOOST_WORK, {})[slot_id] = work
    elif work_by_slot := extra.get(EXTRA_BOOST_WORK):
        work_by_slot.pop(slot_id, None)
        if not work_by_slot:
            del extra[EXTRA_BOOST_WORK]
    return seconds


def recycle_pool(config, timestamp):
    pools = config["recycleRoomOutputPoolDatas"]
    return next(
        (
            pool for _, pool in pools
            if pool["itemPoolStartTime"] <= timestamp <= pool["itemPoolEndTime"]
        ),
        next(iter(pools))[1],
    )


def draw_recycle_product(extra, config, pool):
    pool_id = pool["itemPoolId"]
    points = extra.get(EXTRA_POOL_POINTS, 0)
    threshold = pool["extraPoolRequirement"]
    extra_draw = points >= threshold and bool(pool["extraPoolId"])
    if extra_draw:
        pool_id = pool["extraPoolId"]
        points -= threshold
    candidates = config["recycleRoomOutputPoolContentDatas"][pool_id]["items"].copy()
    item = random.choices(candidates, weights=[entry["weight"] for entry in candidates])[0]
    extra[EXTRA_POOL_POINTS] = points + item["extraPoolValueChange"]
    return {"id": item["itemId"], "type": "MATERIAL", "count": item["count"]}


def update_recycle_room(player_data, slot, room, timestamp, *, slot_id, previous_multiplier=None):
    config = const_json_loader[BUILDING_DATA]
    constants = config["recycleRoomConsts"]
    points = constants["recycleTimeRequirement"]
    phase = config["recycleData"]["phases"][slot["level"] - 1]
    capacity = constants["recycleBaseCapacity"] + phase["recycleCapacity"]
    last_update = room["lastUpdateTime"]
    timestamp = max(timestamp, last_update)
    products = room["productList"].copy()
    processed = room["curPoint"]
    extra = player_data.extra_save.save_obj
    boost_work = recycle_boost_work(extra, slot_id, room["boostRemainTime"])
    multiplier = base_multiplier(player_data)
    if previous_multiplier is None:
        previous_multiplier = multiplier
    active = slot["state"] == 2
    pool = recycle_pool(config, timestamp)
    stopped_at = last_update if room["state"] == 1 and len(products) >= capacity else None
    if room["state"] == 1 and len(products) < capacity and timestamp > last_update:
        previous_boost_speed = room["buff"]["boostSpeed"]
        previous_speed = room["speed"] - previous_boost_speed
        boost_time = boost_work / previous_multiplier
        free = capacity - len(products)
        until_full = recycle_wait(
            free * points - processed, previous_speed, boost_time, previous_boost_speed
        )
        elapsed = min(timestamp - last_update, until_full)
        boosted = min(elapsed, boost_time)
        boost_work = max(0, boost_work - elapsed * previous_multiplier)
        processed = round(processed + elapsed * previous_speed + boosted * previous_boost_speed, 6)
        produced = min(int(processed // points), free)
        for _ in range(produced):
            products.append(draw_recycle_product(extra, config, pool))
        processed = 0 if len(products) == capacity else processed - produced * points
        if len(products) == capacity:
            stopped_at = last_update + until_full

    running = active and len(products) < capacity
    chars = player_data["building"]["chars"]
    staff_bonus = config["recycleData"]["basicSpeedBuff"] * sum(
        str(char_id) in chars and chars[str(char_id)]["ap"] > config["tiredApThreshold"]
        for _, char_id in slot["charInstIds"] if char_id != -1
    )
    ctx = base_skill_context(player_data, timestamp)
    speed = round(phase["recycleSpeed"] + staff_bonus + room_result(ctx, slot_id).speed, 6) * multiplier
    boost_speed = constants["recycleBoostSpeed"] * multiplier if boost_work > 0 else 0
    changes = {
        "state": int(running),
        "lastUpdateTime": timestamp,
        "completeWorkTime": (
            timestamp + recycle_wait(points - processed, speed, boost_work / multiplier, boost_speed)
            if running else -1
        ),
        "productList": products,
        "capacity": capacity,
        "curPoint": processed,
        "boostRemainTime": save_recycle_boost_work(extra, slot_id, boost_work, multiplier),
        "speed": speed + boost_speed,
        "poolId": pool["itemPoolId"],
        "buff": {"speed": 0, "boostSpeed": boost_speed},
    }
    if active:
        changes["display"] = morale_display(ctx, slot_id, running=running, multiplier=multiplier)
    for key, value in changes.items():
        old = room[key]
        if (old.copy() if isinstance(value, (dict, list)) else old) != value:
            room[key] = value
    return stopped_at


def sync_recycle_rooms(player_data, timestamp, slot_ids=None, *, previous_multiplier=None):
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "RECYCLE" not in rooms:
        return stopped
    slots = building["roomSlots"]
    for slot_id, room in rooms["RECYCLE"]:
        if slot_ids is None or slot_id in slot_ids:
            stopped_at = update_recycle_room(
                player_data, slots[slot_id], room, timestamp,
                slot_id=slot_id, previous_multiplier=previous_multiplier,
            )
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def get_recycle_room(player_data, slot_id):
    building = player_data["building"]
    rooms = building["rooms"]
    slots = building["roomSlots"]
    if (
        not opening_building_available(player_data)
        or "RECYCLE" not in rooms
        or slot_id not in rooms["RECYCLE"]
        or slots[slot_id]["state"] != 2
    ):
        return None, None
    return slots[slot_id], rooms["RECYCLE"][slot_id]


def settle_recycle_rooms(player_data, slot_ids, timestamp):
    if not opening_building_available(player_data):
        return building_error("The base is locked", "building_locked")
    rewards = []
    for slot_id in dict.fromkeys(slot_ids):
        slot, room = get_recycle_room(player_data, slot_id)
        if room is None:
            continue
        update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
        products = room["productList"].copy()
        if products:
            for item in products:
                grant_battle_item(player_data, item)
            rewards.extend(products)
            room["productList"] = []
            update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    if rewards:
        record_opening_recycle_medals(player_data, len(rewards), timestamp)
    return {"rewards": rewards}


def boost_recycle_room(player_data, slot_id, cost_items, timestamp):
    slot, room = get_recycle_room(player_data, slot_id)
    if room is None:
        return building_error("Recycle room is unavailable", "building_room_unavailable")
    config = const_json_loader[BUILDING_DATA]
    constants = config["recycleRoomConsts"]
    if slot["level"] < constants["recycleSpeedUpUnlockLevel"]:
        return building_error("Recycle boost is locked", "building_recycle_boost_locked")
    costs = Counter()
    inputs = config["recycleRoomInputItemDatas"]
    for item in cost_items:
        if item["id"] not in inputs or item["count"] <= 0:
            return building_error("Invalid recycle material", "building_recycle_material_invalid")
        costs[item["id"]] += item["count"]
    if not costs:
        return {}
    inventory = player_data["inventory"]
    if any(inventory_count(inventory, item_id) < count for item_id, count in costs.items()):
        return building_error("Not enough materials", "building_recycle_material_insufficient")
    update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    extra = player_data.extra_save.save_obj
    durations = {item_id: inputs[item_id]["addedTime"] for item_id in costs}
    work = recycle_boost_work(extra, slot_id, room["boostRemainTime"])
    new_work = work + sum(costs[key] * value for key, value in durations.items())
    # The last material can cross the display limit, but no further one can be added.
    if (
        new_work - max(durations.values()) >= constants["recycleBoostLimit"]
        or new_work > constants["recycleBoostLimitProtect"]
    ):
        return building_error("Recycle boost is full", "building_recycle_boost_full")
    for item_id, count in costs.items():
        inventory[item_id] -= count
    room["boostRemainTime"] = save_recycle_boost_work(extra, slot_id, new_work, base_multiplier(player_data))
    update_recycle_room(player_data, slot, room, timestamp, slot_id=slot_id)
    return {}
