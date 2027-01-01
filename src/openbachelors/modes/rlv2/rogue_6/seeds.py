import random

from ...run_economy import economy
from .. import get_rlv2_manager
from ..game import roguelike_pending, roguelike_theme
from .goods_scrap import GOODS, SEED
from .move_scrap import VEHICLE_SCRAPS
from .passive_scrap import PASSIVE_SCRAPS
from .init_support import LEGACY_SUPPORT
from .scrap import (
    ADDON_PART, BLACKFLOW_SCRAP, add_scrap, scrap_catalogue, scrap_enrolled,
)
from ..items import apply_run_resource
from ....util.run_random import weighted_sample


BLACKFLOW_SCRAP_SHOP = 2097152
# Run progress: relics of the failed-run gift which wait for the first floor.
LEGACY_RELICS = "blackflowLegacyRelics"
# PRTS 引擎配件目录 lists purchase prices. The table's sellPrice is the resale value.
_SHOP_PRICES = {
    "G": {1: 4, 2: 4, 3: 4, 4: 8, 5: 6, 6: 12, 7: 12, 13: 6, 14: 6, 15: 4, 17: 8, 19: 6},
    "M": {1: 2, 2: 2, 3: 4, 4: 6, 5: 4, 6: 4, 7: 4, 8: 8, 9: 8, 10: 12, 13: 4, 14: 12, 15: 2, 16: 16},
    "P": {1: 4, 2: 4, 3: 4, 4: 8, 5: 8, 6: 8, 7: 4, 8: 4, 9: 8},
}


def _supported_scraps(groups):
    catalogue = scrap_catalogue()["scrapItemToType"]
    for kind, numbers in groups.items():
        for number in numbers:
            key = f"rogue_6_scrap_{kind}_{number:02d}"
            if key in catalogue and (kind == "G" or key in PASSIVE_SCRAPS or key in VEHICLE_SCRAPS):
                yield key, kind, number


def shop_prices():
    return {key: _SHOP_PRICES[kind][number] for key, kind, number in _supported_scraps(_SHOP_PRICES)}


def apply_goods(current, run, event, *, count=1, perfect=None, distance=0, frostcrystal_defeat=False):
    """Apply one accepted action. A shop visit already includes the non-battle node effect."""
    if BLACKFLOW_SCRAP not in run or type(count) is not int or count <= 0:
        return
    if "scrap" not in current["module"]:
        return
    progress = run[BLACKFLOW_SCRAP]
    scrap, player = current["module"]["scrap"], current["player"]
    inventory = scrap["inventory"]
    if event == "zone":
        zone = str(player["cursor"]["zone"])
        arrivals = progress.setdefault("seedZones", [])
        if zone not in arrivals:
            arrivals.append(zone)
            gifts = [
                good.zone_gift for _, item in inventory
                if (good := GOODS.get(item["id"])) is not None and good.zone_gift is not None
            ]
            for item_id in gifts:
                add_scrap(scrap, progress, item_id)
        return

    for slot, item in list(inventory):
        good = GOODS.get(item["id"])
        if good is None:
            continue
        gain = good.gains.get(event, 0) * count
        if event == "battle" and good.battle is not None:
            gain = good.battle(perfect, frostcrystal_defeat)
            if gain is None:
                del inventory[slot]
                continue
        if event == "move" and good.moved is not None:
            gain = good.moved(run, player, slot, distance)
        if gain:
            value = max(0, item["value"] + gain)
            item["value"] = value if good.value_cap is None else min(good.value_cap, value)


def _normal(current):
    game = current["game"]
    return game["mode"] == "NORMAL" and game["predefined"] is None


def _legacy_gifts():
    """{legacy id: (kind, value)}: an item type and count, "RELIC" and (id, grades), or a 行动奖励 extra."""
    theme = roguelike_theme("rogue_6")
    gifts = {}
    for key, info in theme["legacyItems"]:
        if key not in theme["relics"]:
            continue
        buffs = theme["relics"][key]["buffs"]
        if len(buffs) != 1:
            continue
        fields = {field["key"]: field for _, field in buffs[0]["blackboard"]}
        if buffs[0]["key"] == "init_support_multi_chance":
            gifts[key] = (None, int(fields["add"]["value"]))
        elif buffs[0]["key"] == "force_add_choice":
            gifts[key] = (fields["choice_id"]["valueStr"], 0)
        elif buffs[0]["key"] == "init_mode_relic":
            grades = tuple(int(grade) for grade in fields["cond_mode_grade"]["valueStr"].split(","))
            gifts[key] = ("RELIC", (fields["id"]["valueStr"], grades))
        if buffs[0]["key"] != "init_gift":
            continue
        item = fields["id"]["valueStr"]
        kind = theme["items"][item]["type"]
        if kind in ("GOLD", "POPULATION"):
            gifts[key] = (kind, int(fields["count"]["value"]))
    return gifts


def consume_legacy(current, run, record):
    if not _normal(current) or run.get("legacyHarvested"):
        return []
    run["legacyHarvested"] = True
    if "legacy" not in record or not record["legacy"]:
        return []
    gifts = _legacy_gifts()
    stored = record["legacy"].copy()
    used = [key for key in stored if key in gifts]
    more, options = 0, []
    for key in used:
        kind, value = gifts[key]
        if kind in ("GOLD", "POPULATION"):
            apply_run_resource(current["player"]["property"], kind, value)
        elif kind == "RELIC":
            # On another grade the gift is used up without the relic (PRTS).
            relic_id, grades = value
            if current["game"]["modeGrade"] in grades:
                run[LEGACY_RELICS] = [relic_id]
        elif kind is None:
            more += value
        else:
            options.append(kind)
    if more or options:
        run[LEGACY_SUPPORT] = [more, options]
    if used:
        record["legacy"] = [key for key in stored if key not in gifts]
    return used


def keep_failed_gift(player_data, brief, started):
    """A lost run on a low 保密等级 leaves a gift for the next run."""
    if not started or brief["success"] or brief["mode"] != "NORMAL" or brief["predefined"]:
        return
    rows = get_rlv2_manager(player_data, {}, {}).get_difficulty_buff_lst(brief["modeGrade"])
    gifts = []
    for row in rows:
        if row["key"] != "game_settle_reward":
            continue
        fields = {field["key"]: field for field in row["blackboard"].copy()}
        if not fields["is_success"]["value"]:
            gifts.append(fields["id"]["valueStr"])
    if not gifts:
        return
    record = player_data["rlv2"]["outer"]["rogue_6"]["record"]
    held = record["legacy"].copy() if "legacy" in record and record["legacy"] else []
    record["legacy"] = [*held, *(gift for gift in gifts if gift not in held)]


def identify_seeds(current, run, count, *, node_id, secret_shop, record=None):
    if not secret_shop or type(count) is not int or count < 1:
        return
    player = current["player"]
    cursor = player["cursor"]
    zone = cursor["zone"]
    if (
        player["state"] != "PENDING"
        or roguelike_pending(current, "SHOP") is None
        or BLACKFLOW_SCRAP not in run or "scrap" not in current["module"]
    ):
        return
    nodes = current["map"]["zones"][str(zone)]["nodes"]
    if (
        node_id not in nodes or nodes[node_id]["type"] != BLACKFLOW_SCRAP_SHOP
        or cursor["position"] is None or cursor["position"].copy() != nodes[node_id]["pos"].copy()
    ):
        return
    progress = run[BLACKFLOW_SCRAP]
    scrap = current["module"]["scrap"]
    inventory = scrap["inventory"]
    seeds = [slot for slot, item in inventory if item["id"] == SEED and item["instId"] == slot]
    if len(seeds) < count:
        return
    spent = seeds[:count]
    legacy = record["legacy"].copy() if record is not None and "legacy" in record and record["legacy"] else []
    gifts = _legacy_gifts() if _normal(current) and record is not None else {}
    start = current["game"]["start"]
    with_addon = scrap_enrolled(ADDON_PART, start)
    counts = economy("parts.seed_addon_weights") if with_addon else economy("parts.seed_weights")
    parts = scrap_catalogue()["scrapItemToType"]
    candidates = [key for key in counts if key in parts and scrap_enrolled(key, start)]
    response = {"scrap": [], "legacy": []}
    for slot in spent:
        available = [key for key in gifts if key not in legacy]
        weights = {key: counts[key] for key in (*candidates, *available) if key in counts}
        item = weighted_sample(random.Random(f"{run['map_seed']}:seed:{slot}"), weights)[0]
        if item in gifts:
            legacy.append(item)
        response["legacy" if item in gifts else "scrap"].append({"sub": 0, "id": item, "count": 1})

    for slot in spent:
        del inventory[slot]
    for reward in response["scrap"]:
        add_scrap(scrap, progress, reward["id"])
    if response["legacy"]:
        record["legacy"] = legacy
        run["legacyHarvested"] = True
        if "rogue_6_outbuff_61" in run.get("blackflowLifeGame", ()):
            apply_run_resource(player["property"], "GOLD", 2 * len(response["legacy"]))
    progress["identified"] = progress.get("identified", 0) + count
    return {"response": response, "spent": spent}
