from collections import Counter
from math import ceil
import random

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier
from .opening_building import (
    building_error,
    inventory_count,
    opening_building_available,
    pay_room_cost,
)
from .opening_drops import grant_battle_item
from .opening_mission import refresh_opening_missions


ORDER_SEQUENCE = "trading_order_sequence"
# 龙门商法, PRTS revid 448466: 2/3/4 赤金 -> 1000/1500/2000 龙门币 in 2:24:00/3:30:00/4:36:00.
GOLD_TIMES = (8640, 12600, 16560)
# 推断 from PRTS 罗德岛基建/贸易站 revid 448466: order mix by level, server-side with no official notice.
GOLD_WEIGHTS = ((100, 0, 0), (60, 40, 0), (30, 50, 20))
# 开采协力 at level 3, PRTS revid 448466: 2 源石碎片 -> 20 合成玉 in 2:00:00.
DIAMOND_TIME = 7200
ORDER_TERMS = {
    **{duration: ("O_GOLD", "3003", count, "4001", "GOLD", 500 * count)
       for count, duration in enumerate(GOLD_TIMES, start=2)},
    DIAMOND_TIME: ("O_DIAMOND", "3141", 2, "4003", "DIAMOND_SHD", 20),
}
NO_ORDER = {"order": -1, "processPoint": -1, "maxPoint": -1, "speed": 1}


def new_trading_order(player_data, strategy, stock, level, timestamp, previous_id):
    extra = player_data.extra_save.save_obj
    last_order = max(
        extra.get(ORDER_SEQUENCE, 0),
        previous_id,
        max((order["instId"] for order in stock), default=0),
    )
    order_id = max(timestamp, last_order + 1)
    extra[ORDER_SEQUENCE] = order_id
    duration = (
        DIAMOND_TIME if strategy == "O_DIAMOND"
        else random.choices(GOLD_TIMES, weights=GOLD_WEIGHTS[level - 1])[0]
    )
    return {"order": order_id, "processPoint": duration, "maxPoint": duration, "speed": 1}


def complete_trading_order(order):
    kind, material, cost, reward_id, reward_type, reward = ORDER_TERMS[order["maxPoint"]]
    return {
        "instId": order["order"],
        "type": kind,
        "delivery": [{"id": material, "count": cost, "type": "MATERIAL"}],
        "gain": {"id": reward_id, "count": reward, "type": reward_type},
        "buff": [],
        "extraCost": False,
        "specGoldTag": {"activated": False, "from": None},
    }


def update_trading_room(player_data, slot, room, timestamp, bonus_points=0):
    config = const_json_loader[BUILDING_DATA]["tradingData"]
    level = slot["level"]
    phase = config["phases"][level - 1]
    stock = room["stock"].copy()
    saved_next = room["next"] if "next" in room else None
    previous_order = saved_next.copy() if saved_next is not None else None
    next_order = (previous_order or NO_ORDER).copy()
    limit = phase["orderLimit"] + room["buff"]["limit"]

    chars = player_data["building"]["chars"]
    staff = [str(char_id) for _, char_id in slot["charInstIds"] if char_id != -1]
    alert_staff = sum(chars[char_id]["ap"] > 0 for char_id in staff if char_id in chars)
    speed = phase["orderSpeed"] * (1 + config["basicSpeedBuff"] * alert_staff)
    speed *= base_multiplier(player_data)
    available = slot["state"] == 2 and bool(staff)
    last_update = room["lastUpdateTime"]
    timestamp = max(timestamp, last_update)

    valid_order = next_order["order"] >= 0 and next_order["maxPoint"] in ORDER_TERMS
    stock_size = len(stock)
    was_running = room["state"] == 1
    stopped_at = last_update if was_running and (not valid_order or stock_size >= limit) else None
    if valid_order:
        # The native countdown divides remaining points by the current speed.
        remaining = next_order["processPoint"]
        if was_running and stock_size < limit:
            remaining -= (timestamp - last_update) * next_order["speed"] + bonus_points
    else:
        # A legacy empty timer has no start time to recover.
        if available and stock_size < limit:
            next_order = new_trading_order(
                player_data, room["strategy"], stock, level, timestamp, next_order["order"]
            )
        else:
            next_order = NO_ORDER.copy()
        remaining = next_order["processPoint"]
    while next_order["order"] >= 0 and len(stock) < limit and remaining <= 0:
        stock.append(complete_trading_order(next_order))
        if not available or len(stock) >= limit:
            if was_running and valid_order and not bonus_points:
                remaining_seconds = remaining / previous_order["speed"]
                stopped_at = max(last_update, min(timestamp, ceil(timestamp + remaining_seconds)))
            next_order = NO_ORDER.copy()
            break
        next_order = new_trading_order(
            player_data, room["strategy"], stock, level, timestamp, next_order["order"]
        )
        remaining += next_order["maxPoint"]

    running = available and len(stock) < limit
    if next_order["order"] >= 0:
        next_order["processPoint"] = remaining
        next_order["speed"] = speed
    if stock_size != len(stock):
        room["stock"] = stock
    if next_order != previous_order:
        room["next"] = next_order
    if (room["state"] or running) and timestamp != last_update:
        room["lastUpdateTime"] = timestamp
    if room["state"] != running:
        room["state"] = int(running)
    if room["stockLimit"] != limit:
        room["stockLimit"] = limit
    speed_display = round((speed - 1) * 100) if running else -100
    if "display" not in room:
        room["display"] = {"base": speed_display, "buff": 0}
    elif room["display"]["base"] != speed_display:
        room["display"]["base"] = speed_display
    return stopped_at


def sync_trading_rooms(player_data, timestamp, slot_ids=None):
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "TRADING" not in rooms:
        return stopped
    slots = building["roomSlots"]
    for slot_id, room in rooms["TRADING"]:
        if slot_ids is None or slot_id in slot_ids:
            stopped_at = update_trading_room(player_data, slots[slot_id], room, timestamp)
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def get_trading_room(player_data, slot_id):
    if not opening_building_available(player_data):
        return None, None
    building = player_data["building"]
    slots = building["roomSlots"]
    rooms = building["rooms"]
    if slot_id in slots and "TRADING" in rooms and slot_id in rooms["TRADING"]:
        slot = slots[slot_id]
        if slot["roomId"] == "TRADING" and slot["state"] == 2:
            return slot, rooms["TRADING"][slot_id]
    return None, None


def trading_room_error():
    return building_error("Trading post is unavailable", "building_trading_room_unavailable")


def change_trading_strategy(player_data, slot_id, strategy, timestamp):
    slot, room = get_trading_room(player_data, slot_id)
    if room is None:
        return trading_room_error()
    config = const_json_loader[BUILDING_DATA]
    if strategy not in config["tradingOrderDesDict"] or (
        strategy != "O_GOLD" and slot["level"] < config["tradingStrategyUnlockLevel"]
    ):
        return building_error("Trading strategy is unavailable", "building_trading_strategy_unavailable")
    update_trading_room(player_data, slot, room, timestamp)
    if room["strategy"] != strategy:
        room["strategy"] = strategy
    return {}


def take_trading_order(player_data, order, events):
    inventory = player_data["inventory"]
    costs = Counter()
    for item in order["delivery"]:
        costs[item["id"]] += item["count"]
    if any(inventory_count(inventory, item_id) < count for item_id, count in costs.items()):
        return False
    if not grant_battle_item(player_data, order["gain"]):
        return False
    for item_id, count in costs.items():
        inventory[item_id] -= count
        events[f"DeliveryOrder:{item_id}"] += 1
    events["DeliveryOrder"] += 1
    return True


def finish_trading_order(player_data, slot_id, order_id, timestamp, *, deliver):
    slot, room = get_trading_room(player_data, slot_id)
    if room is None:
        return trading_room_error()
    update_trading_room(player_data, slot, room, timestamp)
    if room["next"]["order"] == order_id:
        return building_error("Order is not ready", "building_trading_order_pending")

    stock = room["stock"].copy()
    events = Counter()
    for index, order in enumerate(stock):
        if order["instId"] != order_id:
            continue
        if deliver and not take_trading_order(player_data, order, events):
            return building_error("Not enough goods for the order", "building_trading_goods_insufficient")
        del stock[index]
        room["stock"] = stock
        update_trading_room(player_data, slot, room, timestamp)
        if events:
            refresh_opening_missions(player_data, events)
        break
    return {}


def deliver_trading_orders(player_data, slot_ids, timestamp):
    delivered = {}
    events = Counter()
    for slot_id in dict.fromkeys(slot_ids):
        slot, room = get_trading_room(player_data, slot_id)
        if room is None:
            continue
        update_trading_room(player_data, slot, room, timestamp)
        pending = []
        gains = Counter()
        for order in room["stock"].copy():
            if not take_trading_order(player_data, order, events):
                pending.append(order)
                continue
            gain = order["gain"]
            gains[(gain["id"], gain["type"])] += gain["count"]
        if gains:
            room["stock"] = pending
            update_trading_room(player_data, slot, room, timestamp)
            delivered[slot_id] = [
                {"id": item_id, "type": item_type, "count": count}
                for (item_id, item_type), count in gains.items()
            ]
    if events:
        refresh_opening_missions(player_data, events)
    return {"delivered": delivered}


def accelerate_trading_order(player_data, slot_id, order_id, cost, timestamp):
    slot, room = get_trading_room(player_data, slot_id)
    if room is None:
        return trading_room_error()
    config = const_json_loader[BUILDING_DATA]
    control = player_data["building"]["roomSlots"][config["controlSlotId"]]
    if control["level"] < config["laborAssistUnlockLevel"]:
        return building_error("Drone acceleration is locked", "building_trading_accel_locked")
    update_trading_room(player_data, slot, room, timestamp)
    next_order = room["next"]
    if next_order["order"] != order_id:
        return {"result": 0}
    if room["state"] != 1 or cost <= 0:
        return building_error("Order cannot be accelerated", "building_trading_accel_unavailable")
    per_drone = config["tradingReduceTimeUnit"]
    unit = config["tradingLaborCostUnit"]
    remaining = next_order["processPoint"]
    drones = min(cost, ceil(remaining / per_drone) * unit)
    error = pay_room_cost(player_data, (), drones, timestamp)
    if error:
        return error
    update_trading_room(player_data, slot, room, timestamp, min(remaining, drones / unit * per_drone))
    return {"result": 0}
