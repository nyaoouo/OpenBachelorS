from random import Random

from ....const.filepath import RLV2_DATA, ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ...run_economy import economy
from ..base import ThemeModule
from ..game import roguelike_theme
from ..relics import relic_fields
from .squads import squad_fields


THEME = "rogue_5"
BASE_COPPER = "rogue_5_copper_B_01_a"
# PRTS: every squad starts with these beside its own coins.
BASE_BAG = (BASE_COPPER, *(f"rogue_5_copper_B_{number:02}_a" for number in range(6, 11)))
# 鸭爵金币·改 and 圣诏封神·改 of the investigations. PRTS: always thrown, never changed nor given for another coin.
KEPT_COINS = ("rogue_5_copper_S_1_l", "rogue_5_copper_S_4_l")
DRAW_SIZE = 3
DRAW_MORE = "drawMore"  # on module.copper: coins a throw of this run takes on top, by 不速之客
HIT_NORMAL, HIT_EXTRA, HIT_FROZEN = 0, 1, 2
# The coins whose text says they are never thrown.
NEVER_THROWN = ("rogue_5_copper_E_23", "rogue_5_copper_E_28")
# 难度 from which the box starts with more 大炎通宝, and from which 厉 coins take their place.
MORE_COINS_GRADE = 3
EVIL_COINS_GRADE = 7
EVIL_COINS = tuple(f"rogue_5_copper_B_{number:02}_a" for number in range(2, 6))
DIVINATION_KIT = "rogue_5_divinationkit"
DRAW_DIVINATIONS = {
    "HIGH": "rogue_5_levelEVE_1", "MID": "rogue_5_levelEVE_2", "LOW": "rogue_5_levelEVE_3",
}
FREEZE_TALENT = "rogue_5_outbuff_55"
REDRAW_SURCHARGE_GRADE = 12
REDRAW_HARD_GRADE = 18
REDRAW_HARD_COSTS = (1, 2, 2, 4, 6, 9)
REDRAW_UNAVAILABLE = 99
LEVELS = ("HIGH", "MID", "LOW")
LAYER_KEY = "copper_unlock_layer"


def copper_data():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["copperData"]


def initialize_copper_bag(current, coin_ids):
    data = copper_data()
    now = int(faketime())
    bag = {
        f"c_{number}": {
            "id": data[coin_id]["id"], "isDrawn": False, "layer": first_layer(coin_id),
            "countDown": first_count_down(coin_id), "ts": now,
        }
        for number, coin_id in enumerate(coin_ids, 1)
    }
    current["module"]["copper"] = {
        "bag": bag, "redrawCost": REDRAW_UNAVAILABLE, "redrawFreeze": False, "redrawFreezeCnt": 0,
    }
    return bag


def enable_redraw_freeze(current):
    """Let a redraw keep coins: the flag and count the run-start buff list gives the 《留钱篇》 talent."""
    copper = current["module"]["copper"]
    for _, buff in const_json_loader[RLV2_DATA]["init_buff_lst"][THEME]:
        if buff["key"] == "copper_redraw_freeze":
            copper["redrawFreeze"] = True
        elif buff["key"] == "copper_redraw_freeze_count":
            for _, field in buff["blackboard"]:
                if field["key"] == "delta":
                    copper["redrawFreezeCnt"] += int(field["value"])


def initialize_squad_copper(current):
    data = copper_data()
    coins = []
    for fields in squad_fields(current, "immediate_reward"):
        item_id = fields["id"]["valueStr"]
        if item_id in data:
            coins.extend([item_id] * int(fields["count"]["value"]))
    if box := economy("coin.box"):
        return initialize_copper_bag(current, [*(f"{THEME}_copper_{name}" for name in box), *coins])
    bag = [*BASE_BAG, *coins]
    grade = current["game"]["modeGrade"]
    if grade >= MORE_COINS_GRADE:
        bag += [BASE_COPPER] * 3
    if grade >= EVIL_COINS_GRADE:
        for coin_id in EVIL_COINS:
            bag[bag.index(BASE_COPPER)] = coin_id
    return initialize_copper_bag(current, bag)


def throw_keys(bag, rng_key, pool, count, *, pop_out, joining=()):
    """The coins of one throw as {key: hit reason}: `count` of the pool, then those which join it.

    A coin joins by its own 受引 or by one of the odds of `joining`, which every coin has.
    """
    data = copper_data()
    pool = [key for key in pool if data[bag[key]["id"]]["groupId"] not in NEVER_THROWN]
    rng = Random(rng_key)
    reasons = dict.fromkeys(rng.sample(pool, min(len(pool), count)), HIT_NORMAL)
    for key in pool if pop_out else ():
        if key in reasons or len(reasons) >= economy("coin.throw_most"):
            continue
        own = [fields["prob"]["value"] for fields in copper_effects(bag[key]["id"], "copper_pop_out_prob", "TAKE_OUT")]
        for odds in (*own, *joining):
            if rng.random() < odds:
                reasons[key] = HIT_EXTRA
    return reasons


def throw_size(current):
    """How many coins a throw of this run takes from the box."""
    extra = sum(
        int(fields["count"]["value"]) for fields in squad_fields(current, "immediate_reward")
        if fields["id"]["valueStr"] == "rogue_5_copper_draw_num"
    )
    copper = current["module"]["copper"]
    extra += copper[DRAW_MORE] if DRAW_MORE in copper else 0
    limit = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["moduleConsts"]["copperDrawMaxNum"]
    return min(limit, DRAW_SIZE + extra)


def joining_odds(current):
    """The odds a held relic gives every coin left in the box to join a throw."""
    return [
        fields["prob"]["value"]
        for fields in relic_fields(roguelike_theme(THEME), current["inventory"], "copper_pop_out_prob_base")
    ]


def draw_event(current, rng_key, *, pop_out=False):
    """A DRAW_COPPER event over a seeded sample of the bag; the bag itself is left untouched."""
    bag = (
        current["module"]["copper"]["bag"].copy() if "copper" in current["module"]
        else initialize_squad_copper(current)
    )
    reasons = throw_keys(
        bag, rng_key, list(bag), throw_size(current), pop_out=pop_out, joining=joining_odds(current),
    )
    keys = list(reasons)
    return {
        "index": "e_8", "type": "DRAW_COPPER",
        "content": {"drawCopper": {
            "copper": keys, "divineEventId": divination(bag, keys), "hitReason": reasons, "exchangeInfo": [],
        }},
    }


def coin_levels(coin_id):
    """The lucky levels a coin counts as: 相合 is every kind at once."""
    coin = copper_data()[coin_id]
    return LEVELS if coin["isAllLuckyLevel"] else (coin["luckyLevel"],)


def divination(bag, keys):
    shared = set(LEVELS).intersection(*(coin_levels(bag[key]["id"]) for key in keys)) if keys else ()
    return DRAW_DIVINATIONS[next((level for level in LEVELS if level in shared), "MID")]


def bag_has_level(current, level):
    """Whether the copper bag holds a coin of this lucky level (HIGH 花钱, MID 衡钱, LOW 厉钱)."""
    if "copper" not in current["module"]:
        return False
    return any(level in coin_levels(coin["id"]) for _, coin in current["module"]["copper"]["bag"])


def count_level(current, level, *, drawn=False):
    """How many coins of the box, or of its thrown ones, count as this lucky level."""
    if "copper" not in current["module"]:
        return 0
    return sum(
        level in coin_levels(coin["id"]) for _, coin in current["module"]["copper"]["bag"]
        if coin["isDrawn"] or not drawn
    )


def throw_levels(current, keys, wanted=None):
    """One lucky level per freshly sampled coin; 相合 reads as `wanted`, else as the level most others have."""
    bag = current["module"]["copper"]["bag"]
    levels = [coin_levels(bag[key]["id"]) for key in keys]
    plain = [found[0] for found in levels if len(found) == 1]
    wild = wanted or max(LEVELS, key=plain.count)
    return [found[0] if len(found) == 1 else wild for found in levels]


def drawn_levels(current, pending):
    return throw_levels(current, [key for _, key in pending["content"]["drawCopper"]["copper"]])


def coin_rows(coin_id, trigger, zone="NORMAL"):
    """(effect key, fields) of a coin's rows for a trigger in a zone type, in the order of the table.

    A row without a trigger counts when the coin is thrown.
    """
    theme = roguelike_theme(THEME)
    for _, item_id in copper_data()[coin_id]["buffItemIdList"]:
        for _, buff in theme["relics"][item_id]["buffs"]:
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            row_trigger = fields["trig_type"]["valueStr"] if "trig_type" in fields else "TAKE_OUT"
            row_zone = next(
                (fields[key]["valueStr"] for key in ("zone_type", "zone_type_current") if key in fields), zone,
            )
            if row_trigger == trigger and row_zone == zone:
                yield buff["key"], fields


def copper_effects(coin_id, key, trigger, zone="NORMAL"):
    return (fields for row_key, fields in coin_rows(coin_id, trigger, zone) if row_key == key)


def active_coins(current, key):
    """(coin, fields) of the rows with this key now in force: of every coin in the box, and more of a thrown one."""
    if "copper" not in current["module"]:
        return
    for _, coin in current["module"]["copper"]["bag"]:
        for trigger in ("GAIN", "TAKE_OUT") if coin["isDrawn"] else ("GAIN",):
            for fields in copper_effects(coin["id"], key, trigger):
                yield coin, fields


def layer_rules(coin_id):
    """(moment, fields) of the rows which say how the layer of a coin moves."""
    for trigger in ("TAKE_OUT", "GAIN"):
        for fields in copper_effects(coin_id, LAYER_KEY, trigger):
            yield fields["trig_layer"]["valueStr"] if "trig_layer" in fields else "TAKE_OUT", fields


def first_layer(coin_id):
    return next((int(fields["init"]["value"]) for _, fields in layer_rules(coin_id)), 0)


def first_count_down(coin_id):
    """How often a coin which joins the box can still refresh a node."""
    return next((
        int(fields["count"]["value"]) for fields in copper_effects(coin_id, "copper_gain_count_down", "GAIN")
    ), 0)


def set_coin_layer(coin, fields, layer):
    least = int(fields["min"]["value"]) if "min" in fields else 0
    layer = max(least, min(int(fields["max"]["value"]), layer))
    if coin["layer"] != layer:
        coin["layer"] = layer


def step_coin_layer(coin, moment, battle=None):
    """Move the layer of a coin which counts this moment; one without a rule counts its throws."""
    rules = list(layer_rules(coin["id"]))
    if not rules and moment == "TAKE_OUT":
        coin["layer"] += 1
    for counted, fields in rules:
        if counted == moment and (battle is None or fields["node"]["valueStr"] == ("BAT" if battle else "NOBAT")):
            set_coin_layer(coin, fields, coin["layer"] + (int(fields["delta"]["value"]) if "delta" in fields else 1))


def sync_owned_layers(current):
    """Recount the layers which follow the coins in the box."""
    for _, coin in current["module"]["copper"]["bag"]:
        for counted, fields in layer_rules(coin["id"]):
            if counted == "COPPER_OWN":
                set_coin_layer(coin, fields, count_level(current, fields["lucky_level"]["valueStr"]))


def change_coin(coin, coin_id):
    """Turn a coin of the box into another one."""
    for field, value in (("id", coin_id), ("isDrawn", False), ("layer", first_layer(coin_id)), ("countDown", 0)):
        coin[field] = value


def coin_ticket_changes(current):
    """{ticket: what a thrown coin turns it into} in battle rewards."""
    if "copper" not in current["module"]:
        return {}
    return {
        fields["from"]["valueStr"]: fields["to"]["valueStr"]
        for _, coin in current["module"]["copper"]["bag"] if coin["isDrawn"]
        for fields in copper_effects(coin["id"], "change_reward", "TAKE_OUT")
        if "battle" in fields["mask"]["valueStr"].split(",")
    }


def grant_divination_kit(current, count):
    consumable = current["inventory"]["consumable"]
    consumable[DIVINATION_KIT] = (consumable[DIVINATION_KIT] if DIVINATION_KIT in consumable else 0) + count


def divination_kit_gain(theme, item_id):
    for _, buff in theme["relics"][item_id]["buffs"]:
        if buff["key"] != "immediate_reward":
            continue
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if fields["id"]["valueStr"] == DIVINATION_KIT:
            yield int(fields["count"]["value"])


def throw_record(current, throw):
    """The coins and the sign of a throw, as the course of the run shows them."""
    bag = current["module"]["copper"]["bag"]
    return {"coins": [bag[key]["id"] for key in throw["copper"].copy() if key in bag], "sign": throw["divineEventId"]}


def change_target(new_copper):
    change_map = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["changeCopperMap"]
    return change_map[new_copper] if new_copper in change_map else None


def coin_name(coin_id):
    """A coin id without its 品相 letter; an upgraded coin shares its group, not its name."""
    return coin_id.rsplit("_", 1)[0]


def gild_target(coin_id, gild_type):
    """The coin with this 品相, which takes the place of the one it has; None when there is no such form."""
    if coin_id in KEPT_COINS:
        return None
    return next((
        key for key, entry in copper_data()
        if coin_name(key) == coin_name(coin_id) and entry["gildTypeId"] == gild_type
    ), None)


def next_coin_key(bag, spent):
    numbers = [int(key.rpartition("_")[-1]) for key in (*(key for key, _ in bag), *spent)]
    return f"c_{max(numbers, default=0) + 1}"


def drawn_keys(bag):
    return [key for key, coin in bag if coin["isDrawn"]]


def redraw_price(grade, done):
    """The kit price of the next redraw on a floor that already had `done` of them."""
    if grade >= REDRAW_HARD_GRADE:
        return REDRAW_HARD_COSTS[min(done, len(REDRAW_HARD_COSTS) - 1)]
    return (1 if done else 0) + (1 if grade >= REDRAW_SURCHARGE_GRADE else 0)


def freeze_price(count):
    """The gold price of keeping `count` coins through a redraw."""
    costs = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["moduleConsts"][
        "copperDrawFreezeCostCount"
    ].copy()
    return 0 if count < 1 else costs[min(count, len(costs)) - 1]


def sync_redraw_cost(current, done):
    """Show the next redraw price on the coin box, or one the box reads as unaffordable when nothing is drawn."""
    copper = current["module"]["copper"]
    drawn = drawn_keys(copper["bag"])
    cost = redraw_price(current["game"]["modeGrade"], done) if drawn else REDRAW_UNAVAILABLE
    if copper["redrawCost"] != cost:
        copper["redrawCost"] = cost


def throw_zone(route):
    """The zone type a throw of the run is made in, by its route."""
    return "SPZONE" if route is not None and route["skyEntered"] else "NORMAL"


ENTRY = ThemeModule(id="COPPER")
