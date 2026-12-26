from ....util import run_random as random
from ...run_economy import economy
from .economy import add_balance, material_destination


_ENCOUNTER_GROUPS = ("event_1", "event_2", "event_4")
# The class of every group, which names its row of `raid.pay`.
_CLASSES = {
    **dict.fromkeys((f"normal_group{n}" for n in (1, 3, 5, 6, 8, 9)), "normal"),
    **dict.fromkeys((f"normal_group{n}" for n in (2, 7, 10, 11)), "strong"),
    **dict.fromkeys(("normal_tutorial", *(f"normal_guide{n}" for n in range(1, 5))), "guide"),
    **dict.fromkeys(("bandit_group1", "bandit_group2", "event_3"), "normal"),
    **dict.fromkeys(("bandit_group3", "bandit_group4", "event_1"), "strong"),
    **dict.fromkeys(("event_2", "event_4"), "encounter"),
    **dict.fromkeys((f"elite_group{n}" for n in (1, 2, 3, 4, 5, 6, 7, 10)), "strong"),
    **dict.fromkeys(("elite_group8", "elite_group9"), "big_elite"),
    **dict.fromkeys(("rally_group1", "rally_group5"), "rally"),
    **dict.fromkeys(("rally_group2", "rally_group3", "rally_group4"), "big_rally"),
    **dict.fromkeys(("wilder_group", "slwazd_group", "dva_group"), "chief"),
    **dict.fromkeys(("pilot_group", "kodo_group", "ghking_group"), "king"),
}
# small: 高台工事, 反应壁障, 都市风壁障 and 监视哨站; strong: their next level; trick: 污浊泥沼 and 烟雾发射台.
_FACILITIES = {"small": (10, 13, 8, 5), "strong": (11, 14, 9, 6), "trick": (24, 26)}


def _happens(chance):
    return random.random() * 100 < chance


def _raid_rewards(group):
    if goods := economy("raid.fixed_goods").get(group):
        return {f"sandbox_1_{item}": count for item, count in goods.items()}
    if thieves := economy("raid.thieves").get(group):
        _, gold, diamonds = thieves
        return {"sandbox_1_gold": gold, "sandbox_1_diamond": diamonds}
    kind = _CLASSES.get(group)
    if kind is None:
        return {}
    gold, spread, drinks = economy("raid.pay")[kind]
    rewards = {"sandbox_1_gold": random.randint(gold - spread, gold + spread), "sandbox_1_stamina": drinks}
    rewards.update({f"sandbox_1_{item}": count for item, count in economy("raid.goods").get(kind, {}).items()})
    for pool, count in economy("raid.facilities").get(kind, {}).items():
        rewards.update({f"sandbox_1_building_{number}": 1 for number in random.sample(_FACILITIES[pool], count)})
    if (group.startswith(("normal_", "bandit_", "elite_", "rally_")) or group in _ENCOUNTER_GROUPS) and _happens(economy("raid.facility_percent")):
        rewards[f"sandbox_1_building_{random.choice(_FACILITIES["small"])}"] = 1
    if _happens(economy("raid.meat_percent")):
        rewards["sandbox_1_venison"] = random.choice(economy("raid.meat"))
    if _happens(economy("raid.rare_meat_percent")):
        meat = random.choice(("sandbox_1_supermeat", "sandbox_1_ttlmeat"))
        rewards[meat] = rewards.get(meat, 0) + economy("raid.rare_meat")
    return rewards


def pay_raid_rewards(theme, groups):
    """Pay for the raids that this battle finished off."""
    paid = []
    for group in groups:
        for item, count in _raid_rewards(group).items():
            if item == "sandbox_1_stamina":
                theme["cook"]["drink"] += count
            else:
                wallet = theme["bank"]["coin"] if item == "sandbox_1_gold" else material_destination(theme, item)
                add_balance(wallet, item, count)
            paid.append({"id": item, "count": count})
    return paid
