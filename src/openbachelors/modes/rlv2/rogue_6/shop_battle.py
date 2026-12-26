from random import Random

from ...run_economy import economy
from ..shop import shop_content


BLACKFLOW_SHOP_BATTLE = "blackflowShopBattle"
SHOP_BATTLE_BANK_REWARD = "bank_reward_2"
SHOP_BATTLE_LATE_FLOOR = 4
# Base experience and Originium Ingots from https://prts.wiki/w/沉沦者的黑流树海
SHOP_BATTLE_REWARDS = {"ro6_t_6": (10, 4), "ro6_t_7": (15, 5)}
STOLEN_GOLD = 99
DESERTED_SHOP = "blackflow_deserted"
# Shelves a merchant took along after a survived robbery, as "zone:node".
BLACKFLOW_EMPTIED_SHOPS = "blackflowEmptiedShops"


def shop_battle_stage(floor):
    return "ro6_t_7" if floor >= SHOP_BATTLE_LATE_FLOOR else "ro6_t_6"


def merchant_gone(run):
    return run.get(BLACKFLOW_SHOP_BATTLE, {}).get("phase") in ("won", "over")


def surrender_shop_battle(run, *, zone_index, node_id):
    """Note the lost robbery on this node of a run which goes on."""
    battle = run.get(BLACKFLOW_SHOP_BATTLE)
    if battle and battle["phase"] == "offered" and (battle["zoneIndex"], battle["nodeId"]) == (zone_index, node_id):
        battle.update(phase="surrendered", goods=[])


def close_surrendered_shop(run):
    """True once after a survived robbery: the merchant takes every safe, so the shelf stays empty (PRTS)."""
    battle = run.get(BLACKFLOW_SHOP_BATTLE)
    if not battle or battle["phase"] != "surrendered":
        return False
    battle["phase"] = "escaped"
    run.setdefault(BLACKFLOW_EMPTIED_SHOPS, []).append(f"{battle['zoneIndex']}:{battle['nodeId']}")
    return True


def unsold_goods(shop):
    return [good for good in shop["goods"].copy() if good["count"] > 0 and not good.get("_sold")]


def free_goods(goods, count, seed):
    """A seeded choice of the unsold goods; the official choice is not known."""
    count *= economy("merchant.goods_per_safe")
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
