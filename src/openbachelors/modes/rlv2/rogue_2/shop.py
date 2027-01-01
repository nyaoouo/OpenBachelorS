"""rogue_2 水月与深蓝之树: 诡意行商, whose shelf a die renews (dicegroup_5)."""
from random import Random

from ....util import run_random
from ....util.run_random import random, sample
from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_theme, record_roguelike_fact
from ..meta import roguelike_talent_ids
from ..relic_draw import draw_relics
from ..relics import discount_goods, full_price, lower_price
from ..shop import is_shop_event, shop_content
from ..shop_refresh import shop_refresh_fields, shop_refresh_goods
from .dice import dice_table, die_event, roll_die, spend_die
from .san_check import WATER_RULES


SHOP_DICE_GROUP = "rogue_2_dicegroup_5"
SHOP_REFRESH = "mizukiShopRefresh"
# Each refresh costs one die and there is no limit of their number.
REFRESH_RULE = {"limit": 99, "base": 1, "step": 0}
# PRTS: below the GOOD result two slots are renewed.
FEW_SLOTS = 2
# The talents 交涉: (talent, price rate), the best first; each good takes it by `shop.talent_discount_chance`.
TALENT_DISCOUNTS = (("rogue_2_outbuff_54", 0.4), ("rogue_2_outbuff_12", 0.6), ("rogue_2_outbuff_9", 0.8))


def die_shop_site(route, current):
    """The open shelf under the cursor as a refreshable site, for a run which has the rules."""
    progress = route.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    player = current["player"]
    cursor, pending = player["cursor"], player["pending"]
    if (
        WATER_RULES not in progress or cursor["position"] is None or player["state"] != "PENDING"
        or not len(pending) or not is_shop_event(pending[0])
        or route.node_type_name(route.get_current_node()) != "SHOP" or route.merchant_robbed()
    ):
        return None
    return {
        "key": f"{cursor['zone']}:{route.get_current_node()['index']}", "state_key": SHOP_REFRESH,
        "rule": REFRESH_RULE, "bought": route.shop_bought_items(current),
    }


def roll_shop(route):
    """Spend a die on the shelf and show what it rolled; the goods change when the die page is left."""
    current = route.player_data["rlv2"]["current"]
    site = die_shop_site(route, current) if route.player_data.is_opening else None
    if site is None or current["module"]["dice"]["count"] < 1:
        route.response.update(result=1, error="Unavailable shop refresh")
        return
    spend_die(route, current, "shop")
    done = route.refresh_state(site)["done"] + 1
    run = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    run.setdefault(SHOP_REFRESH, {"version": 1, "nodes": {}})["nodes"][site["key"]] = {"done": done}
    route.record_node_fact("shop_refresh", cost=0, dice=1, count=done)
    roll, event = roll_die(current, SHOP_DICE_GROUP)
    result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": SHOP_DICE_GROUP}
    current["player"]["pending"] = [die_event(result), *current["player"]["pending"].copy()]


def shop_die_waits(current):
    pending = current["player"]["pending"]
    return len(pending) > 1 and is_shop_event(pending[1])


def renew_two(old, fresh, bought):
    """Replace two unsold goods by two of the fresh shelf which the old one did not hold."""
    shelf = {good["itemId"] for good in old}
    new = [good for good in fresh if good["itemId"] not in shelf and good["itemId"] not in bought]
    open_slots = [number for number, good in enumerate(old) if good["count"] > 0]
    count = min(FEW_SLOTS, len(new), len(open_slots))
    slots = sample(open_slots, count)
    for number, good in zip(slots, sample(new, count)):
        old[number] = {**good, "index": old[number]["index"]}
    return old, [old[number] for number in slots]


def raise_prices(route, current, goods, among, renewals):
    """坎诺特 raises one good of `among` for each step of investment whose raise the shelf does not hold yet."""
    outer = route.player_data["rlv2"]["outer"][route.theme_id]
    seed = route.procedural_seed()
    # An investigation has no bank and nothing the bank opens.
    if seed is None or current["game"]["mode"] == "CHALLENGE" or "bank" not in outer:
        return
    zone, node_id = current["player"]["cursor"]["zone"], route.get_current_node()["index"]
    rng = Random(f"{seed}:shop-raise:{zone}:{node_id}:{renewals}")
    held = [good["_raise"] for good in goods if "_raise" in good]
    open_goods = [good for good in among if "_raise" not in good and good["count"] > 0]
    for invested, rate in economy("shop.price_raises"):
        if outer["bank"]["record"] >= invested and rate not in held and open_goods:
            good = open_goods.pop(rng.randrange(len(open_goods)))
            good["_raise"] = rate
            good["priceCount"] = full_price(good)
            # PRTS: a raised good shows its usual price struck through, also when both are equal.
            good["displayPriceChg"] = True


def better_shelf(relics, shelf):
    """The shelf of the BEST result: no relic of the lowest rarity."""
    rare = [row for row in relics if row[1] != "NORMAL"]
    return draw_relics(run_random, rare, len(shelf), economy("shop.relic_rarity"))


def renewed_goods(route, current, shop, result_class, bought, renewals):
    route.best_shelf, route.renewing_shelf = result_class == "BEST", True
    fresh = route.get_good_lst()
    route.best_shelf, route.renewing_shelf = False, False
    if result_class == "NORMAL":
        goods, new = renew_two(shop["goods"].copy(), fresh, bought)
    else:
        goods = shop_refresh_goods(bought, fresh)
        new = [good for good in goods if not good.get("_sold")]
    theme = roguelike_theme(route.theme_id)
    raise_prices(route, current, goods, new, renewals)
    discount_goods(theme, current["inventory"], new)
    if result_class == "BEST":
        items = theme["items"]
        relics = [good for good in new if items[good["itemId"]]["type"] == "RELIC"]
        count, price_rate = economy("shop.best_discount")
        for good in sample(relics, min(count, len(relics))):
            lower_price(good, price_rate)
    talents = roguelike_talent_ids(route.player_data, route.theme_id, current["game"])
    if rate := next((rate for talent, rate in TALENT_DISCOUNTS if talent in talents), None):
        for good in new:
            if random() < economy("shop.talent_discount_chance"):
                lower_price(good, rate)
    return goods


def resolve_shop_die(route, current, pending):
    if route.request_json.get("choice") != "LEAVE":
        route.response.update(result=1, error="Unknown Integrated Strategies dice action")
        return
    result = pending["content"]["dice"]["result"]
    events = current["player"]["pending"].copy()[1:]
    current["player"]["pending"] = events
    site = die_shop_site(route, current)
    shop = shop_content(events[0])
    result_class = dice_table()["diceEvents"][result["diceEventId"]]["diceResultClass"]
    done = route.refresh_state(site)["done"]
    shop["goods"] = renewed_goods(route, current, shop, result_class, site["bought"], done)
    shop.update(shop_refresh_fields(done, **REFRESH_RULE))
    current["player"]["pending"] = events
    cursor = current["player"]["cursor"]
    record_roguelike_fact(
        route.player_data, "dice_resolve", floor=cursor["zone"] - route.get_zone_idx(0) + 1,
        roll=result["diceRoll"], groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
    )
