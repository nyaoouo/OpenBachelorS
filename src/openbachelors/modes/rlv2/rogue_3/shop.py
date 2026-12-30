"""rogue_3 探索者的银凇止境: what 诡意行商 sells of the theme's own, 密文板 and 设备维护装置."""
from ....const.json_const import false
from ....util.faketime import faketime
from ....util.run_random import sample
from ...run_economy import economy
from ..game import roguelike_theme
from ..nodes import normal_run
from ..progress import season_rules
from .explore import exploring
from .rules import add_sigil, add_vision, initialize, totem_definitions
from .totem_buff import supported_pool
from .vision import note_vision


_TOTEM_PRICES = {"NORMAL": 8, "RARE": 12, "SUPER_RARE": 16}
_VISION_ITEM = "rogue_3_vision_item"
_VISION_PRICE = 12
_VISION_FROM_FLOOR = 2


def add_theme_goods(run, current, theme, goods):
    """Append the theme's goods to a new shelf."""
    if not season_rules(current["game"]):
        return
    pool = supported_pool(theme, totem_definitions(), normal_run(run))
    slots = economy("shop.theme_slots")
    offers = [
        (item_id, _TOTEM_PRICES[theme["items"][item_id]["rarity"]])
        for item_id in sample(pool, min(slots, len(pool)))
    ]
    # PRTS: a 深埋迷境 of floor I counts as floor II here.
    if (
        exploring(current) or run.maze(current)[0] is not None
        or run.logical_floor(current["player"]["cursor"]["zone"]) >= _VISION_FROM_FLOOR
    ):
        offers.append((_VISION_ITEM, _VISION_PRICE))
    for item_id, price in offers:
        goods.append({
            "index": str(len(goods)), "itemId": item_id, "count": 1,
            "priceId": theme["gameConst"]["goldItemId"], "priceCount": price,
            "origCost": price, "displayPriceChg": false, "_retainDiscount": 1,
        })


def buy_theme_good(run, current, item_id):
    """Hand over a bought good of a type the base shop gives nothing for."""
    kind = roguelike_theme(run.theme_id)["items"][item_id]["type"]
    if kind == "TOTEM":
        initialize(current)
        add_sigil(run, current, item_id, int(faketime()))
    elif kind == "VISION":
        add_vision(current, 1)
        note_vision(run, current)
