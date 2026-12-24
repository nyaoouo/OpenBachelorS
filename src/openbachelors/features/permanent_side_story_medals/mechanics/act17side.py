"""act17side 愚人号: the medal that counts the techs activated on its map."""
from ....stages.deep_sea import GROUP_ID, TECH_ACTIVED, deep_sea_tables
from ._evidence import map_evidence
from .base import Mechanic


TEMPLATES = frozenset({"ActivityTechTreeActive"})


def _active(row):
    return isinstance(row, dict) and row.get("state") == TECH_ACTIVED


def qualifying_medals(player_data, suite):
    evidence = map_evidence(player_data, "deepSea")
    if evidence is None:
        return set()
    state, base = evidence
    techs, base_techs = state.get("techTrees"), base.get("techTrees", {})
    if not isinstance(techs, dict) or not isinstance(base_techs, dict):
        return set()

    activated = {
        tech_id for tech_id in deep_sea_tables()["tech_defaults"]
        if not _active(base_techs.get(tech_id)) and _active(techs.get(tech_id))
    }
    qualified = set()
    for rule in suite.medals:
        if rule["template"] not in TEMPLATES:
            continue
        tech_ids, target = rule["unlockParam"].copy()
        if 0 < int(target) <= len(set(tech_ids.split(";")) & activated):
            qualified.add(rule["medalId"])
    return qualified


ENTRY = Mechanic(
    id="act17side", keys=(GROUP_ID,),
    templates=TEMPLATES, qualifying_medals=qualifying_medals,
)
