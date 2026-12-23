from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_reclamation_v2_progress import record_v2_achievement


BLOCK_UPGRADES = "opening_reclamation_v2_block_upgrades"
_UPGRADE_GOAL = 2
# Home, outpost, market, both camps and racing blocks cannot be upgraded in the client.
_FIXED_TYPES = (1, 2, 13, 14, 15, 17)


def block_upgrades(detail, node, stage):
    """Upgrades of a block, counted like the client: standing facilities by tag and rarity."""
    if node["type"] in _FIXED_TYPES or "building" not in stage:
        return []
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    traps = detail["itemTrapData"]
    keys = [row["key"] for row in stage["building"].copy() if row["key"] in traps]
    return [
        upgrade for upgrade, rule in detail["nodeUpgradeData"]
        if rule["itemCnt"] <= sum(
            traps[key]["itemTag"] == rule["itemTag"] and items[key]["itemRarity"] >= rule["itemRarity"]
            for key in keys
        )
    ]


def refresh_block_upgrades(world, dungeon, node_id):
    """Store the block's battle runes and count the upgrades it gained."""
    from .opening_reclamation import _fill_missing

    upgrades = block_upgrades(world.detail, dungeon["map"]["node"][node_id], dungeon["stage"]["node"][node_id])
    _fill_missing(world.theme, {"buff": {"rune": {"global": [], "node": {}, "char": {}}}})
    runes = world.theme["buff"]["rune"]["node"]
    previous = runes[node_id].copy() if node_id in runes else []
    # A block can hold other runes than its upgrades.
    current = [rune for rune in previous if rune not in world.detail["nodeUpgradeData"]] + upgrades
    if current != previous:
        runes[node_id] = current
    gained = sum(upgrade not in previous for upgrade in upgrades)
    if not gained or world._require_main_world():
        return
    world.extra[BLOCK_UPGRADES] = world.extra.get(BLOCK_UPGRADES, 0) + gained
    if world.extra[BLOCK_UPGRADES] >= _UPGRADE_GOAL:
        record_v2_achievement(world, "achieve_2_8")
