from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader


PASSIVE_SCRAPS = frozenset(f"rogue_6_scrap_P_{i:02d}" for i in range(1, 10))
# RoguelikeEventType.BATTLES excludes DUEL and the battle shop.
_BATTLES = {"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "BATTLE_SAVAGE"}
_SALE = "rogue_6_scrap_P_08"
_SINGLE_USE = {"rogue_6_scrap_P_01", "rogue_6_scrap_P_02", "rogue_6_scrap_P_03", "rogue_6_scrap_P_07", _SALE}


def _effects():
    return {
        "consume": [], "buffs": [], "battleRelics": 0, "relics": 0,
        "rareRelics": 0, "shield": 0, "revealAll": False, "vehicles": 0,
    }


def _passives(inventory, catalogue):
    definitions = catalogue["passiveScrapData"]
    for slot, item in inventory.items():
        key = item["id"]
        if key in PASSIVE_SCRAPS and key in definitions and slot == item.get("instId"):
            yield slot, key, definitions[key]["node"]


def _attack_speed(value):
    # Same unrestricted attribute modifier as rogue_6_relic_legacy_23, scoped to battle.unKeepBuff.
    return {"key": "char_attribute_add", "blackboard": [
        {"key": "attack_speed", "value": value, "valueStr": None},
    ]}


def passive_landing(scrap, *, layout_version, landing, target_type):
    """Quote one accepted vehicle move, before the caller spends the equipped part."""
    effects = _effects()
    if layout_version != 2 or not scrap or not isinstance(landing, dict):
        return effects
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    catalogue = table["modules"]["rogue_6"]["scrap"]
    if target_type != "SHOP" and target_type not in table["details"]["rogue_6"]["nodeTypeData"]:
        return effects
    active = scrap["activeVehicle"]
    slot = landing.get("instId")
    if active["isWalk"] or "instId" not in active or active["instId"] != slot:
        return effects
    inventory = scrap["inventory"].copy()
    vehicle = inventory.get(slot)
    if (
        not vehicle or vehicle.get("instId") != slot or vehicle["id"] not in catalogue["moveScrapData"]
        or landing.get("itemId", vehicle["id"]) != vehicle["id"]
    ):
        return effects

    group = "BATTLES" if target_type in _BATTLES else "EVENTS"
    for inst_id, key, node in _passives(inventory, catalogue):
        if key == _SALE or node not in ("ALL", group, target_type):
            continue
        if key in _SINGLE_USE:
            effects["consume"].append(inst_id)
        if key == "rogue_6_scrap_P_01":
            effects["buffs"].append(_attack_speed(50.0))
            effects["battleRelics"] += 1
        elif key in ("rogue_6_scrap_P_02", "rogue_6_scrap_P_05"):
            effects["relics"] += 1
        elif key == "rogue_6_scrap_P_03":
            effects["shield"] += 3
        elif key == "rogue_6_scrap_P_04":
            effects["buffs"].append(_attack_speed(35.0))
        elif key == "rogue_6_scrap_P_06":
            effects["relics"] += 2
        elif key == "rogue_6_scrap_P_07":
            effects["revealAll"] = True
        elif key == "rogue_6_scrap_P_09":
            effects["vehicles"] += 1
    return effects


def passive_sale(scrap, *, layout_version, quote):
    """Check each adjusted goods price before sale, excluding the transaction bonus."""
    effects = _effects()
    if layout_version != 2 or not scrap or not quote:
        return effects
    catalogue = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["scrap"]
    inventory = scrap["inventory"].copy()
    sold = set()
    qualifies = False
    for row in quote["items"]:
        slot = row["instId"]
        item = inventory.get(slot)
        if not item or item.get("instId") != slot or item["id"] != row["itemId"] or slot in sold:
            return effects
        sold.add(slot)
        if item["id"] in catalogue["goodsScrapData"] and type(row["gold"]) is int and row["gold"] >= 50:
            qualifies = True
    if qualifies:
        for inst_id, key, _ in _passives(inventory, catalogue):
            if key == _SALE and inst_id not in sold:
                effects["consume"].append(inst_id)
                effects["rareRelics"] += 2
    return effects


def passive_battle_reward(effects, *, won):
    """Read the bound move's award once the caller accepts the current battle report."""
    return effects["battleRelics"] if effects and won else 0
