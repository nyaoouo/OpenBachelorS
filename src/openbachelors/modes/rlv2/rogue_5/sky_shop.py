"""rogue_5 岁的界园志异, module SKY: 易与, and what the scenes of 常乐 and 故肆 cost and give."""
from functools import partial
from math import ceil

from ....util import run_random
from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from ..items import apply_run_resource, available_run_relics, gold_relic
from ..merchant_battle import bank_closed as robbed
from ..relic_draw import draw_relics
from ..relics import discount_goods
from ..shop import shop_content
from .coin_gain import shop_coins
from .copper import DIVINATION_KIT, active_coins, change_target
from .refresh import YAN_REFRESH_RULE, kit_count, refresh_surcharge, spend_kit
from .relics import SKY_CANDLE
from .rules import SKY_SHOP
from .sky import candles, gain_candles, in_sky, module_zone, spend_candles
from .sky_nodes import SkyNode
from .squads import apply_merchant_discount
from .stash import PROFESSIONS, TICKET_PREFIX
from .wrath import TOWER, free_good, merchant_level, plays_wrath


THEME = "rogue_5"
SHOP_PREFIX = "zonesky_1_shop_"
LIFE = "rogue_5_hp"
BOX = "rogue_5_relic_final_5"
BOX_PRICE = 5  # life, PRTS 岁的界园志异 458419
REFRESH_TALENT = "rogue_5_outbuff_29"  # 纺锤篇
REFRESH_STATE = "skyRefresh"  # key of the run progress
CANDLE_TYPE = "SPECIAL_ZONE_AP"
KIT_TYPE = "DIVINATION_KIT"


def bank_closed(shop):
    """Keep investment closed at 易与, including shops from older runs, and at a robbed merchant."""
    return robbed(shop) or "id" in shop and (shop["id"] == SKY_SHOP or shop["id"].startswith(SHOP_PREFIX))


def bare_shop(rng, zone_id, grade, taken):
    """The shop fields the client reads of a node, for a shop not seen yet."""
    fields = {
        "shopIsEmpty": False, "shopGoodIds": [], "shopRefreshShow": False, "shopRefreshCnt": 0, "shopRefreshCost": 0,
    }
    return fields, {}


def shelf_items(sky):
    """The item ids on the shelves of every 易与 seen in this run, sold ones too."""
    return [
        good["itemId"] for records in sky["nodes"].values() for record in records.values()
        for good in record.get("goods", ())
    ]


def shelf_coins(sky):
    """The coins of the shelves; no exchange may give one of them [P]."""
    return [coin for item_id in shelf_items(sky) if (coin := change_target(item_id)) is not None]


def open_shop(route, current, node_id, record):
    """Show the shelf of the node, drawn at its first visit and kept from then on."""
    sky = route.sky_progress()
    if "goods" not in record:
        record["first"] = not sky["shops"]
        sky["shops"].append(node_id)
        record["shop"] = f"{SHOP_PREFIX}{len(sky['shops'])}"
        record["goods"] = route.sky_goods(current, record)
    goods = [good.copy() for good in record["goods"]]
    for good in goods:
        # Found elsewhere since the last visit, or the run went for another ending.
        if route.has_relic(good["itemId"]) or good["itemId"] == BOX and not route.ending_open("box"):
            good.update(count=0, _sold=True)
    route.price_sky_goods(current, goods)
    player = current["player"]
    player["state"] = "PENDING"
    player["pending"] = [{"index": "e_3", "type": "SHOP", "content": {"shop": {
        "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
        "id": record["shop"], "goods": goods, "_done": False,
    }}}]
    route.mark_refreshable_shop(current)
    route.keep_sky_shelf(current, shop_content(player["pending"].copy()[0]))


class SkyShopRoute:
    """易与 on a run of rogue_5, and the candles and the life limit a scene costs."""

    @property
    def theme_reward_types(self):
        return super().theme_reward_types | {CANDLE_TYPE}

    @property
    def theme_cost_types(self):
        return super().theme_cost_types | {CANDLE_TYPE, KIT_TYPE, "HPMAX", "SHIELD"}

    def can_pay(self, current, cost):
        # The last candle is not for sale.
        if cost["type"] == CANDLE_TYPE:
            return in_sky(current) and candles(current) > cost["count"]
        if cost["type"] == KIT_TYPE:
            return kit_count(current["inventory"]["consumable"]) >= cost["count"]
        if cost["type"] == "SHIELD":
            return current["player"]["property"]["shield"] >= cost["count"]
        return super().can_pay(current, cost)

    def pay_theme_cost(self, current, cost):
        if cost["type"] == CANDLE_TYPE:
            spend_candles(current, cost["count"])
            self.record_item("item_spend", SKY_CANDLE, cost["count"], "yan_sky")
        elif cost["type"] == KIT_TYPE:
            spend_kit(current["inventory"]["consumable"], cost["count"])
        elif cost["type"] == "SHIELD":
            apply_run_resource(current["player"]["property"], "SHIELD", -cost["count"])
        elif cost["type"] == "HPMAX":
            # Only the limit falls: life goes down with it no further than to the new limit.
            hp = current["player"]["property"]["hp"]
            hp["max"] = max(1, hp["max"] - cost["count"])
            hp["current"] = min(hp["current"], hp["max"])
        else:
            super().pay_theme_cost(current, cost)

    def grant_theme_reward(self, current, reward):
        if reward["type"] == CANDLE_TYPE:
            return gain_candles(self.route_state(), current, reward["count"])
        super().grant_theme_reward(current, reward)

    def sky_relics(self, current):
        """(relic id, rarity) of what the run may still find; what a shelf shows is found nowhere else [P]."""
        shown = shelf_items(self.sky_progress()) if self.run_has_sky() else ()
        relics = available_run_relics(
            roguelike_theme(THEME), current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
            run_progress=self.player_data.extra_save.save_obj[RUN_PROGRESS],
        )
        return [row for row in relics if row[0] not in shown]

    def hosted_scene(self, content, scene_id):
        pending = super().hosted_scene(content, scene_id)
        scene = pending["content"]["scene"]
        for choice in self.node_record(content).get("hidden", ()):
            scene["choices"].pop(choice, None)
            scene["choiceAdditional"].pop(choice, None)
        return pending

    def sky_goods(self, current, record):
        """无封长盒 stays on the first 易与 until bought. 醒时塔 leaves on the first refresh."""
        theme = roguelike_theme(THEME)
        offers = [(BOX, BOX_PRICE)] if record["first"] and not self.has_relic(BOX) and self.ending_open("box") else []
        relics = [row for row in self.sky_relics(current) if not gold_relic(theme, row[0])]
        tower = record["first"] and "goods" not in record and plays_wrath(current)
        slots, prices = economy("sky.relic_slots") - len(offers) - int(tower), economy("sky.relic_price")
        shelf = draw_relics(run_random, relics, slots, self.shelf_rarity(current))
        offers += [(item_id, prices[rarity]) for item_id, rarity in shelf]
        if tower:
            offers.insert(1, (TOWER, economy("sky.tower_price")))
        offers.append((f"{TICKET_PREFIX}{run_random.choice(PROFESSIONS)}", economy("sky.ticket_price")))
        if self.takes_coins(current):
            known = [*self.held_coins(current), *shelf_coins(self.sky_progress())]
            offers += [
                (item_id, economy("sky.coin_price")[theme["items"][item_id]["rarity"]])
                for item_id, _ in shop_coins(
                    current["game"]["modeGrade"], known, run_random.randint(*economy("sky.coin_slots")),
                )
            ]
        if run_random.random() < economy("sky.kit_chance"):
            offers.append((DIVINATION_KIT, economy("sky.kit_price")))
        goods = [
            {
                "index": str(index), "itemId": item_id, "count": 1, "priceId": LIFE, "priceCount": price,
                "origCost": price, "displayPriceChg": False, "_retainDiscount": 1,
            }
            for index, (item_id, price) in enumerate(offers)
        ]
        self.price_sky_goods(current, goods)
        if merchant_level(current) == 0:
            free_good(goods)
        return goods

    def price_sky_goods(self, current, goods):
        """The prices of today: the coins thrown differ from visit to visit."""
        # The price of 醒时塔 and the free slot chosen by 午商 stay with the shelf.
        goods = [good for good in goods if good["itemId"] != TOWER and good["priceCount"]]
        for good in goods:
            good.update(priceCount=good["origCost"], displayPriceChg=False)
        # Half a point of life counts as one [P 午商梭].
        discount_goods(roguelike_theme(THEME), current["inventory"], goods, rounded=ceil)
        coins = [fields for _, fields in active_coins(current, "shop_discount_rarity")]
        apply_merchant_discount(current, goods, coins, rounded=ceil)

    def keep_sky_shelf(self, current, shop):
        """Save an open shelf at its node, and what the map shows of it."""
        node_id = self.get_current_node()["index"]
        goods = [good.copy() for good in shop["goods"]]
        self.sky_progress()["nodes"][str(current["player"]["cursor"]["zone"])][node_id]["goods"] = goods
        unsold = [good["itemId"] for good in goods if good["count"]]
        node = module_zone(current)["nodes"][node_id]
        node["shopIsEmpty"], node["shopGoodIds"] = not unsold, unsold
        if "showRefresh" in shop:
            node["shopRefreshShow"] = shop["showRefresh"]
            node["shopRefreshCnt"], node["shopRefreshCost"] = shop["refreshCnt"], shop["refreshCost"]

    def refresh_site(self, current):
        """The run asks here only in the Sky; its own shops are answered by the run itself."""
        if roguelike_pending(current, "SHOP") is None or not self.has_talent(REFRESH_TALENT):
            return None
        zone, node_id = str(current["player"]["cursor"]["zone"]), self.get_current_node()["index"]
        consumable = current["inventory"]["consumable"]
        return {
            "key": f"{zone}:{node_id}", "state_key": REFRESH_STATE,
            "rule": self.shop_refresh_rule(
                current, {**YAN_REFRESH_RULE, "surcharge": refresh_surcharge(current["game"]["modeGrade"])},
            ),
            "regenerate": partial(self.sky_goods, current, self.sky_progress()["nodes"][zone][node_id]), "bought": (),
            "funds": lambda: kit_count(consumable), "pay": lambda cost: spend_kit(consumable, cost),
        }

    def rlv2_refreshShop(self):
        super().rlv2_refreshShop()
        current = self.player_data["rlv2"]["current"]
        if in_sky(current) and self.response.get("result") != 1:
            self.keep_sky_shelf(current, shop_content(current["player"]["pending"].copy()[0]))

    def buy_goods(self):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().buy_goods()
        if roguelike_pending(current, "SHOP") is None:
            return
        pending = current["player"]["pending"].copy()
        shop = shop_content(pending[0])
        selected = {str(index) for index in self.request_json.get("buy", ())}
        goods = [good for good in shop["goods"] if good["index"] in selected and good["count"]]
        if not goods:
            return
        prop = current["player"]["property"]
        price = sum(good["priceCount"] for good in goods)
        if price >= prop["hp"]["current"]:
            self.response.update(result=1, error="Not enough Life Points")
            return
        apply_run_resource(prop, "HP", -price)
        self.count_life_loss(current)
        known = self.recruit_slots()
        for good in goods:
            item = self.item_entry(good["itemId"], 1)
            # A coin joins the box over its swap screen.
            if item["type"] != "COPPER":
                self.credit_node_reward(current, item, "shop")
            self.shop_good_bought(current, good["itemId"], {})
            good.update(count=0, _sold=True)
            self.record_node_fact("shop_purchase", itemId=good["itemId"], count=1, hpCost=good["priceCount"])
            self.record_item("item_gain", good["itemId"], 1, "yan_sky_shop")
        self.price_sky_goods(current, [good for good in shop["goods"] if good["count"]])
        self.keep_sky_shelf(current, shop)
        current["player"]["pending"] = self.new_ticket_events(known) + pending
        self.offer_coins()


NODES = (SkyNode(id="SHOP", type=32, opened=open_shop, drawn=bare_shop),)
