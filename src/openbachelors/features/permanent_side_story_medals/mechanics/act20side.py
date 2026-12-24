"""act20side 理想城：长夏狂欢季: the medal of the car accessories held."""
from .base import Mechanic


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


ENTRY = Mechanic(
    id="act20side", keys=("permanent_sidestory_16_Summer_Carnival_City",),
    templates=TEMPLATES, qualifying_medals=qualifying_medals,
)
