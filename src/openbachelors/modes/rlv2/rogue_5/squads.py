from random import Random

from ..game import roguelike_theme
from ..items import available_run_relics, immediate_reward_tickets


THEME = "rogue_5"
# The table names these pools without contents; each is read as the relics of one rarity.
SQUAD_RELIC_POOLS = {
    "pool_sacrifice_n": "NORMAL", "pool_sacrifice_r_band_23_16": "RARE", "pool_sacrifice_sr": "SUPER_RARE",
}


def squad_fields(current, kind):
    theme = roguelike_theme(THEME)
    for _, item in current["inventory"]["relic"]:
        item_id = item["id"]
        if item_id not in theme["items"] or theme["items"][item_id]["type"] != "BAND":
            continue
        for _, buff in theme["relics"][item_id]["buffs"]:
            if buff["key"] == kind:
                yield {field["key"]: field for _, field in buff["blackboard"]}


def squad_relic(current, pool_id, key):
    """A relic of the pool's rarity, any relic when none of it is left, else None."""
    theme = roguelike_theme(THEME)
    # No event is pending to open a ticket from, so relics that grant one are left out.
    pool = [
        (item_id, rarity)
        for item_id, rarity in available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
        if not immediate_reward_tickets(theme, item_id)
    ]
    matching = [item_id for item_id, rarity in pool if rarity == SQUAD_RELIC_POOLS.get(pool_id)]
    matching = matching or [item_id for item_id, _ in pool]
    return Random(key).choice(matching) if matching else None


def apply_merchant_discount(current, goods, coin_rows, *, rounded=int):
    """The discounts of the squad and of the thrown coins; the better one counts."""
    discounts = {}
    for fields in (*squad_fields(current, "shop_discount_rarity"), *coin_rows):
        key = fields["id"]["valueStr"], fields["rarity"]["valueStr"]
        discounts[key] = min(discounts.get(key, 0), fields["up"]["value"])
    if not discounts:
        return
    theme = roguelike_theme(THEME)
    for good in goods:
        rarity = theme["items"][good["itemId"]]["rarity"]
        if (discount := discounts.get((good["priceId"], rarity))) is not None:
            good["priceCount"] = rounded(good["origCost"] * (1 + discount))
            good["displayPriceChg"] = good["priceCount"] != good["origCost"]
