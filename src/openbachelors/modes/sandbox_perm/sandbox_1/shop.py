from ....util import run_random as random


_SIZE_TECHS = (("sandbox_1_tech_33", "xlarge"), ("sandbox_1_tech_32", "large"))
_DISCOUNT_TECH = "sandbox_1_tech_34"
_VOUCHER = "sandbox_1_craft_9"
_DISCOUNT_CHANCE = 10
_VOUCHER_CHANCE = 20


def _step(level, *steps):
    """The last pool whose base level is reached."""
    return next((pool for limit, pool in reversed(steps) if level >= limit), None)


def _goods_pools(level, techs, racing):
    """One official goods pool per slot; which pools a base level offers is a local rule."""
    building = _step(level, (0, "building_t1_1"), (5, "building_t2_1"))
    rare_building = _step(level, (0, "building_t2_1"), (6, "building_t3_1"), (7, "building_t4_1"))
    gold = [
        _step(level, (0, "wood_30"), (4, "wood_50")),
        _step(level, (0, "water_20"), (4, "water_30")),
        _step(level, (0, "stone_15"), (4, "stone_25")),
        _step(level, (3, "iron_5"), (4, "iron_10"), (6, "iron_15")),
        _step(level, (4, "diamond_2")),
        _step(level, (0, "foodmat_t1_10"), (4, "foodmat_t1t2_10"), (6, "foodmat_t2_10")),
        building if "sandbox_1_tech_35" in techs else None,
        "food_2" if "sandbox_1_tech_36" in techs else None,
        "slugitem_20" if racing else None,
    ]
    crystal = [
        random.choice(("wood_50", "stone_25", "iron_15", "diamond_5")),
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
        chance = _VOUCHER_CHANCE if _VOUCHER in crafts else _DISCOUNT_CHANCE
    pools = {}
    for _, row in detail["shopGoodData"]:
        pools.setdefault(row["itemPoolId"], []).append(row)
    slots = []
    for currency, pool in _goods_pools(level, techs, racing):
        rows = pools[f"{currency}_{size}_{pool}"]
        row, = random.choices(rows, [good["weight"] for good in rows])
        share = random.choice((80, 90)) if random.random() * 100 < chance else 100
        slots.append({
            "goodId": row["goodId"], "stock": row["stock"], "sortId": len(slots),
            "oriPrice": row["value"], "nowPrice": max(1, row["value"] * share // 100),
        })
    return slots
