from ....util import run_random as random
from ...run_economy import economy


_SIZE_TECHS = (("sandbox_1_tech_33", "xlarge"), ("sandbox_1_tech_32", "large"))
_DISCOUNT_TECH = "sandbox_1_tech_34"
_VOUCHER = "sandbox_1_craft_9"


def _pool(level, goods):
    """The last pool of these goods whose base level is reached."""
    return next((pool for limit, pool in reversed(economy("shop.pools")[goods].items()) if level >= limit), None)


def _goods_pools(level, techs, racing):
    """One official goods pool per slot."""
    rare_building = _pool(level, "rare_building")
    gold = [
        *(_pool(level, goods) for goods in ("wood", "water", "stone", "iron", "diamond", "foodmat")),
        _pool(level, "building") if "sandbox_1_tech_35" in techs else None,
        "food_2" if "sandbox_1_tech_36" in techs else None,
        "slugitem_20" if racing else None,
    ]
    crystal = [
        random.choice(economy("shop.crystal_pools")),
        rare_building if "sandbox_1_tech_37" in techs else None,
        rare_building if "sandbox_1_tech_38" in techs else None,
    ]
    return [("gold", pool) for pool in gold if pool] + [("dim", pool) for pool in crystal if pool]


def restock_days(day, interval):
    """Days until new goods arrive, which the client shows."""
    return interval - (day - 1) % interval


def shop_slots(detail, theme, level):
    """Draw the goods of one week."""
    techs = theme["tech"]["unlock"].copy() if "tech" in theme and theme["tech"] else []
    crafts = theme["bag"]["craft"].copy() if "bag" in theme and "craft" in theme["bag"] else []
    racing = "racing" in theme and theme["racing"] and theme["racing"]["unlock"]
    size = next((name for tech, name in _SIZE_TECHS if tech in techs), "common")
    chance = 0
    if _DISCOUNT_TECH in techs:
        chance = economy("shop.voucher_percent") if _VOUCHER in crafts else economy("shop.discount_percent")
    pools = {}
    for _, row in detail["shopGoodData"]:
        pools.setdefault(row["itemPoolId"], []).append(row)
    slots = []
    for currency, pool in _goods_pools(level, techs, racing):
        rows = pools[f"{currency}_{size}_{pool}"]
        row, = random.choices(rows, [good["weight"] for good in rows])
        share = random.choice(economy("shop.discount_shares")) if random.random() * 100 < chance else 100
        slots.append({
            "goodId": row["goodId"], "stock": row["stock"], "sortId": len(slots),
            "oriPrice": row["value"], "nowPrice": max(1, row["value"] * share // 100),
        })
    return slots
