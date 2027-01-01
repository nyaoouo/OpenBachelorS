"""rogue_4 萨卡兹的无终奇语: what 印象固化 changes at 诡意行商: a refresh, selling 思绪 and the bank; the 思绪 he sells."""
from random import Random

from ....util.run_random import sample, weighted_sample
from ...run_economy import economy
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_pending, roguelike_theme
from ..route import theme_module
from ..shop import as_battle_shop, is_shop_event, shop_content
from .node_upgrade import upgraded
from .nodes import thought_pool


REFRESH_STEP, SALE_STEP, WITHDRAW_STEP, FEE_STEP = (
    "node_update_6", "node_update_7", "node_update_8", "node_update_10",
)
RARE_STEP, DISCOUNT_STEP = "temp_update_4", "temp_update_5"
# PRTS: one refresh at each shop; it names no price.
REFRESHES = "sarkazShopRefresh"
REFRESH_RULE = {"base": 0, "step": 0, "limit": 1}
# PRTS: five sales at each shop, one ingot for a 思绪 lighter than 4, else two.
SALES = "sarkazShopSales"
SALE_LIMIT = 5
HEAVY, LIGHT_PRICE, HEAVY_PRICE = 4, 1, 2
# PRTS: withdrawals at each shop and the highest cost of one, before and after their steps.
WITHDRAWALS, RAISED_WITHDRAWALS = 12, 20
HIGHEST_COST, LOWERED_COST = 12, 7


def bank_terms(current):
    return (
        RAISED_WITHDRAWALS if upgraded(current, WITHDRAW_STEP) else WITHDRAWALS,
        LOWERED_COST if upgraded(current, FEE_STEP) else HIGHEST_COST,
    )


def sale_price(piece):
    return HEAVY_PRICE if piece["weight"] >= HEAVY else LIGHT_PRICE


def sale_goods(fragments, gold_id):
    """The rows of the client's selling page, one for each unused 思绪."""
    return [
        {
            "index": index, "itemId": piece["id"], "count": 1, "priceId": gold_id,
            "priceCount": sale_price(piece), "origCost": sale_price(piece), "displayPriceChg": False,
        }
        for index, piece in fragments if not piece["used"]
    ]


def thought_offers():
    """(思绪, price) rows of a new shelf."""
    data, prices = theme_module("rogue_4", "fragment")["fragmentData"], economy("shop.thought_price")
    drawn = sample(thought_pool(("WISH", "INSPIRATION")), economy("shop.theme_slots"))
    return [(item_id, prices[data[item_id]["value"]]) for item_id in drawn]


class ShopMixin:
    """What a rogue_4 run does at 诡意行商."""

    # The shelf being drawn is a refreshed one.
    renewing = False

    def shop_place(self, current):
        return f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"

    def at_merchant(self, current):
        return (
            "nodeUpgrade" in current["module"] and current["player"]["cursor"]["position"] is not None
            and self.node_type_name(self.get_current_node()) == "SHOP" and not self.merchant_robbed()
        )

    def refresh_site(self, current):
        if (
            not self.at_merchant(current) or not upgraded(current, REFRESH_STEP)
            or current["player"]["state"] != "PENDING" or roguelike_pending(current, "SHOP") is None
        ):
            return None
        return {
            "key": self.shop_place(current), "state_key": REFRESHES, "rule": REFRESH_RULE,
            "regenerate": self.renewed_shelf, "bought": self.shop_bought_items(current),
            "funds": lambda: 0, "pay": lambda cost: None,
        }

    def renewed_shelf(self):
        self.renewing = True
        goods = self.get_good_lst()
        self.renewing = False
        return goods

    def shelf_rng(self, current, purpose):
        return Random(f"{self.procedural_seed()}:{purpose}:{self.shop_place(current)}")

    def settle_shop_shelf(self, current, theme, relics, shelf):
        shelf = super().settle_shop_shelf(current, theme, relics, shelf)
        if not self.renewing or not upgraded(current, RARE_STEP):
            return shelf
        by_rarity = economy("shop.refreshed_relic_weights")
        weights = {row: by_rarity.get(row[1], 1) for row in map(tuple, relics)}
        return weighted_sample(self.shelf_rng(current, "rare-shelf"), weights, len(shelf))

    def add_shop_offers(self, current, offers):
        sold = super().add_shop_offers(current, offers)
        offers += thought_offers()
        return sold

    def shop_good_bought(self, current, item_id, order):
        super().shop_good_bought(current, item_id, order)
        theme = roguelike_theme(self.theme_id)
        if theme["items"][item_id]["type"] == "FRAGMENT":
            self.grant_band_item(current, theme, item_id, 1)

    def add_shop_goods(self, current, theme, goods):
        super().add_shop_goods(current, theme, goods)
        if self.renewing and upgraded(current, DISCOUNT_STEP):
            rng = self.shelf_rng(current, "discount-shelf")
            chance = economy("shop.refreshed_discount_chance")
            rate = economy("shop.refreshed_discount_rate")
            for good in goods:
                if rng.random() < chance:
                    good["priceCount"] = int(good["origCost"] * rate)
                    good["displayPriceChg"] = good["priceCount"] != good["origCost"]

    def merchant_fields(self, current):
        """What the client reads of the merchant: he is there, and what he still buys."""
        fields = {"hasBoss": True}
        if upgraded(current, SALE_STEP):
            sold = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(SALES, {}).get(self.shop_place(current), 0)
            gold_id = roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
            fields["recycleGoods"] = sale_goods(current["module"]["fragment"]["fragments"], gold_id)
            fields["recycleCount"] = SALE_LIMIT - sold
        return fields

    def show_merchant(self, current):
        """Bring the open shop, also one below a recruit page, up to date with the bag and the steps."""
        pending = current["player"]["pending"].copy()
        place = next((number for number, event in enumerate(pending) if is_shop_event(event)), None)
        if place is None or not self.at_merchant(current):
            return
        pending[place] = as_battle_shop(pending[place])
        shop_content(pending[place]).update(self.merchant_fields(current))
        current["player"]["pending"] = pending

    def mark_refreshable_shop(self, current):
        super().mark_refreshable_shop(current)
        self.show_merchant(current)

    def save_shop(self, current, event, shop):
        super().save_shop(current, event, shop)
        if self.at_merchant(current):
            shop.update(self.merchant_fields(current))

    def sell_scrap(self, recycle):
        """The client sells 思绪 with the request that sells the parts of another theme."""
        current = self.player_data["rlv2"]["current"]
        if (
            not self.at_merchant(current) or not upgraded(current, SALE_STEP)
            or roguelike_pending(current, "SHOP") is None
            or self.request_json.get("buy") or self.request_json.get("leave")
        ):
            return None
        fragment = current["module"]["fragment"]
        sales = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(SALES, {})
        place = self.shop_place(current)
        sold = sales.get(place, 0)
        if (
            not isinstance(recycle, list) or not all(isinstance(index, str) for index in recycle)
            or len(set(recycle)) != len(recycle) or sold + len(recycle) > SALE_LIMIT
            or any(index not in fragment["fragments"] or fragment["fragments"][index]["used"] for index in recycle)
        ):
            return None
        pieces = [fragment["fragments"][index].copy() for index in recycle]
        gold = sum(sale_price(piece) for piece in pieces)
        sales[place] = sold + len(pieces)
        fragment["sellCount"] += len(pieces)
        current["player"]["property"]["gold"] += gold
        gold_id = roguelike_theme(self.theme_id)["gameConst"]["goldItemId"]
        record_roguelike_fact(self.player_data, "item_gain", itemId=gold_id, count=gold, source="shop")
        for piece in pieces:
            self.record_node_fact("fragment_sale", fragmentId=piece["id"], weight=piece["weight"])
        self.spend_fragments(
            fragment, {"usedIds": recycle, "spentWeight": sum(piece["weight"] for piece in pieces)},
        )
        return self.response
