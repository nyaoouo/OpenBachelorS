from collections.abc import Callable
from dataclasses import dataclass

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....registry import Entry, Registry
from ....util.const_json_loader import const_json_loader


# RoguelikeEventType.BATTLES excludes DUEL and the battle shop.
_BATTLES = {"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "BATTLE_SAVAGE"}


@dataclass(frozen=True, kw_only=True)
class PassivePart(Entry):
    """What one passive part does; the id is its scrap id."""

    # it is spent with the landing it answers to
    single_use: bool = False
    # the vehicle lands on a node the part answers to: (effects of the move)
    landed: Callable | None = None
    # goods are sold at the price it asks for while it stays in the box: (effects of the sale), and it is spent
    sold: Callable | None = None


def _effects():
    return {
        "consume": [], "buffs": [], "battleRelics": 0, "relics": 0,
        "rareRelics": 0, "shield": 0, "revealAll": False, "vehicles": 0,
    }


def _haste_and_relic(effects):
    effects["buffs"].append(_attack_speed(50.0))
    effects["battleRelics"] += 1


def _one_relic(effects):
    effects["relics"] += 1


def _shield(effects):
    effects["shield"] += 3


def _haste(effects):
    effects["buffs"].append(_attack_speed(35.0))


def _two_relics(effects):
    effects["relics"] += 2


def _reveal(effects):
    effects["revealAll"] = True


def _vehicle(effects):
    effects["vehicles"] += 1


def _rare_relics(effects):
    effects["rareRelics"] += 2


_ENTRIES = (
    PassivePart(id="rogue_6_scrap_P_01", single_use=True, landed=_haste_and_relic),
    PassivePart(id="rogue_6_scrap_P_02", single_use=True, landed=_one_relic),
    PassivePart(id="rogue_6_scrap_P_03", single_use=True, landed=_shield),
    PassivePart(id="rogue_6_scrap_P_04", landed=_haste),
    PassivePart(id="rogue_6_scrap_P_05", landed=_one_relic),
    PassivePart(id="rogue_6_scrap_P_06", landed=_two_relics),
    PassivePart(id="rogue_6_scrap_P_07", single_use=True, landed=_reveal),
    PassivePart(id="rogue_6_scrap_P_08", sold=_rare_relics),
    PassivePart(id="rogue_6_scrap_P_09", landed=_vehicle),
)
PASSIVE_PARTS: Registry[PassivePart] = Registry("rlv2-passive-parts", lambda: _ENTRIES)
# The parts a run can give.
PASSIVE_SCRAPS = frozenset(part.id for part in _ENTRIES)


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


def passive_landing(scrap, *, landing, target_type):
    """Quote one accepted vehicle move, before the caller spends the equipped part."""
    effects = _effects()
    if not scrap or not isinstance(landing, dict):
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
        part = PASSIVE_PARTS.get(key)
        if part.landed is None or node not in ("ALL", group, target_type):
            continue
        if part.single_use:
            effects["consume"].append(inst_id)
        part.landed(effects)
    return effects


def passive_sale(scrap, *, quote):
    """Check each adjusted goods price before sale, excluding the transaction bonus."""
    effects = _effects()
    if not scrap or not quote:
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
            part = PASSIVE_PARTS.get(key)
            if part.sold is not None and inst_id not in sold:
                effects["consume"].append(inst_id)
                part.sold(effects)
    return effects


def passive_battle_reward(effects, *, won):
    """Read the bound move's award once the caller accepts the current battle report."""
    return effects["battleRelics"] if effects and won else 0
