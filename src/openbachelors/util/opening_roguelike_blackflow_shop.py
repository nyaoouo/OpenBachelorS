from copy import deepcopy
from random import Random

from .opening_roguelike import opening_roguelike_pending
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_blackflow_seeds import blackflow_shop_prices, identify_blackflow_seeds
from .opening_roguelike_shop_event import is_shop_event, shop_content


_BLACKFLOW_SCRAP_SHELVES = "blackflowScrapShelves"
# Local layout: two rows of three engine parts, with storage weather reducing the visible stock.
_DEFAULT_SLOTS = 6


def _shop_id(zone, node_id):
    return f"blackflow_scrap_{zone}_{node_id}"


def _generate_goods(seed, *, shop_id, size, generation):
    prices = blackflow_shop_prices()
    rng = Random(f"{seed}:{shop_id}:{generation}")
    items = rng.sample(sorted(prices), min(size, len(prices)))
    return [
        {
            "index": str(index), "itemId": item_id, "count": 1, "priceId": "rogue_6_gold",
            "priceCount": prices[item_id], "origCost": prices[item_id], "displayPriceChg": False,
        }
        for index, item_id in enumerate(items)
    ]


def blackflow_scrap_shop_event(run, *, zone, node_id, removed_slots=0, generation=0):
    shop_id = _shop_id(zone, node_id)
    stored = run.get(_BLACKFLOW_SCRAP_SHELVES, {}).get(shop_id)
    if stored is not None and not generation:
        goods = deepcopy(stored.copy())
    else:
        slots = len(stored) if stored is not None else max(0, _DEFAULT_SLOTS - removed_slots)
        foot_version = run.get(BLACKFLOW_RULES, {}).get("eventFootVersion")
        seed_shop = _shop_id(zone, "303") if foot_version in (3, 4) else shop_id
        goods = _generate_goods(run["map_seed"], shop_id=seed_shop, size=slots, generation=generation)
    shop = {
        "id": shop_id, "goods": goods, "_done": False,
        "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
    }
    return {"index": "e_3", "type": "BATTLE_SHOP", "content": {"battleShop": shop}}


def save_blackflow_scrap_shop(run, event, *, zone, node_id):
    shop_id = _shop_id(zone, node_id)
    if is_shop_event(event) and (shop := shop_content(event))["id"] == shop_id:
        run.setdefault(_BLACKFLOW_SCRAP_SHELVES, {})[shop_id] = deepcopy(shop["goods"].copy())


def identify_at_blackflow_scrap_shop(current, run, count, *, node_id, seq=None, record=None):
    player = current["player"]
    pending = opening_roguelike_pending(current, "SHOP")
    if pending is None or player["state"] != "PENDING":
        return
    if shop_content(pending)["id"] != _shop_id(player["cursor"]["zone"], node_id):
        return
    return identify_blackflow_seeds(current, run, count, node_id=node_id, secret_shop=True, seq=seq, record=record)
