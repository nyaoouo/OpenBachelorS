import random
from collections import Counter
from typing import NamedTuple

from ..const.filepath import BUILDING_DATA, ITEM_TABLE
from .const_json_loader import const_json_loader
from .opening_base_decor import opening_furniture_use
from .opening_base_skills import base_skill_context
from .opening_base_skills_workshop import MORALE, craft_effects
from .opening_building import building_error, opening_building_available
from .opening_drops import grant_battle_item
from .opening_guide import opening_items
from .opening_workforce import MAX_MORALE


# Whose failed crafts the room's statistic.noAddition counts.
MISS_OWNER = "opening_workshop_miss_owner"
RATE_TYPES = ("all", "W_EVOLVE", "W_BUILDING", "W_ASC", "W_SKILL")


class WorkshopState(NamedTuple):
    slot_id: str
    worker_id: str | None
    effects: tuple
    buff: dict  # the client's fields of rooms.WORKSHOP[slot].buff


def _workshop_buff(effects):
    """The client's buff fields for a worker's effects; rates carry 1 + bonus."""
    rate = dict.fromkeys(RATE_TYPES, 0)
    frate, ap_rate, gold_free = {}, {}, {}
    buff = {
        "cost": {"type": "", "limit": 0, "reduction": 0},
        "costRe": {"type": "", "from": 0, "change": 0},
        "costForce": {"type": "", "cost": 0},
        "costDevide": {"type": "", "limit": 0, "denominator": 1},
        "costFormula": None,
    }
    for effect in effects:
        for buff_type, percent in effect.rate:
            rate[buff_type] = rate.get(buff_type, 0) + percent
        for formula_id, percent in effect.frate:
            frate[formula_id] = frate.get(formula_id, 0) + percent
        for cost, percent in effect.ap_rate:
            ap_rate[str(cost)] = ap_rate.get(str(cost), 0) + percent
        gold_free.update(dict.fromkeys(effect.gold_free, 1))
        if effect.cost is not None:
            field, value = effect.cost
            buff[field] = value
    buff["rate"] = {buff_type: 1 + percent / 100 for buff_type, percent in rate.items()}
    buff["frate"] = [{"fid": formula_id, "rate": 1 + percent / 100} for formula_id, percent in frate.items()]
    buff["apRate"] = {"all": {cost: 1 + percent / 100 for cost, percent in ap_rate.items()}} if ap_rate else {}
    buff["goldFree"] = gold_free
    return buff


def workshop_craft_cost(buff, formula_id, formula):
    """The morale of one craft in ap units, by the client's order of the cost fields."""
    cost = formula["apCost"]
    types = ("all", formula["buffType"])
    force = buff["costForce"]
    if force["type"] in types:
        return force["cost"]
    divide = buff["costDevide"]
    if divide["type"] in types and cost >= divide["limit"] and divide["denominator"]:
        return cost // divide["denominator"]
    change = 0
    if buff["cost"]["type"]:
        if buff["cost"]["type"] in types and cost >= buff["cost"]["limit"]:
            change = buff["cost"]["reduction"]
    elif buff["costRe"]["type"]:
        if buff["costRe"]["type"] in types and cost == buff["costRe"]["from"]:
            change = buff["costRe"]["change"]
    elif buff["costFormula"] and formula_id in buff["costFormula"]["formulaIds"]:
        change = buff["costFormula"]["reduction"]
    return max(0, cost + change)


def workshop_byproduct_chance(buff, formula_id, formula):
    rate = buff["rate"]
    bonus = rate.get("all", 1) - 1 + rate.get(formula["buffType"], 1) - 1
    bonus += sum(entry["rate"] - 1 for entry in buff["frate"] if entry["fid"] == formula_id)
    bonus += buff["apRate"].get("all", {}).get(str(formula["apCost"]), 1) - 1
    return min(1, formula["extraOutcomeRate"] * (1 + round(bonus, 6)))


def workshop_gold_cost(buff, formula):
    return 0 if buff["goldFree"].get(formula["buffType"]) else formula["goldCost"]


def _store_buff(record, buff):
    stored = record["buff"]
    current = stored.copy()
    for key, value in buff.items():
        old = current.get(key)
        if old == value:
            continue
        # Both this record and the client merge a dict, so each key that goes away is deleted by name.
        if isinstance(old, dict) and isinstance(value, dict):
            for gone in old.keys() - value.keys():
                del stored[key][gone]
        stored[key] = value


def _store_points(player_data, guarantee, points):
    bonus = player_data["building"]["status"]["workshop"]["bonus"]
    value = [points, guarantee.points]
    if bonus.copy().get(guarantee.bonus_id) != value:
        bonus[guarantee.bonus_id] = value


def _points(player_data, guarantee):
    stored = player_data["building"]["status"]["workshop"]["bonus"].copy()
    return stored[guarantee.bonus_id][0] if guarantee.bonus_id in stored else 0


def refresh_opening_workshop(player_data, slot_id, timestamp):
    """Writes what the client shows for a built workshop and returns the state its crafts use."""
    building = player_data["building"]
    worker_id = next((str(i) for i in building["roomSlots"][slot_id]["charInstIds"].copy() if i != -1), None)
    effects = ()
    if worker_id is not None:
        effects = craft_effects(base_skill_context(player_data, timestamp), slot_id)
    state = WorkshopState(slot_id, worker_id, effects, _workshop_buff(effects))
    record = building["rooms"]["WORKSHOP"][slot_id]
    _store_buff(record, state.buff)
    extra = player_data.extra_save.save_obj
    if worker_id is not None and extra.get(MISS_OWNER, worker_id) != worker_id:
        record["statistic"]["noAddition"] = 0
        del extra[MISS_OWNER]
    for effect in effects:
        if effect.guarantee is not None:
            _store_points(player_data, effect.guarantee, _points(player_data, effect.guarantee))
    return state


def sync_opening_workshop(player_data, timestamp):
    if not player_data.is_opening or not opening_building_available(player_data):
        return
    for slot_id, slot in opening_items(player_data["building"]["roomSlots"]):
        if "roomId" in slot and slot["roomId"] == "WORKSHOP" and slot["state"] == 2:
            refresh_opening_workshop(player_data, slot_id, timestamp)


def run_opening_workshop_crafts(player_data, state, formula_id, formula, times):
    """Spends the worker's morale craft by craft; returns the byproducts and the recovered ap."""
    worker_id = state.worker_id
    troop = player_data["troop"]["chars"]
    if worker_id is None or worker_id not in player_data["building"]["chars"]:
        return [], 0
    worker = player_data["building"]["chars"][worker_id]
    group = formula["extraOutcomeGroup"].copy()
    possible = worker_id in troop and bool(group) and bool(formula["extraOutcomeRate"])
    cost = workshop_craft_cost(state.buff, formula_id, formula)
    chance = workshop_byproduct_chance(state.buff, formula_id, formula)
    drop = None
    if formula["buffType"] == "W_EVOLVE":
        drop = next((effect.drop for effect in state.effects if effect.drop), None)
    guarantees = [effect.guarantee for effect in state.effects if effect.guarantee]
    points = {guarantee.bonus_id: _points(player_data, guarantee) for guarantee in guarantees}
    weights = [entry["weight"] for entry in group]
    counts = Counter()
    ap = worker["ap"]
    misses = 0
    for _ in range(times):
        # A craft she cannot pay for is still made, without a byproduct or a morale cost.
        if ap < cost:
            continue
        ap -= cost
        if not possible:
            continue
        ready = next((g for g in guarantees if points[g.bonus_id] >= g.points), None)
        if ready is not None:
            points[ready.bonus_id] -= ready.points
        if ready is not None or random.random() < chance:
            entry, = random.choices(group, weights)
            item_id = entry["itemId"]
            if drop is not None and const_json_loader[ITEM_TABLE]["items"][item_id]["rarity"] == drop[0]:
                item_id = drop[1]
            counts[item_id] += entry["itemCount"]
            continue
        misses += 1
        for guarantee in guarantees:
            if guarantee.lowest * MORALE <= cost <= guarantee.highest * MORALE:
                points[guarantee.bonus_id] += cost // MORALE

    for guarantee in guarantees:
        _store_points(player_data, guarantee, points[guarantee.bonus_id])
    recovered = 0
    pace = next((effect.recover_pace for effect in state.effects if effect.recover_pace), 0)
    if pace and misses:
        statistic = player_data["building"]["rooms"]["WORKSHOP"][state.slot_id]["statistic"]
        returns, carried = divmod(statistic["noAddition"] + misses, pace)
        recovered = min(MAX_MORALE - ap, returns * cost)
        ap += recovered
        statistic["noAddition"] = carried
        extra = player_data.extra_save.save_obj
        if carried:
            extra[MISS_OWNER] = worker_id
        else:
            extra.pop(MISS_OWNER, None)
    if ap != worker["ap"]:
        worker["ap"] = ap

    additional = [{"type": "MATERIAL", "id": item_id, "count": count} for item_id, count in counts.items()]
    for item in additional:
        grant_battle_item(player_data, item)
    return additional, recovered


def decompose_opening_furniture(player_data, item_id, times):
    building = player_data["building"]
    if not opening_building_available(player_data) or not any(
        slot["roomId"] == "WORKSHOP" and slot["state"] == 2
        for _, slot in building["roomSlots"]
    ):
        return building_error("Workshop is unavailable", "building_workshop_unavailable")
    furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    if times <= 0 or item_id not in furniture or not furniture[item_id]["canBeDestroy"]:
        return building_error("Furniture cannot be dismantled", "building_furniture_not_decomposable")
    definition = furniture[item_id]
    product_id, count = definition["processedProductId"], definition["processedProductCount"]
    if not product_id or count <= 0:
        return building_error("Furniture cannot be dismantled", "building_furniture_not_decomposable")
    owned = building["furniture"]
    placed = opening_furniture_use(building)[item_id]
    if item_id not in owned or owned[item_id]["count"] - placed < times:
        return building_error("Not enough idle furniture", "building_furniture_insufficient")
    owned[item_id]["count"] -= times
    owned[item_id]["inUse"] = placed
    product = {"type": "MATERIAL", "id": product_id, "count": count * times}
    grant_battle_item(player_data, product)
    return {"results": product}
