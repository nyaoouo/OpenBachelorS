"""act12side 多索雷斯假日: the medal of the charms held."""
from .base import Mechanic


TEMPLATES = frozenset({"CharmUnlock"})


def qualifying_medals(player_data, suite):
    charms = player_data["charm"]["charms"]
    qualified = set()
    for rule in suite.medals:
        if rule["template"] not in TEMPLATES:
            continue
        charm_ids, count = rule["unlockParam"].copy()
        held = sum(1 for charm_id in set(charm_ids.split(";")) if charm_id in charms and charms[charm_id] >= 1)
        if 0 < int(count) <= held:
            qualified.add(rule["medalId"])
    return qualified


ENTRY = Mechanic(
    id="act12side", keys=("permanent_sidestory_9_Dossoles_Holiday",),
    templates=TEMPLATES, qualifying_medals=qualifying_medals,
)
