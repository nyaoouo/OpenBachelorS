import random
from copy import deepcopy

from .opening_roguelike import opening_roguelike_pending, opening_roguelike_theme
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_blackflow_passive_scrap import PASSIVE_SCRAPS
from .opening_roguelike_blackflow_scrap import (
    BLACKFLOW_SCRAP, BLACKFLOW_SUPPORTED_SCRAPS, add_blackflow_scrap, scrap_catalogue,
)
from .opening_roguelike_items import apply_run_resource


BLACKFLOW_SCRAP_SHOP = 2097152
_SEED = "rogue_6_scrap_G_01"
_POD = "rogue_6_scrap_G_19"
_VALUE_GAINS = {
    "battle": {"rogue_6_scrap_G_02": 2, "rogue_6_scrap_G_17": 6},
    "reveal": {"rogue_6_scrap_G_03": 1},
    "recruit": {"rogue_6_scrap_G_04": 3},
    "nonbattle": {"rogue_6_scrap_G_15": 2},
    "shop": {"rogue_6_scrap_G_15": 2, "rogue_6_scrap_G_18": 10},
}
# PRTS 引擎配件目录 lists purchase prices. The table's sellPrice is the resale value.
_SHOP_PRICES = {
    "G": {1: 4, 2: 4, 3: 4, 4: 8, 5: 6, 6: 12, 7: 12, 13: 6, 14: 6, 15: 4, 17: 8, 19: 6},
    "M": {1: 2, 2: 2, 3: 4, 4: 6, 5: 4, 6: 4, 7: 4, 8: 8, 9: 8, 10: 12, 13: 4, 14: 12, 15: 2, 16: 16},
    "P": {1: 4, 2: 4, 3: 4, 4: 8, 5: 8, 6: 8, 7: 4, 8: 4, 9: 8},
}
_SEED_DROPS = {
    "G": (3, 4, 5, 6, 9, 10, 16, 17, 18),
    "M": (4, 7, 8, 9, 10, 11, 12, 13, 14, 16),
    "P": tuple(_SHOP_PRICES["P"]),
}


def place_blackflow_scrap_shop(zone, floor, node_index):
    if floor not in (2, 3, 4) or zone["id"] != f"zone_{floor}":
        return
    nodes = zone["nodes"]
    key = node_index(3, 3)
    if key in nodes:
        return nodes[key] if nodes[key]["type"] == BLACKFLOW_SCRAP_SHOP else None
    shop, exit_node = nodes.get(node_index(2, 0)), nodes.get(node_index(4, 0))
    if not shop or not exit_node:
        return
    position = {"x": 3, "y": 3}
    for row in (0, 1, 2):
        other = nodes.get(node_index(2, row))
        if other is not None and (row == 0 or "stage" in other):
            other["next"].append(position)
    nodes[key] = {
        "index": key, "pos": position, "type": BLACKFLOW_SCRAP_SHOP,
        "next": [exit_node["pos"], shop["pos"]],
    }
    return nodes[key]


def _supported_scraps(groups):
    catalogue = scrap_catalogue()["scrapItemToType"]
    for kind, numbers in groups.items():
        for number in numbers:
            key = f"rogue_6_scrap_{kind}_{number:02d}"
            if key in catalogue and (kind == "G" or key in PASSIVE_SCRAPS or key in BLACKFLOW_SUPPORTED_SCRAPS):
                yield key, kind, number


def blackflow_shop_prices():
    return {key: _SHOP_PRICES[kind][number] for key, kind, number in _supported_scraps(_SHOP_PRICES)}


def _expanded(run):
    return run.get(BLACKFLOW_RULES, {}).get("layoutVersion") == 2


def apply_blackflow_goods(current, run, event, *, count=1, perfect=None, distance=0, frostcrystal_defeat=False):
    """Apply one accepted action. A shop visit already includes the non-battle node effect."""
    if not _expanded(run) or BLACKFLOW_SCRAP not in run or type(count) is not int or count <= 0:
        return
    if current["game"]["theme"] != "rogue_6" or "scrap" not in current["module"]:
        return
    progress = run[BLACKFLOW_SCRAP]
    scrap, player = current["module"]["scrap"], current["player"]
    inventory = scrap["inventory"]
    if event == "zone":
        zone = str(player["cursor"]["zone"])
        arrivals = progress.setdefault("seedZones", [])
        if zone not in arrivals:
            arrivals.append(zone)
            pods = sum(item["id"] == _POD for _, item in inventory)
            for _ in range(min(pods, scrap["limit"] - len(inventory))):
                add_blackflow_scrap(scrap, progress, _SEED)
        return

    gains = _VALUE_GAINS.get(event, {})
    for slot, item in list(inventory):
        key = item["id"]
        gain = gains.get(key, 0) * count
        if event == "battle" and key == "rogue_6_scrap_G_06":
            if perfect is False or frostcrystal_defeat:
                del inventory[slot]
                continue
            if perfect is True:
                gain = 4
        if event == "move":
            if key == "rogue_6_scrap_G_05":
                rng = random.Random(f"{run['map_seed']}:{slot}:{len(player['trace'])}:wave")
                gain = rng.choice((-6, 8))
            elif key == "rogue_6_scrap_G_10":
                gain = -2
            elif key == "rogue_6_scrap_G_14" and player["property"]["gold"] > 0:
                player["property"]["gold"] -= 1
                gain = 3
            elif key == "rogue_6_scrap_G_16":
                gain = max(0, distance)
        if gain:
            value = max(0, item["value"] + gain)
            item["value"] = min(999, value) if key == "rogue_6_scrap_G_05" else value


def _normal(current):
    game = current["game"]
    return game["theme"] == "rogue_6" and game["mode"] == "NORMAL" and game["predefined"] is None


def _legacy_gifts():
    # Only init_gift rows have a supported payout without the optional initial-support choice.
    theme = opening_roguelike_theme("rogue_6")
    gifts = {}
    for key, info in theme["legacyItems"]:
        if info["hideLegacyItem"] or key not in theme["relics"]:
            continue
        buffs = theme["relics"][key]["buffs"]
        if len(buffs) != 1 or buffs[0]["key"] != "init_gift":
            continue
        fields = {field["key"]: field for _, field in buffs[0]["blackboard"]}
        item = fields["id"]["valueStr"]
        kind = theme["items"][item]["type"]
        if kind in ("GOLD", "POPULATION"):
            gifts[key] = (kind, int(fields["count"]["value"]))
    return gifts


def consume_blackflow_legacy(current, run, record):
    if not _expanded(run) or not _normal(current) or run.get("legacyHarvested"):
        return []
    run["legacyHarvested"] = True
    if "legacy" not in record or not record["legacy"]:
        return []
    gifts = _legacy_gifts()
    stored = record["legacy"].copy()
    used = [key for key in stored if key in gifts]
    for key in used:
        kind, count = gifts[key]
        apply_run_resource(current["player"]["property"], kind, count)
    if used:
        record["legacy"] = [key for key in stored if key not in gifts]
    return used


def identify_blackflow_seeds(current, run, count, *, node_id, secret_shop, seq=None, record=None):
    if not _expanded(run) or not secret_shop or type(count) is not int or count < 1:
        return
    player = current["player"]
    cursor = player["cursor"]
    zone = cursor["zone"]
    if (
        current["game"]["theme"] != "rogue_6" or player["state"] != "PENDING"
        or opening_roguelike_pending(current, "SHOP") is None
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
    request = {"zone": zone, "node": node_id, "count": count}
    # Only a transport sequence identifies a retry. Consecutive equal-size batches are distinct.
    replay_key = str(seq) if seq not in (None, "") else None
    saved = progress.get("seedReceipts", {}).get(replay_key)
    if saved is not None:
        if saved["request"] == request:
            return {**deepcopy(saved["result"]), "replayed": True}
        return

    scrap = current["module"]["scrap"]
    inventory = scrap["inventory"]
    seeds = [slot for slot, item in inventory if item["id"] == _SEED and item["instId"] == slot]
    if len(seeds) < count or len(inventory) > scrap["limit"]:
        return
    spent = seeds[:count]
    legacy = record["legacy"].copy() if record is not None and "legacy" in record and record["legacy"] else []
    gifts = _legacy_gifts() if _normal(current) and record is not None else {}
    candidates = [key for key, _, _ in _supported_scraps(_SEED_DROPS)]
    if not candidates:
        return
    response = {"scrap": [], "legacy": []}
    # Each identified seed releases one slot. Every candidate produces at most one scrap.
    for slot in spent:
        available = [key for key in gifts if key not in legacy]
        item = random.Random(f"{run['map_seed']}:seed:{slot}").choice(candidates + available)
        if item in gifts:
            legacy.append(item)
        response["legacy" if item in gifts else "scrap"].append({"sub": 0, "id": item, "count": 1})

    for slot in spent:
        del inventory[slot]
    for reward in response["scrap"]:
        if add_blackflow_scrap(scrap, progress, reward["id"]) is None:
            raise RuntimeError("Blackflow seed output lost its inventory slot")
    if response["legacy"]:
        record["legacy"] = legacy
        run["legacyHarvested"] = True
        if "rogue_6_outbuff_61" in run.get("blackflowLifeGame", ()):
            apply_run_resource(player["property"], "GOLD", 2 * len(response["legacy"]))
    progress["identified"] = progress.get("identified", 0) + count
    result = {"response": response, "spent": spent, "replayed": False}
    if replay_key is not None:
        progress.setdefault("seedReceipts", {})[replay_key] = {"request": request, "result": deepcopy(result)}
    return result
