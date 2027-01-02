"""The battle against the merchant of 诡意行商: won, his open shelf is free, and he is gone for the run."""
from ..run_economy import economy, floor_value
from .bank_rewards import bank_reward_works
from .event_battle import offer_node_battle
from .game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from .shop import as_battle_shop, is_shop_event, shop_content


MERCHANT_BATTLE = "merchantBattle"
OFFERED, ROBBED = "offered", "robbed"
_REWARD_TYPE = "UNLOCK_SHOP_BATTLE"
_FREE = {"priceCount": 0, "displayPriceChg": True}
_MERCHANT_SHELF = "zone_1_shop"
_ROBBED_SHELF = "robbed_shop"


def _robbed_shelf(goods):
    return {"index": "e_3", "type": "BATTLE_SHOP", "content": {"battleShop": {
        "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
        "id": _ROBBED_SHELF, "goods": goods, "hasBoss": False, "canBattle": False, "_done": False,
    }}}


def bank_closed(shop):
    return "id" in shop and shop["id"] == _ROBBED_SHELF


def _unsold(shop):
    return [good for good in shop["goods"].copy() if good["count"] > 0 and not good.get("_sold")]


class MerchantBattleRoute:
    """A theme whose merchant shows his container once enough ingots are invested."""

    def merchant_battle(self):
        return self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MERCHANT_BATTLE, {})

    def merchant_robbed(self):
        return self.merchant_battle().get("phase") == ROBBED

    def may_rob_merchant(self, current):
        if self.procedural_seed() is None or current["game"]["mode"] != "NORMAL":
            return False
        bank = self.player_data["rlv2"]["outer"][self.theme_id]["bank"]
        return "reward" in bank and any(
            row["rewardType"] == _REWARD_TYPE and bank_reward_works(self.player_data, bank, row["rewardId"])
            for _, row in roguelike_theme(self.theme_id)["bankRewards"]
        )

    def move_to_shop(self):
        super().move_to_shop()
        current = self.player_data["rlv2"]["current"]
        pending = current["player"]["pending"].copy()
        if not pending or not is_shop_event(pending[0]) or shop_content(pending[0])["id"] != _MERCHANT_SHELF:
            return
        if self.merchant_robbed():
            pending[0] = _robbed_shelf([])
        else:
            if self.may_rob_merchant(current):
                pending[0] = as_battle_shop(pending[0])
                shop_content(pending[0])["canBattle"] = True
            if pending[0]["type"] == "BATTLE_SHOP":
                shop_content(pending[0])["hasBoss"] = True
        current["player"]["pending"] = pending

    def rlv2_shopBattleStart(self):
        """Turn the open shelf into an offered battle on the same node."""
        current = self.player_data["rlv2"]["current"]
        node = self.get_current_node() if current["player"]["cursor"]["position"] is not None else None
        battle = self.merchant_battle()
        if node is not None and battle.get("phase") == OFFERED and battle["node"] == self.node_record_key():
            if roguelike_pending(current, "BATTLE") is not None:
                return self.replay_floor_arrival(current)
        event = roguelike_pending(current, "SHOP")
        shop = shop_content(event) if event is not None else {}
        if "canBattle" not in shop or not shop["canBattle"]:
            return self.unavailable_theme_action()
        floor = self.logical_floor(current["player"]["cursor"]["zone"])
        self.player_data.extra_save.save_obj[RUN_PROGRESS][MERCHANT_BATTLE] = {
            "phase": OFFERED, "node": self.node_record_key(), "goods": _unsold(shop),
        }
        offer_node_battle(self, current, floor_value(economy("merchant.battle_stages"), floor))

    def battle_page_closed(self, current):
        battle = self.merchant_battle()
        if battle.get("phase") != OFFERED or battle["node"] != self.node_record_key():
            return super().battle_page_closed(current)
        page = roguelike_pending(current, "BATTLE_REWARD")["content"]["battleReward"]
        # Without its stage the node is a shop again.
        del self.get_current_node()["stage"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if page["state"]:
            del progress[MERCHANT_BATTLE]
            return False
        goods = [{**good, **_FREE} for good in battle["goods"]]
        progress[MERCHANT_BATTLE] = {"phase": ROBBED, "node": battle["node"]}
        if not goods:
            return False
        current["player"]["pending"] = [_robbed_shelf(goods)]
        return True

    def visit_counted(self):
        battle = self.merchant_battle()
        return battle.get("phase") == ROBBED and battle.get("node") == self.node_record_key()

    def save_shop(self, current, event, shop):
        super().save_shop(current, event, shop)
        if shop["id"] == _ROBBED_SHELF:
            shop.update({key: value for key, value in shop_content(_robbed_shelf([])).items() if key != "goods"})
            for good in shop["goods"]:
                good.update(_FREE)

    def rlv2_refreshShop(self):
        current = self.player_data["rlv2"]["current"]
        event = roguelike_pending(current, "SHOP")
        if event is not None and shop_content(event)["id"] == _ROBBED_SHELF:
            self.response.update(result=1, error="Unavailable shop refresh")
            return
        super().rlv2_refreshShop()
