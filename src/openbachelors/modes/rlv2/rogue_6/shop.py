from copy import deepcopy
from random import Random

from ..game import opening_roguelike_pending
from .scrap import scrap_enrolled, scrap_weights
from .seeds import blackflow_shop_prices, identify_blackflow_seeds
from .shop_battle import DESERTED_SHOP
from ..shop import is_shop_event, shop_content
from ....util.run_random import weighted_sample


_BLACKFLOW_SCRAP_SHELVES = "blackflowScrapShelves"
# Local layout: two rows of three engine parts, with storage weather reducing the visible stock.
_DEFAULT_SLOTS = 6
# observed counts, lubiao.wiki, not official weights, seen with the add-on; parts never seen on the shelf are not sold
_SHELF_WEIGHTS = scrap_weights(
    M_01=1273, M_02=1330, M_03=1305, M_04=333, M_05=465, M_06=448, M_07=429, M_08=346, M_09=364, M_10=329, M_13=277,
    M_14=9, M_15=801, M_16=7, P_01=750, P_02=757, P_03=766, P_04=477, P_05=445, P_06=440, P_08=234, P_09=427,
    G_01=242, G_02=385, G_03=728, G_04=477, G_05=455, G_06=442, G_07=296, G_14=297, G_15=439, G_17=483, G_19=232,
)


def bank_closed(shop):
    """Whether this shop id closes the bank for its pending transaction."""
    return "id" in shop and shop["id"].startswith(("blackflow_scrap_", DESERTED_SHOP))


def _shop_id(zone, node_id):
    return f"blackflow_scrap_{zone}_{node_id}"


def _generate_goods(seed, *, shop_id, size, generation, bought, start=None):
    prices = {item_id: price for item_id, price in blackflow_shop_prices().items() if item_id not in bought}
    rng = Random(f"{seed}:{shop_id}:{generation}")
    weights = {
        key: count for key, count in _SHELF_WEIGHTS.items()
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


def blackflow_scrap_shop_event(run, *, zone, node_id, removed_slots=0, generation=0, bought=(), start=None):
    shop_id = _shop_id(zone, node_id)
    stored = run.get(_BLACKFLOW_SCRAP_SHELVES, {}).get(shop_id)
    if stored is not None and not generation:
        goods = deepcopy(stored.copy())
    else:
        slots = len(stored) if stored is not None else max(0, _DEFAULT_SLOTS - removed_slots)
        goods = _generate_goods(
            run["map_seed"], shop_id=_shop_id(zone, "303"), size=slots, generation=generation, bought=bought,
            start=start,
        )
    shop = {
        "id": shop_id, "goods": goods, "_done": False,
        "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
    }
    return {"index": "e_3", "type": "BATTLE_SHOP", "content": {"battleShop": shop}}


def save_blackflow_scrap_shop(run, event, *, zone, node_id):
    shop_id = _shop_id(zone, node_id)
    if is_shop_event(event) and (shop := shop_content(event))["id"] == shop_id:
        run.setdefault(_BLACKFLOW_SCRAP_SHELVES, {})[shop_id] = deepcopy(shop["goods"].copy())


def identify_at_blackflow_scrap_shop(current, run, count, *, node_id, record=None):
    player = current["player"]
    pending = opening_roguelike_pending(current, "SHOP")
    if pending is None or player["state"] != "PENDING":
        return
    if shop_content(pending)["id"] != _shop_id(player["cursor"]["zone"], node_id):
        return
    return identify_blackflow_seeds(current, run, count, node_id=node_id, secret_shop=True, record=record)
