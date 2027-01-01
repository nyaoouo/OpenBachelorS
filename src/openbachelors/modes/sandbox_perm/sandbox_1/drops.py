from collections import Counter

from ....util import run_random as random
from ...run_economy import economy
from .economy import add_balance, material_destination
from .layout import is_broken
from .missions import random_pool
from .rift_registry import variant_rift


_SHRUB = "trap_414_vegetation"
# A wounded bird leaves its gift once it is healed.
_CHESTS = {
    "trap_416_gtreasure": "buried", "trap_481_gtreasureb": "buried", "trap_422_streasure": "thorny",
    "trap_441_xbmgbird": "bird",
}
_SEASONINGS = tuple(f"sandbox_1_{name}" for name in ("egg", "mushroom", "peper", "sugar", "horn"))
_SALVAGE = tuple(f"sandbox_1_building_{number}" for number in (5, 8, 13))


def _shrub_items(detail, stage_id, count):
    stages = detail["rewardConfigData"]["stageRewardDict"]
    if stage_id not in stages:
        return
    seasonings = economy("shrub.seasoning_weights")
    pool = [row["rewardItem"] for row in stages[stage_id]["rewardList"].copy() if row["rewardItem"] in seasonings]
    weights = [seasonings[item] for item in pool]
    for _ in range(count):
        water = random.random() < economy("shrub.water_chance")
        yield detail["basicConst"]["specialMatWater"] if water else random.choices(pool, weights)[0]


def add_broken_drops(detail, stage, output):
    """Pay the shrubs and chests that were broken and the birds that were healed in this battle."""
    broken = Counter(
        row["key"]["entityId"] for row in output.get("entityStatus") or ()
        if (row["key"]["entityId"] == _SHRUB or row["key"]["entityId"] in _CHESTS)
        and row["value"].get("isDead") and not is_broken(stage, row["key"])
    )
    if not broken:
        return output
    drops = Counter(output.get("entityDroppedThisLevel") or {})
    drops.update(_shrub_items(detail, stage["id"], broken.pop(_SHRUB, 0)))
    for chest in broken.elements():
        kind = _CHESTS[chest]
        for goods, weights in zip(economy("chest.goods")[kind], economy("chest.goods_weights")[kind], strict=True):
            (item, count), = random.choices(goods, weights)
            drops[f"sandbox_1_{item}"] += count
    return {**output, "entityDroppedThisLevel": dict(drops)}


def pay_battle_bonus(theme, detail, *, rift=None):
    """Pay the gold of a won battle and what the owned special items add to it."""
    crafts = theme["bag"]["craft"].copy() if "craft" in theme["bag"] else []
    gold = detail["basicConst"]["goldItemId"]
    rewards = Counter({gold: random.choice(economy("battle.gold"))})
    draws = {
        "sandbox_1_craft_5": lambda: (random.choice(_SEASONINGS), economy("keepsake.seasonings")),
        "sandbox_1_craft_6": lambda: (random.choice(_SALVAGE), 1),
        "sandbox_1_craft_7": lambda: (gold, random.choice(economy("keepsake.gold"))),
        "sandbox_1_craft_8": lambda: (random.choice(random_pool(detail, "随机支援道具")), 1),
    }
    for craft, draw in draws.items():
        if craft in crafts and random.random() * 100 < economy("keepsake.percent"):
            item, count = draw()
            rewards[item] += count
    if rift and random.random() < economy("rift.drop_chance"):
        drops = economy("rift.drops")
        entry = variant_rift(rift.get("rift"))
        pool = drops["common"] + (drops["hunt"] if entry and entry.hunting else ())
        rewards["sandbox_1_" + random.choice(pool)] += 1
    coins = theme["bank"]["coin"]
    for item, count in rewards.items():
        balance = coins if item in (gold, "sandbox_1_dimensioncoin") else material_destination(theme, item)
        add_balance(balance, item, count)
    return [{"id": item, "count": count} for item, count in rewards.items()]
