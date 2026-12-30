import json
import logging
from pathlib import Path

from ..resource.stock_base import log_off


SHOP_ORDER_SETTINGS_PATH = Path("admin_data/shop_order_settings.json")
NO_ADDED_TIME = "该商店没有可用的上架时间，保持原顺序。"
# Activity template shops sell tiers that unlock one after the other, so their order is a progression.
KEPT_SHOPS = {"/templateShop/getGoodList": "活动商店的档位逐级解锁，保持原顺序。"}
logger = logging.getLogger(__name__)
_warned = set()


def _warn_once(message):
    if message not in _warned:
        _warned.add(message)
        logger.warning(message)


def load_newest_first() -> bool:
    try:
        settings = json.loads(SHOP_ORDER_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return True
    except (OSError, ValueError) as error:
        _warn_once(f"Could not load shop order settings: {error}")
        return True
    if isinstance(settings, dict) and type(settings.get("newestFirst")) is bool:
        return settings["newestFirst"]
    _warn_once("Shop order settings must include a boolean newestFirst field")
    return True


def by_field(name):
    """Key function reading a row's own time field."""
    return lambda good: good[name] if name in good else None


def current_pool_key(goods, *, pool, reference):
    """Keep pool goods at least as recent as the newest reference good."""
    newest = max((good["goodStartTime"] for good in goods if reference(good)), default=0)
    return lambda good: max(good["goodStartTime"], newest) if pool(good) else good["goodStartTime"]


def _added_at(good, key):
    value = key(good)
    return value if type(value) is int and value > 0 else None


def _report_kept_shops():
    for route, reason in KEPT_SHOPS.items():
        log_off(f"shop-order:{route}", reason)


def keep_in_order(route):
    """Report a shop whose rows carry no time to sort by; its order stays."""
    if load_newest_first():
        _report_kept_shops()
        log_off(f"shop-order:{route}", NO_ADDED_TIME)


def newest_first(goods, key, *, route, renumber=()):
    """Stable sort by key, larger first; goods without a positive int key follow in their order.

    With the setting off, or with no keyed good, `goods` is returned as is.
    `renumber` names the fields set to the new 1-based position.
    """
    if not load_newest_first():
        return goods
    _report_kept_shops()
    keys = [_added_at(good, key) for good in goods]
    if all(value is None for value in keys):
        if goods:
            log_off(f"shop-order:{route}", NO_ADDED_TIME)
        return goods
    keyed = sorted((i for i, value in enumerate(keys) if value is not None), key=lambda i: -keys[i])
    ordered = [goods[i] for i in (*keyed, *(i for i, value in enumerate(keys) if value is None))]
    if not renumber:
        return ordered
    return [{**good, **dict.fromkeys(renumber, position)} for position, good in enumerate(ordered, 1)]


def rank_by_added(goods, key, *, route, field):
    """Keep the list order; set `field` to the 1-based rank by (key, field, goodId), unkeyed goods lowest."""
    if not load_newest_first():
        return goods
    _report_kept_shops()
    keys = [_added_at(good, key) or 0 for good in goods]
    if not any(keys):
        if goods:
            log_off(f"shop-order:{route}", NO_ADDED_TIME)
        return goods
    order = sorted(range(len(goods)), key=lambda i: (keys[i], goods[i][field], goods[i]["goodId"]))
    ranks = {index: rank for rank, index in enumerate(order, 1)}
    return [{**good, field: ranks[i]} for i, good in enumerate(goods)]


def high_good_kind(good):
    """'one-time' for a voucher skin, 'recurring' for a ladder or the local shelf, else the open pool's."""
    good_id = good["goodId"]
    if good_id.startswith("HS_opening_skin_"):
        return "one-time"
    if good["progressGoodId"] is not None or good_id.startswith("HS_opening_local_"):
        return "recurring"
    return "pool"


def classic_good_kind(good):
    if good["goodId"].startswith("KS_skin_"):
        return "one-time"
    return "recurring" if "progressGoodId" in good and good["progressGoodId"] is not None else "pool"


def pool_goods_key(goods, kind, *, reference_kinds=("one-time",)):
    return current_pool_key(
        goods, pool=lambda good: kind(good) == "pool", reference=lambda good: kind(good) in reference_kinds,
    )
