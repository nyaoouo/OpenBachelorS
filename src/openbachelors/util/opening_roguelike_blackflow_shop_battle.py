from random import Random

from .opening_roguelike_shop_event import shop_content


BLACKFLOW_SHOP_BATTLE = "blackflowShopBattle"
SHOP_BATTLE_BANK_REWARD = "bank_reward_2"
SHOP_BATTLE_LATE_FLOOR = 4
# Base experience and Originium Ingots from https://prts.wiki/w/沉沦者的黑流树海
SHOP_BATTLE_REWARDS = {"ro6_t_6": (10, 4), "ro6_t_7": (15, 5)}
STOLEN_GOLD = 99
DESERTED_SHOP = "blackflow_deserted"


def shop_battle_stage(floor):
    return "ro6_t_7" if floor >= SHOP_BATTLE_LATE_FLOOR else "ro6_t_6"


def merchant_gone(run):
    return run.get(BLACKFLOW_SHOP_BATTLE, {}).get("phase") in ("won", "over")


def unsold_goods(shop):
    return [good for good in shop["goods"].copy() if good["count"] > 0 and not good.get("_sold")]


def free_goods(goods, count, seed):
    """A seeded choice of the unsold goods; the official choice is not known."""
    picked = sorted(Random(seed).sample(range(len(goods)), min(count, len(goods))))
    return [{**goods[index], "priceCount": 0, "displayPriceChg": True} for index in picked]


def desert_shop(shop):
    """Mark a shelf without its merchant: no refresh, investment, sale of parts or battle."""
    shop.update(id=DESERTED_SHOP, hasBoss=False, canBattle=False)
    shop["bank"] = {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1}


def free_shop_event(goods):
    shop = {"goods": goods, "_done": False}
    desert_shop(shop)
    return {"index": "e_3", "type": "BATTLE_SHOP", "content": {"battleShop": shop}}


def is_deserted_shop(event):
    shop = shop_content(event)
    return "id" in shop and shop["id"] == DESERTED_SHOP
