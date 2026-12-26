from copy import deepcopy
from random import Random

from ...run_economy import economy
from ..game import roguelike_pending
from .scrap import scrap_enrolled
from .seeds import shop_prices, identify_seeds
from .shop_battle import DESERTED_SHOP
from ..shop import is_shop_event, shop_content
from ....util.run_random import weighted_sample


_BLACKFLOW_SCRAP_SHELVES = "blackflowScrapShelves"


def bank_closed(shop):
    """Whether this shop id closes the bank for its pending transaction."""
    return "id" in shop and shop["id"].startswith(("blackflow_scrap_", DESERTED_SHOP))


def _shop_id(zone, node_id):
    return f"blackflow_scrap_{zone}_{node_id}"


def _generate_goods(seed, *, shop_id, size, generation, bought, start=None):
    prices = {item_id: price for item_id, price in shop_prices().items() if item_id not in bought}
    rng = Random(f"{seed}:{shop_id}:{generation}")
    weights = {
        key: count for key, count in economy("parts.shop_weights").items()
        if key in prices and (start is None or scrap_enrolled(key, start))
    }
    items = weighted_sample(rng, weights, size)
    return [
        {
            "index": str(index), "itemId": item_id, "count": 1, "priceId": "rogue_6_gold",
            "priceCount": prices[item_id], "origCost": prices[item_id], "displayPriceChg": False,
        }
        for index, item_id in enumerate(items)
    ]


def merchant_parts(seed, start):
    """(part, price) rows for a shelf of 诡意行商."""
    prices = shop_prices()
    weights = {
        key: count for key, count in economy("parts.merchant_weights").items()
        if key in prices and scrap_enrolled(key, start)
    }
    return [(key, prices[key]) for key in weighted_sample(Random(seed), weights, economy("shop.theme_slots"))]


def scrap_shop_event(run, *, zone, node_id, removed_slots=0, generation=0, bought=(), start=None):
    shop_id = _shop_id(zone, node_id)
    stored = run.get(_BLACKFLOW_SCRAP_SHELVES, {}).get(shop_id)
    if stored is not None and not generation:
        goods = deepcopy(stored.copy())
    else:
        slots = len(stored) if stored is not None else max(0, economy("parts.shop_slots") - removed_slots)
        goods = _generate_goods(
            run["map_seed"], shop_id=_shop_id(zone, "303"), size=slots, generation=generation, bought=bought,
            start=start,
        )
    shop = {
        "id": shop_id, "goods": goods, "_done": False,
        "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
    }
    return {"index": "e_3", "type": "BATTLE_SHOP", "content": {"battleShop": shop}}


def save_scrap_shop(run, event, *, zone, node_id):
    shop_id = _shop_id(zone, node_id)
    if is_shop_event(event) and (shop := shop_content(event))["id"] == shop_id:
        run.setdefault(_BLACKFLOW_SCRAP_SHELVES, {})[shop_id] = deepcopy(shop["goods"].copy())


def identify_at_scrap_shop(current, run, count, *, node_id, record=None):
    player = current["player"]
    pending = roguelike_pending(current, "SHOP")
    if pending is None or player["state"] != "PENDING":
        return
    if shop_content(pending)["id"] != _shop_id(player["cursor"]["zone"], node_id):
        return
    return identify_seeds(current, run, count, node_id=node_id, secret_shop=True, record=record)
