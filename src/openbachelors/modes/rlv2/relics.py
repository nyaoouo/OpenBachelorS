from math import ceil
from random import Random

from .course import START_RELICS
from .effects import RELIC_EFFECTS, RELICS, RelicEffect
from ...util.run_random import random


BATTLE_NODES = {"cntBattleNormal": "BATTLE_NORMAL", "cntBattleElite": "BATTLE_ELITE", "cntBattleBoss": "BATTLE_BOSS"}


def _held_buffs(theme, inventory, types=("RELIC",)):
    items, relics = theme["items"], theme["relics"]
    for slot, held in inventory["relic"]:
        item_id = held["id"]
        relic = RELICS.get(item_id)
        if item_id not in relics or relic is not None and relic.own_route:
            continue
        if item_id not in items or items[item_id]["type"] not in types:
            continue
        for _, buff in relics[item_id]["buffs"]:
            yield slot, buff["key"], {field["key"]: field for _, field in buff["blackboard"]}


def listed_relics(theme, inventory):
    """Ids of the held items without the FEATURE ones, which only carry an effect and which the client never lists."""
    items = theme["items"]
    return [held["id"] for _, held in inventory["relic"] if items[held["id"]]["type"] != "FEATURE"]


def gained_items(theme, facts, kind):
    """The items of an official type which the facts of a run name as gained, in order and as often as gained."""
    items = theme["items"]
    return [
        fact["itemId"] for fact in facts
        if fact["kind"] == "item_gain" and fact["itemId"] in items and items[fact["itemId"]]["type"] == kind
        for _ in range(fact["count"])
    ]


def relics_gained(theme, progress):
    """How many relics a run got beside its squad, those included which it lost again."""
    named = gained_items(theme, progress.get("facts", ()), "RELIC")
    # What the squad brings has no fact.
    brought = [item_id for item_id in progress.get(START_RELICS, ()) if theme["items"][item_id]["type"] == "RELIC"]
    return len(named) + sum(item_id not in named for item_id in brought)


def relic_fields(theme, inventory, key, *, squad=False, types=("RELIC",)):
    """Parameters of every buff with this key on a held relic; `squad` adds those of the squad."""
    types = (*types, "BAND") if squad else types
    return (fields for _, buff_key, fields in _held_buffs(theme, inventory, types) if buff_key == key)


def _battle_bonuses(theme, inventory, item_id):
    return (
        fields["up"]["value"] for fields in relic_fields(theme, inventory, "up_reward", squad=True)
        if fields["id"]["valueStr"] == item_id and fields["mask"]["valueStr"] == "battle"
        and not any(key.startswith("portal_only") for key in fields)
    )


def raised_battle_experience(theme, inventory, item_id, amount, factor=1):
    """Experience with every bonus of the held relics and the squad multiplied, rounded down."""
    for up in _battle_bonuses(theme, inventory, item_id):
        factor *= 1 + up
    # The table holds its ratios as single precision floats.
    return int(amount * factor + 1e-4)


def raised_battle_earning(theme, inventory, item_id, amount, *, bonus=0):
    """A battle earning with the bonuses of the held relics and the squad, rounded to the nearest."""
    bonus += sum(_battle_bonuses(theme, inventory, item_id))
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


def full_price(good):
    """The price before the discounts; `_raise` is the rate of a raised good."""
    return ceil(good["origCost"] * good.get("_raise", 1))


def lower_price(good, rate, rounded=int):
    good["priceCount"] = min(good["priceCount"], rounded(full_price(good) * rate))
    good["displayPriceChg"] = "_raise" in good or good["priceCount"] != good["origCost"]


def discount_goods(theme, inventory, goods, *, rounded=int):
    """Lower the prices of a new shelf by the best discount of the held relics; discounts do not add up."""
    rules = [
        (effect.price, fields) for _, key, fields in _held_buffs(theme, inventory)
        if (effect := RELIC_EFFECTS.get(key)) is not None and effect.price is not None
    ]
    for good in goods:
        item = theme["items"][good["itemId"]]
        ratios = [
            price(fields) for price, fields in rules
            if ("id" not in fields or fields["id"]["valueStr"] == good["priceId"])
            and ("type" not in fields or fields["type"]["valueStr"] == item["type"])
            and ("rarity" not in fields or fields["rarity"]["valueStr"] == item["rarity"])
        ]
        if ratios:
            lower_price(good, min(ratios), rounded)


def node_rewards(theme, current, node_type, place, condition_values, *, listed=None):
    """(item id, count) the held relics and the squad pay for entering a node of this type.

    A squad entry with odds is drawn from `place`; other squad entries are paid by their own routes.
    listed(fields) replaces the test whether a row names the type.
    """
    kinds = {node_type} if node_type in BATTLE_NODES.values() else {node_type, "NOBAT"}
    if listed is None:
        def listed(fields):
            return fields["node"]["valueStr"] in kinds
    inventory, module = current["inventory"], current["module"]
    for fields in relic_fields(theme, inventory, "node_into_reward"):
        if listed(fields) and "prob" not in fields:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])
    for fields in relic_fields(theme, inventory, "node_into_reward", squad=True):
        if (
            listed(fields) and "prob" in fields
            and Random(f"{place}:{fields['id']['valueStr']}").random() < fields["prob"]["value"]
        ):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])
    values = condition_values(module)
    for fields in relic_fields(theme, inventory, "condition_node_into_reward"):
        if (
            listed(fields) and "condition_id" in fields
            and (condition := fields["condition_id"]["valueStr"]) in values
            and values[condition] >= fields["condition_count"]["value"]
        ):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def won_battle_rewards(theme, inventory, *, perfect, squad=True):
    """(item id, count) the held relics and the squad pay after a won battle; a negative count is taken."""
    for key in ("battle_extra_reward", "gain_on_perfect") if perfect else ("battle_extra_reward",):
        # The route can apply a squad's perfect-battle effect separately.
        for fields in relic_fields(theme, inventory, key, squad=squad and key == "battle_extra_reward"):
            if fields.keys() == {"id", "count"}:
                yield fields["id"]["valueStr"], int(fields["count"]["value"])


def _relics_owned(theme, current, fields):
    kinds = fields["sub_type"]["valueStr"].split(",")
    items = theme["items"]
    return sum(
        items[held["id"]]["type"] == "RELIC" and items[held["id"]]["subType"] in kinds
        for _, held in current["inventory"]["relic"] if held["id"] in items
    )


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
        if (effect := RELIC_EFFECTS.get(key)) is None:
            continue
        if effect.owned_layer is not None:
            _set_layer(current, slot, fields, effect.owned_layer(theme, current, fields))
        elif effect.counted and (
            effect.counted_in is None or theme["gameConst"]["goldItemId"] == f"{effect.counted_in}_gold"
        ):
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
        if (effect := RELIC_EFFECTS.get(key)) is None or effect.battle_layer is None:
            continue
        _add_layer(current, slot, fields, effect.battle_layer(fields, battle_type, won, perfect, counted))


def _layer_from_report(fields, battle_type, won, perfect, counted):
    if "suffix" in fields:
        return counted(fields["suffix"]["valueStr"])
    return int((won or "is_success" not in fields) and ("prob" not in fields or random() < fields["prob"]["value"]))


def _layer_for_node(fields, battle_type, won, perfect, counted):
    return int(won and BATTLE_NODES[battle_type] in fields["node"]["valueStr"].split(","))


def _layer_for_perfect(fields, battle_type, won, perfect, counted):
    return int(won and perfect)


def _price_up(fields):
    return 1 + fields["up"]["value"]


def _price_ratio(fields):
    return fields["ratio"]["value"]


EFFECTS = (
    RelicEffect(id="shop_discount", price=_price_up),
    RelicEffect(id="shop_discount_rarity", price=_price_up),
    RelicEffect(id="shop_discount_item", price=_price_ratio),
    RelicEffect(id="layer_after_battle_data", counted=True, battle_layer=_layer_from_report),
    RelicEffect(id="layer_after_battle_node", counted=True, battle_layer=_layer_for_node),
    RelicEffect(id="layer_after_perfect_battle", counted=True, battle_layer=_layer_for_perfect),
    RelicEffect(id="layer_inspiration", counted=True),
    RelicEffect(id="layer_item_cost", counted=True),
    RelicEffect(id="layer_relic_owned", owned_layer=_relics_owned),
)
