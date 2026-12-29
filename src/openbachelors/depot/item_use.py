from collections import Counter
from random import choices

from ..util.const_json_loader import const_json_loader


VOUCHER_CATALOG = "data/depot_vouchers.json"
MATERIAL_VOUCHER_CATALOG = "data/depot_material_vouchers.json"
NEWCOMER_VOUCHER_DATA = "data/depot_newcomer_random_vouchers.json"


class ItemUseError(ValueError):
    pass


def depot_voucher_definition(item_id):
    if not isinstance(item_id, str):
        return None
    catalog = const_json_loader[VOUCHER_CATALOG]
    return catalog[item_id].copy() if item_id in catalog else None


def is_fixed_material_voucher(voucher):
    return len(voucher["pool"]) == voucher["pickNum"] == 1


def is_weighted_material_voucher(voucher):
    """One pick from a pool whose rows all state a draw weight."""
    return voucher["pickNum"] == 1 and all("weight" in row for row in voucher["pool"])


def draw_material_voucher(player_data, item_id, voucher, count):
    """Draw after consuming stock, sharing a first reward across all instances of this voucher."""
    rewards = Counter()
    if first := voucher.get("firstReward"):
        opened = player_data.extra_save.save_obj.setdefault("opening_material_voucher_first_use", {})
        if item_id not in opened:
            rewards[first["id"], first["type"]] = first["count"]
            opened[item_id] = True
            count -= 1
    pool = voucher["pool"]
    for row in choices(pool, [row["weight"] for row in pool], k=count):
        rewards[row["itemId"], row["itemType"]] += row["itemNum"]
    return [{"id": key, "type": kind, "count": amount} for (key, kind), amount in rewards.items()]


def _require_positive_count(count):
    if type(count) is not int or count <= 0:
        raise ItemUseError("道具使用数量无效")


def consume_opening_consumable(player_data, item_id, inst_id, count, timestamp):
    _require_positive_count(count)
    if type(inst_id) is int:
        inst_id = str(inst_id)
    if not isinstance(inst_id, str) or not inst_id:
        raise ItemUseError("道具实例不存在")

    consumables = player_data["consumable"] if "consumable" in player_data else {}
    if not isinstance(item_id, str) or item_id not in consumables:
        raise ItemUseError("道具实例不存在")
    stock = consumables[item_id]
    if inst_id not in stock:
        raise ItemUseError("道具实例不存在")
    entry = stock[inst_id]
    if 0 < entry["ts"] <= timestamp or entry["count"] < count:
        raise ItemUseError("道具已到期或数量不足")

    entry["count"] -= count


def consume_opening_inventory_item(player_data, item_id, count):
    _require_positive_count(count)
    inventory = player_data["inventory"] if "inventory" in player_data else {}
    if not isinstance(item_id, str) or item_id not in inventory or inventory[item_id] < count:
        raise ItemUseError("道具数量不足")

    inventory[item_id] -= count
