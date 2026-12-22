TEMPLATES = frozenset({"GainCarAccessories"})


def qualifying_medals(player_data, suite):
    accessories = player_data["car"]["accessories"]
    qualified = set()
    for rule in suite.medals:
        if rule["template"] not in TEMPLATES:
            continue
        accessory_ids, count = rule["unlockParam"].copy()
        held = sum(
            1 for accessory_id in set(accessory_ids.split(";"))
            if accessory_id in accessories and accessories[accessory_id]["num"] >= 1
        )
        if 0 < int(count) <= held:
            qualified.add(rule["medalId"])
    return qualified
