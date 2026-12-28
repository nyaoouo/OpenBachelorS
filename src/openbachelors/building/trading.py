from collections import Counter
from math import ceil
import json
import logging
import random
from dataclasses import replace

from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from .assistant_report import record_delivery
from .efficiency import base_multiplier
from .buffs.base import base_skill_context, morale_display, room_result
from .buffs.trading import VIOLATED_BELOW
from .rooms import (
    building_error,
    inventory_count,
    building_available,
    pay_room_cost,
)
from ..quest.drops import grant_battle_item
from ..mission.missions import refresh_opening_missions


logger = logging.getLogger(__name__)

ORDER_SEQUENCE = "trading_order_sequence"
PENDING = "opening_trading_pending"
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
# PRTS 罗德岛基建/贸易站 revid 448466 TRD L132, L138: (赤金, 龙门币, seconds, skill-proof) of the special orders.
SPECIAL_ORDERS = {"trade_ord_pepe": (0, 1000, 16200, True), "trade_ord_closure": (2, 1200, 8640, False)}
NO_ORDER = {"order": -1, "processPoint": -1, "maxPoint": -1, "speed": 1}
NO_TAG = {"activated": False, "from": None}
LOGGED_TOKENS = set()


def order_result(kind, material, cost, reward_id, reward_type, reward, violated=False, tag=NO_TAG):
    return {
        "type": kind,
        "delivery": [{"id": material, "count": cost, "type": "MATERIAL"}],
        "gain": {"id": reward_id, "count": reward, "type": reward_type},
        "buff": [],
        "isViolated": violated,
        "specGoldTag": dict(tag),
    }


def read_order_tokens(tokens):
    """Reads F5's order tokens; a malformed token or an unknown family is ignored and logged once."""
    read = {"special": [], "gold": None, "violate": False, "violate+": 0, "long+": 0, "weights": None}
    for token in tokens:
        kind, _, rest = token.partition(":")
        try:
            if kind == "special":
                family, char_id = rest.split(":", 1)
                if family not in SPECIAL_ORDERS or not char_id:
                    raise ValueError(token)
                read["special"].append((family, char_id))
            elif kind == "gold":
                read["gold"] = read["gold"] if read["gold"] is not None else int(rest)
            elif kind == "violate" and not rest:
                read["violate"] = True
            elif kind in ("violate+", "long+"):
                read[kind] = max(read[kind], int(rest))
            elif kind == "weights":
                row = tuple(float(weight) for weight in rest.split("/"))
                if len(row) != 3 or min(row) < 0 or sum(row) <= 0:
                    raise ValueError(token)
                if read["weights"] is None or row[2] > read["weights"][2]:
                    read["weights"] = row
            else:
                raise ValueError(token)
        except ValueError:
            if token not in LOGGED_TOKENS:
                LOGGED_TOKENS.add(token)
                logger.warning("Ignoring the trading order token %r", token)
    return read


def compose_trading_order(strategy, level, tokens):
    """F5's composition: the order without its instId, its duration in points, and whether skills leave it alone."""
    if strategy == "O_DIAMOND":
        return order_result(*ORDER_TERMS[DIAMOND_TIME]), DIAMOND_TIME, False
    read = read_order_tokens(tokens)
    weights = GOLD_WEIGHTS[level - 1]
    if level == len(GOLD_WEIGHTS) and read["weights"] is not None:
        weights = read["weights"]
    count = random.choices((2, 3, 4), weights=weights)[0]
    duration = GOLD_TIMES[count - 2]
    for family, (gold, lmd, seconds, fixed) in SPECIAL_ORDERS.items():
        for held, char_id in read["special"]:
            if held == family:
                tag = {"activated": True, "from": char_id}
                return order_result("O_GOLD", "3003", gold, "4001", "GOLD", lmd, tag=tag), seconds, fixed
    violated = False
    if read["gold"] is not None:
        count = read["gold"]
        reward = 500 * count
    else:
        violated = read["violate"] and count < VIOLATED_BELOW
        if violated:
            count += read["violate+"]
        reward = 500 * count + (read["long+"] if not violated and count >= VIOLATED_BELOW else 0)
    return order_result("O_GOLD", "3003", count, "4001", "GOLD", reward, violated), duration, False


def pending_entry(extra, slot_id, order_id):
    """The stored composition of the slot's current order, or None for an order started before it was stored."""
    held = extra.get(PENDING)
    entry = held.get(slot_id) if isinstance(held, dict) else None
    if isinstance(entry, dict) and entry.get("order") == order_id and isinstance(entry.get("result"), dict):
        return entry
    return None


def new_trading_order(player_data, strategy, stock, level, timestamp, previous_id, slot_id, tokens=()):
    extra = player_data.extra_save.save_obj
    last_order = max(
        extra.get(ORDER_SEQUENCE, 0),
        previous_id,
        max((order["instId"] for order in stock), default=0),
    )
    order_id = max(timestamp, last_order + 1)
    extra[ORDER_SEQUENCE] = order_id
    result, duration, fixed = compose_trading_order(strategy, level, tokens)
    extra.setdefault(PENDING, {})[slot_id] = {"order": order_id, "fixed": fixed, "result": result}
    return {"order": order_id, "processPoint": duration, "maxPoint": duration, "speed": 1}


def complete_trading_order(player_data, slot_id, order):
    entry = pending_entry(player_data.extra_save.save_obj, slot_id, order["order"])
    if entry is not None:
        result = json.loads(json.dumps(entry["result"]))
    else:
        result = order_result(*ORDER_TERMS[order["maxPoint"]])
    return {"instId": order["order"], **result}


def update_trading_room(player_data, slot, room, timestamp, bonus_points=0, *, slot_id):
    config = const_json_loader[BUILDING_DATA]
    trading = config["tradingData"]
    level = slot["level"]
    phase = trading["phases"][level - 1]
    stock = room["stock"].copy()
    saved_next = room["next"] if "next" in room else None
    previous_order = saved_next.copy() if saved_next is not None else None
    next_order = (previous_order or NO_ORDER).copy()
    last_update = room["lastUpdateTime"]
    timestamp = max(timestamp, last_update)

    extra = player_data.extra_save.save_obj
    ctx = base_skill_context(player_data, timestamp)
    multiplier = base_multiplier(player_data)
    chars = player_data["building"]["chars"]
    staff = [str(char_id) for _, char_id in slot["charInstIds"] if char_id != -1]
    awake = sum(chars[char_id]["ap"] > config["tiredApThreshold"] for char_id in staff if char_id in chars)
    speeds = {}

    def speed_at(count):
        if count not in speeds:
            bonus = round(trading["basicSpeedBuff"] * awake + room_result(ctx, slot_id, stock=count).speed, 6)
            if bonus <= -phase["orderSpeed"]:
                bonus = 0
            speeds[count] = (phase["orderSpeed"] + bonus) * multiplier
        return speeds[count]

    fixed_speed = phase["orderSpeed"] * multiplier

    def order_speed(order_id, count):
        entry = pending_entry(extra, slot_id, order_id)
        return fixed_speed if entry is not None and entry.get("fixed") is True else speed_at(count)

    def start_order(previous_id, started=timestamp):
        # 〔本地近似〕 an order is composed at the moment its timer starts, which is the arrival of the one before it.
        tokens = room_result(replace(ctx, timestamp=started), slot_id, stock=len(stock)).orders
        return new_trading_order(player_data, room["strategy"], stock, level, timestamp, previous_id, slot_id, tokens)

    limit = max(1, phase["orderLimit"] + room_result(ctx, slot_id, stock=len(stock)).limit)
    available = slot["state"] == 2 and bool(staff)

    valid_order = next_order["order"] >= 0 and (
        next_order["maxPoint"] in ORDER_TERMS or pending_entry(extra, slot_id, next_order["order"]) is not None
    )
    stock_size = len(stock)
    leg_speed = next_order["speed"] if valid_order else speed_at(stock_size)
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
            next_order = start_order(next_order["order"])
        else:
            next_order = NO_ORDER.copy()
        remaining = next_order["processPoint"]
    while next_order["order"] >= 0 and len(stock) < limit and remaining <= 0:
        stock.append(complete_trading_order(player_data, slot_id, next_order))
        if not available or len(stock) >= limit:
            if was_running and valid_order and not bonus_points:
                remaining_seconds = remaining / leg_speed
                stopped_at = max(last_update, min(timestamp, ceil(timestamp + remaining_seconds)))
            next_order = NO_ORDER.copy()
            break
        # The points left over after the arrival keep their time, now at the speed of the new stock.
        arrival = timestamp if leg_speed <= 0 else max(last_update, ceil(timestamp + remaining / leg_speed))
        next_order = start_order(next_order["order"], arrival)
        arrival_speed = order_speed(next_order["order"], len(stock))
        if leg_speed > 0:
            remaining *= arrival_speed / leg_speed
        leg_speed = arrival_speed
        remaining += next_order["maxPoint"]

    running = available and len(stock) < limit
    speed = speed_at(len(stock))
    if next_order["order"] >= 0:
        next_order["processPoint"] = remaining
        next_order["speed"] = order_speed(next_order["order"], len(stock))
    held = extra.get(PENDING)
    if isinstance(held, dict) and slot_id in held and (
        next_order["order"] < 0 or held[slot_id].get("order") != next_order["order"]
    ):
        del held[slot_id]
        if not held:
            del extra[PENDING]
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
    buff_speed = round(speed - phase["orderSpeed"], 6)
    if room["buff"]["speed"] != buff_speed:
        room["buff"]["speed"] = buff_speed
    if room["buff"]["limit"] != limit - phase["orderLimit"]:
        room["buff"]["limit"] = limit - phase["orderLimit"]
    if slot_id in ctx.rooms:
        display = morale_display(ctx, slot_id, running=running, multiplier=multiplier)
    else:
        display = {"base": -config["rooms"]["TRADING"]["phases"][level - 1]["manpowerCost"], "buff": 0}
    if "display" not in room:
        room["display"] = display
    elif room["display"]["base"] != display["base"] or room["display"]["buff"] != display["buff"]:
        room["display"] = display
    return stopped_at


def prune_pending_orders(player_data):
    """Drops stored compositions of slots that no longer hold a trading post."""
    extra = player_data.extra_save.save_obj
    held = extra.get(PENDING)
    if not isinstance(held, dict):
        return
    rooms = player_data["building"]["rooms"]
    posts = rooms["TRADING"] if "TRADING" in rooms else ()
    for slot_id in [slot_id for slot_id in held if slot_id not in posts]:
        del held[slot_id]
    if not held:
        del extra[PENDING]


def sync_trading_rooms(player_data, timestamp, slot_ids=None):
    prune_pending_orders(player_data)
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "TRADING" not in rooms:
        return stopped
    slots = building["roomSlots"]
    for slot_id, room in rooms["TRADING"]:
        if slot_ids is None or slot_id in slot_ids:
            stopped_at = update_trading_room(player_data, slots[slot_id], room, timestamp, slot_id=slot_id)
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def get_trading_room(player_data, slot_id):
    if not building_available(player_data):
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
    update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    if room["strategy"] != strategy:
        room["strategy"] = strategy
    return {}


def take_trading_order(player_data, order, events, timestamp):
    inventory = player_data["inventory"]
    costs = Counter()
    for item in order["delivery"]:
        costs[item["id"]] += item["count"]
    if any(inventory_count(inventory, item_id) < count for item_id, count in costs.items()):
        return False
    if not grant_battle_item(player_data, order["gain"]):
        return False
    for item_id, count in costs.items():
        if count > 0:  # 佩佩's order delivers no 赤金 but still counts as a 赤金 order for the missions
            inventory[item_id] -= count
        events[f"DeliveryOrder:{item_id}"] += 1
    events["DeliveryOrder"] += 1
    record_delivery(player_data, timestamp, order["gain"])
    return True


def finish_trading_order(player_data, slot_id, order_id, timestamp, *, deliver):
    slot, room = get_trading_room(player_data, slot_id)
    if room is None:
        return trading_room_error()
    update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
    if room["next"]["order"] == order_id:
        return building_error("Order is not ready", "building_trading_order_pending")

    stock = room["stock"].copy()
    events = Counter()
    for index, order in enumerate(stock):
        if order["instId"] != order_id:
            continue
        if deliver and not take_trading_order(player_data, order, events, timestamp):
            return building_error("Not enough goods for the order", "building_trading_goods_insufficient")
        del stock[index]
        room["stock"] = stock
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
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
        update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
        pending = []
        gains = Counter()
        for order in room["stock"].copy():
            if not take_trading_order(player_data, order, events, timestamp):
                pending.append(order)
                continue
            gain = order["gain"]
            gains[(gain["id"], gain["type"])] += gain["count"]
        if gains:
            room["stock"] = pending
            update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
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
    update_trading_room(player_data, slot, room, timestamp, slot_id=slot_id)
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
    update_trading_room(
        player_data, slot, room, timestamp, min(remaining, drones / unit * per_drone), slot_id=slot_id
    )
    return {"result": 0}
