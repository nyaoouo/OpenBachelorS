from random import Random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_mizuki_endings import TREE
from .opening_roguelike_sarkaz_lotus import PETAL
from .opening_roguelike_yan_memory import YAN_SCOPE
from .run_random import random


# The routes of these relics apply their battle earnings themselves.
ROUTE_RELICS = frozenset({PETAL, YAN_SCOPE, TREE})
BATTLE_NODES = {"cntBattleNormal": "BATTLE_NORMAL", "cntBattleElite": "BATTLE_ELITE", "cntBattleBoss": "BATTLE_BOSS"}
COUNTED_LAYERS = {
    "layer_after_battle_data", "layer_after_battle_node", "layer_after_perfect_battle", "layer_inspiration",
    "layer_item_cost",
}
# Layers which only the Blackflow route counts; rogue_1 has a layer_node_in of its own.
BLACKFLOW_LAYERS = {"layer_node_in", "layer_pass_stage", "layer_zone_end_battle"}
OWNED_LAYERS = {"layer_copper_owned", "layer_relic_owned", "layer_scrap_owned"}


def _held_buffs(theme, inventory, types=("RELIC",)):
    items, relics = theme["items"], theme["relics"]
    for slot, held in inventory["relic"]:
        item_id = held["id"]
        if item_id not in relics or item_id in ROUTE_RELICS:
            continue
        if item_id not in items or items[item_id]["type"] not in types:
            continue
        for _, buff in relics[item_id]["buffs"]:
            yield slot, buff["key"], {field["key"]: field for _, field in buff["blackboard"]}


def relic_fields(theme, inventory, key, *, squad=False):
    """Parameters of every buff with this key on a held relic; `squad` adds those of the squad."""
    types = ("RELIC", "BAND") if squad else ("RELIC",)
    return (fields for _, buff_key, fields in _held_buffs(theme, inventory, types) if buff_key == key)


def raised_battle_earning(theme, inventory, item_id, amount, *, bonus=0):
    """A battle earning with the bonuses of the held relics and the squad, rounded to the nearest."""
    bonus += sum(
        fields["up"]["value"] for fields in relic_fields(theme, inventory, "up_reward", squad=True)
        if fields["id"]["valueStr"] == item_id and fields["mask"]["valueStr"] == "battle"
        and not any(key.startswith("portal_only") for key in fields)
    )
    if item_id.endswith("_gold"):
        bonus += sum(
            layer * fields["ratio"]["value"]
            for layer, fields in relic_layers(theme, inventory, "battle_extra_gold_per_layer")
        )
    return int(amount * (1 + bonus) + 0.5)


def relic_layers(theme, inventory, key):
    """(layer, parameters) of every held relic with a buff of this key."""
    for slot, buff_key, fields in _held_buffs(theme, inventory):
        if buff_key == key:
            held = inventory["relic"][slot]
            yield held["layer"] if "layer" in held else 0, fields


def due_layer_rewards(theme, inventory, trig):
    """(relic id, reward id) of the held relics whose layer has reached what gives another relic."""
    for slot, key, fields in _held_buffs(theme, inventory):
        held = inventory["relic"][slot]
        if (
            key == "relic_layer_reward" and fields["trig"]["valueStr"] == trig
            and "layer" in held and held["layer"] >= fields["target"]["value"]
        ):
            yield held["id"], fields["id"]["valueStr"]


def level_rewards(theme, inventory, level_before, level):
    """(item id, count) the held relics pay for the command levels reached."""
    for fields in relic_fields(theme, inventory, "player_level_rewards"):
        if level_before < fields["level"]["value"] <= level:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def discount_goods(theme, inventory, goods):
    """Lower the prices of a new shelf by the best discount of the held relics; discounts do not add up."""
    rules = [
        (key, fields) for _, key, fields in _held_buffs(theme, inventory)
        if key in ("shop_discount", "shop_discount_rarity", "shop_discount_item")
    ]
    for good in goods:
        item = theme["items"][good["itemId"]]
        ratios = [
            fields["ratio"]["value"] if key == "shop_discount_item" else 1 + fields["up"]["value"]
            for key, fields in rules
            if ("id" not in fields or fields["id"]["valueStr"] == good["priceId"])
            and ("type" not in fields or fields["type"]["valueStr"] == item["type"])
            and ("rarity" not in fields or fields["rarity"]["valueStr"] == item["rarity"])
        ]
        if ratios:
            good["priceCount"] = min(good["priceCount"], int(good["origCost"] * min(ratios)))
            good["displayPriceChg"] = good["priceCount"] != good["origCost"]


def node_rewards(theme, current, node_type, place):
    """(item id, count) the held relics and the squad pay for entering a node of this type.

    A squad entry with odds is drawn from `place`; other squad entries are paid by their own routes.
    """
    kinds = {node_type} if node_type in BATTLE_NODES.values() else {node_type, "NOBAT"}
    inventory, module = current["inventory"], current["module"]
    for fields in relic_fields(theme, inventory, "node_into_reward"):
        if fields["node"]["valueStr"] in kinds and "prob" not in fields:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])
    for fields in relic_fields(theme, inventory, "node_into_reward", squad=True):
        if (
            fields["node"]["valueStr"] in kinds and "prob" in fields
            and Random(f"{place}:{fields['id']['valueStr']}").random() < fields["prob"]["value"]
        ):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])
    vision = module["vision"]["value"] if "vision" in module else 0
    for fields in relic_fields(theme, inventory, "condition_node_into_reward"):
        if (
            fields["node"]["valueStr"] in kinds and "condition_id" in fields
            and fields["condition_id"]["valueStr"] == "rogue_3_vision" and vision >= fields["condition_count"]["value"]
        ):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def won_battle_rewards(theme, inventory, *, perfect, squad=True):
    """(item id, count) the held relics and the squad pay after a won battle; a negative count is taken."""
    for key in ("battle_extra_reward", "gain_on_perfect") if perfect else ("battle_extra_reward",):
        # The Sami route applies the gain_on_perfect of its squad as a collapse change.
        for fields in relic_fields(theme, inventory, key, squad=squad and key == "battle_extra_reward"):
            if fields.keys() == {"id", "count"}:
                yield fields["id"]["valueStr"], int(fields["count"]["value"])


def _owned_layer(theme, current, key, fields):
    if key == "layer_scrap_owned":
        return len(current["module"]["scrap"]["inventory"]) if "scrap" in current["module"] else 0
    if key == "layer_relic_owned":
        kinds = fields["sub_type"]["valueStr"].split(",")
        items = theme["items"]
        return sum(
            items[held["id"]]["type"] == "RELIC" and items[held["id"]]["subType"] in kinds
            for _, held in current["inventory"]["relic"] if held["id"] in items
        )
    if "copper" not in current["module"]:
        return 0
    coins = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][current["game"]["theme"]]["copper"]["copperData"]
    level = fields["lucky_level"]["valueStr"]
    return sum(coins[coin["id"]]["luckyLevel"] == level for _, coin in current["module"]["copper"]["bag"])


def _set_layer(current, slot, fields, layer):
    """The client multiplies the layered buffs of a relic by the `layer` of its row."""
    held = current["inventory"]["relic"][slot]
    layer = min(int(fields["max"]["value"]), layer)
    if "layer" not in held or held["layer"] != layer:
        held["layer"] = layer


def _add_layer(current, slot, fields, gain):
    held = current["inventory"]["relic"][slot]
    layer = held["layer"] if "layer" in held else int(fields["init"]["value"]) if "init" in fields else 0
    _set_layer(current, slot, fields, layer + gain)


def set_relic_layers(theme, current, key, count):
    """Set the layer of the held relics with this key to count(parameters)."""
    for slot, buff_key, fields in list(_held_buffs(theme, current["inventory"])):
        if buff_key == key:
            _set_layer(current, slot, fields, count(fields))


def sync_relic_layers(theme, current):
    """Start the layer of new counting relics and recount the layers that follow what the run owns."""
    for slot, key, fields in list(_held_buffs(theme, current["inventory"])):
        if key in OWNED_LAYERS:
            _set_layer(current, slot, fields, _owned_layer(theme, current, key, fields))
        elif key in COUNTED_LAYERS or key in BLACKFLOW_LAYERS and theme["gameConst"]["goldItemId"] == "rogue_6_gold":
            _add_layer(current, slot, fields, 0)


def add_relic_layers(theme, current, key, *, item_id=None, stage_id=None):
    """Count one event for the held relics that watch it.

    `item_id` is the item lost for layer_item_cost, `stage_id` the stage won for layer_pass_stage.
    """
    for slot, buff_key, fields in list(_held_buffs(theme, current["inventory"])):
        if (
            buff_key == key and (item_id is None or fields["id"]["valueStr"] == item_id)
            and (stage_id is None or stage_id in fields["stage_ids"]["valueStr"].split(","))
        ):
            _add_layer(current, slot, fields, 1)


def count_battle_layers(theme, current, battle_type, *, won, perfect, counted):
    """Count a finished battle for the held relics; counted(suffix) reads a counter of the battle report."""
    for slot, key, fields in list(_held_buffs(theme, current["inventory"])):
        if key == "layer_after_battle_data":
            if "suffix" in fields:
                gain = counted(fields["suffix"]["valueStr"])
            else:
                gain = int(
                    (won or "is_success" not in fields) and ("prob" not in fields or random() < fields["prob"]["value"])
                )
        elif key == "layer_after_battle_node":
            gain = int(won and BATTLE_NODES[battle_type] in fields["node"]["valueStr"].split(","))
        elif key == "layer_after_perfect_battle":
            gain = int(won and perfect)
        else:
            continue
        _add_layer(current, slot, fields, gain)
