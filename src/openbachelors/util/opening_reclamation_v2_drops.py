from collections import Counter

from . import run_random as random
from .opening_reclamation_v2_economy import add_balance, material_destination
from .opening_reclamation_v2_layout import is_broken
from .opening_reclamation_v2_missions import random_pool


_SHRUB = "trap_414_vegetation"
_WATER_OR_WOOD = ((("water", 4), 1), (("water", 7), 1), (("wood", 5), 1))
# Every chest leaves one entry of each row; "rare" and "very rare" entries have weight 1 against 9 and 49.
_BURIED = (
    ((("gold", 50), 9), (("gold", 100), 1)), _WATER_OR_WOOD,
    ((("wheat", 3), 48), (("supermeat", 1), 1), (("ttlmeat", 1), 1)),
)
_THORNY = (
    ((("gold", 75), 9), (("gold", 150), 1)), ((("stone", 5), 1),), _WATER_OR_WOOD,
    ((("venison", 3), 8), (("supermeat", 1), 1), (("ttlmeat", 1), 1)),
)
# A wounded bird leaves its gift once it is healed.
_BIRD = tuple(((entry, 1),) for entry in (("gold", 50), ("water", 4), ("wheat", 5)))
_CHESTS = {
    "trap_416_gtreasure": _BURIED, "trap_481_gtreasureb": _BURIED, "trap_422_streasure": _THORNY,
    "trap_441_xbmgbird": _BIRD,
}
_SEASONINGS = tuple(f"sandbox_1_{name}" for name in ("egg", "mushroom", "peper", "sugar", "horn"))
_CONDIMENT = "sandbox_1_condiment"
_WEIGHTS = {**dict.fromkeys(_SEASONINGS, 5), _CONDIMENT: 1}
_ITEM_CHANCE = 25
_CLEAR_GOLD = (1, 2, 3)
_EXTRA_GOLD = (5, 11, 12, 13)
_SALVAGE = tuple(f"sandbox_1_building_{number}" for number in (5, 8, 13))


def _shrub_items(detail, stage_id, count):
    stages = detail["rewardConfigData"]["stageRewardDict"]
    if stage_id not in stages:
        return
    pool = [row["rewardItem"] for row in stages[stage_id]["rewardList"].copy() if row["rewardItem"] in _WEIGHTS]
    weights = [_WEIGHTS[item] for item in pool]
    for _ in range(count):
        water = random.random() < 0.5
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
        for row in _CHESTS[chest]:
            (item, count), = random.choices([entry for entry, _ in row], [weight for _, weight in row])
            drops[f"sandbox_1_{item}"] += count
    return {**output, "entityDroppedThisLevel": dict(drops)}


def pay_battle_bonus(theme, detail):
    """Pay the gold of a won battle and what the owned special items add to it."""
    crafts = theme["bag"]["craft"].copy() if "craft" in theme["bag"] else []
    gold = detail["basicConst"]["goldItemId"]
    rewards = Counter({gold: random.choice(_CLEAR_GOLD)})
    draws = {
        "sandbox_1_craft_5": lambda: (random.choice(_SEASONINGS), 5),
        "sandbox_1_craft_6": lambda: (random.choice(_SALVAGE), 1),
        "sandbox_1_craft_7": lambda: (gold, random.choice(_EXTRA_GOLD)),
        "sandbox_1_craft_8": lambda: (random.choice(random_pool(detail, "随机支援道具")), 1),
    }
    for craft, draw in draws.items():
        if craft in crafts and random.random() * 100 < _ITEM_CHANCE:
            item, count = draw()
            rewards[item] += count
    for item, count in rewards.items():
        add_balance(theme["bank"]["coin"] if item == gold else material_destination(theme, item), item, count)
    return [{"id": item, "count": count} for item, count in rewards.items()]
