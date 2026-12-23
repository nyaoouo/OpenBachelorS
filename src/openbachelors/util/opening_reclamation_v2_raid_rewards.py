from . import run_random as random
from .opening_reclamation_v2_economy import add_balance, material_destination


# Gold, its spread and energy drinks of every raid (PRTS 沙洲遗闻/敌袭记录).
_NORMAL, _STRONG, _CHIEF, _KING = (50, 4, 2), (75, 6, 2), (100, 8, 3), (125, 10, 4)
_ENCOUNTER = (50, 4, 3)
_ENCOUNTER_GROUPS = ("event_1", "event_2", "event_4")
_RALLY, _BIG_RALLY, _BIG_ELITE = (77, 7, 2), (100, 8, 3), (99, 11, 3)
# Thieves give back what they took.
_STOLEN = {"thief_group1": (233, 1), "thief_group2": (666, 2)}
_PAY = {
    **dict.fromkeys((f"normal_group{n}" for n in (1, 3, 5, 6, 8, 9)), _NORMAL),
    **dict.fromkeys((f"normal_group{n}" for n in (2, 7, 10, 11)), _STRONG),
    **dict.fromkeys(("normal_tutorial", *(f"normal_guide{n}" for n in range(1, 5))), (40, 4, 2)),
    **dict.fromkeys(("bandit_group1", "bandit_group2", "event_3"), _NORMAL),
    **dict.fromkeys(("bandit_group3", "bandit_group4", "event_1"), _STRONG),
    **dict.fromkeys(("event_2", "event_4"), _ENCOUNTER),
    **dict.fromkeys((f"elite_group{n}" for n in (1, 2, 3, 4, 5, 6, 7, 10)), _STRONG),
    **dict.fromkeys(("elite_group8", "elite_group9"), _BIG_ELITE),
    **dict.fromkeys(("rally_group1", "rally_group5"), _RALLY),
    **dict.fromkeys(("rally_group2", "rally_group3", "rally_group4"), _BIG_RALLY),
    **dict.fromkeys(("wilder_group", "slwazd_group", "dva_group"), _CHIEF),
    **dict.fromkeys(("pilot_group", "kodo_group", "ghking_group"), _KING),
}
_GOODS = {
    _CHIEF: {"sandbox_1_wood": 14, "sandbox_1_supermeat": 1},
    _KING: {"sandbox_1_wood": 20, "sandbox_1_supermeat": 2},
}
# 高台工事, 反应壁障, 都市风壁障 and 监视哨站, then 污浊泥沼 and 烟雾发射台.
_SMALL_FACILITIES = (10, 13, 8, 5)
_FACILITIES = {
    _CHIEF: ((_SMALL_FACILITIES, 3),),
    _KING: (((11, 14, 9, 6), 2), ((24, 26), 1)),
}
# PRTS names these extra drops only as likely, unlikely and very unlikely.
_FACILITY_CHANCE, _MEAT_CHANCE, _RARE_MEAT_CHANCE = 80, 10, 1


def _happens(chance):
    return random.random() * 100 < chance


def _raid_rewards(group):
    if group == "balloon_group":
        return {"sandbox_1_wheat": 15}
    if group == "crazy_crabs":
        return {"sandbox_1_gold": 50, "sandbox_1_crab": 20}
    if group in _STOLEN:
        gold, diamonds = _STOLEN[group]
        return {"sandbox_1_gold": gold, "sandbox_1_diamond": diamonds}
    pay = _PAY.get(group)
    if pay is None:
        return {}
    gold, spread, drinks = pay
    rewards = {"sandbox_1_gold": random.randint(gold - spread, gold + spread), "sandbox_1_stamina": drinks}
    rewards.update(_GOODS.get(pay, {}))
    for pool, count in _FACILITIES.get(pay, ()):
        rewards.update({f"sandbox_1_building_{number}": 1 for number in random.sample(pool, count)})
    if (group.startswith(("normal_", "bandit_", "elite_", "rally_")) or group in _ENCOUNTER_GROUPS) and _happens(_FACILITY_CHANCE):
        rewards[f"sandbox_1_building_{random.choice(_SMALL_FACILITIES)}"] = 1
    if _happens(_MEAT_CHANCE):
        rewards["sandbox_1_venison"] = random.choice((20, 30))
    if _happens(_RARE_MEAT_CHANCE):
        meat = random.choice(("sandbox_1_supermeat", "sandbox_1_ttlmeat"))
        rewards[meat] = rewards.get(meat, 0) + 2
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
