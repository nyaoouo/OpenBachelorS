from random import Random

from ....const.filepath import RLV2_DATA, ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ..base import ThemeModule
from ..game import opening_roguelike_theme
from ..items import apply_run_resource
from .squads import yan_squad_buffs


THEME = "rogue_5"
BASE_COPPER = "rogue_5_copper_B_01_a"
BASE_BAG = (BASE_COPPER,) * 3 + tuple(
    f"rogue_5_copper_B_{number:02}_a" for number in range(6, 10)
)
INVESTIGATION_BAG = tuple(
    f"rogue_5_copper_F_{number:02}_a" for number in (12, 15, 16, 17, 18, 19, 20, 22, 24, 27)
)
DRAW_SIZE = 3
DIVINATION_KIT = "rogue_5_divinationkit"
DRAW_DIVINATIONS = {
    "HIGH": "rogue_5_levelEVE_1", "MID": "rogue_5_levelEVE_2", "LOW": "rogue_5_levelEVE_3",
}
FREEZE_TALENT = "rogue_5_outbuff_55"
REDRAW_SURCHARGE_GRADE = 12
REDRAW_HARD_GRADE = 18
REDRAW_HARD_COSTS = (1, 2, 2, 4, 6, 9)
REDRAW_UNAVAILABLE = 99


def copper_data():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["copperData"]


def initialize_yan_copper_bag(current, coin_ids):
    data = copper_data()
    now = int(faketime())
    bag = {
        f"c_{number}": {"id": data[coin_id]["id"], "isDrawn": False, "layer": 0, "countDown": 0, "ts": now}
        for number, coin_id in enumerate(coin_ids, 1)
    }
    current["module"]["copper"] = {
        "bag": bag, "redrawCost": REDRAW_UNAVAILABLE, "redrawFreeze": False, "redrawFreezeCnt": 0,
    }
    return bag


def enable_yan_redraw_freeze(current):
    """Let a redraw keep coins: the flag and count the run-start buff list gives the 《留钱篇》 talent."""
    copper = current["module"]["copper"]
    for _, buff in const_json_loader[RLV2_DATA]["init_buff_lst"][THEME]:
        if buff["key"] == "copper_redraw_freeze":
            copper["redrawFreeze"] = True
        elif buff["key"] == "copper_redraw_freeze_count":
            for _, field in buff["blackboard"]:
                if field["key"] == "delta":
                    copper["redrawFreezeCnt"] += int(field["value"])


def initialize_yan_squad_copper(current):
    data = copper_data()
    coins = []
    for fields in yan_squad_buffs(current, "immediate_reward"):
        item_id = fields["id"]["valueStr"]
        if item_id in data:
            coins.extend([item_id] * int(fields["count"]["value"]))
    return initialize_yan_copper_bag(current, (*BASE_BAG[:-1], *coins) if coins else BASE_BAG)


def yan_draw_event(current, rng_key):
    """A DRAW_COPPER event over a seeded sample of the bag; the bag itself is left untouched."""
    bag = (
        current["module"]["copper"]["bag"].copy() if "copper" in current["module"]
        else initialize_yan_squad_copper(current)
    )
    data = copper_data()
    extra = sum(
        int(fields["count"]["value"]) for fields in yan_squad_buffs(current, "immediate_reward")
        if fields["id"]["valueStr"] == "rogue_5_copper_draw_num"
    )
    limit = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["moduleConsts"]["copperDrawMaxNum"]
    keys = Random(rng_key).sample(list(bag), min(len(bag), limit, DRAW_SIZE + extra))
    return {
        "index": "e_8", "type": "DRAW_COPPER",
        "content": {"drawCopper": {"copper": keys, "divineEventId": yan_divination(bag, keys)}},
    }


def yan_divination(bag, keys):
    data = copper_data()
    levels = {data[bag[key]["id"]]["luckyLevel"] for key in keys}
    return DRAW_DIVINATIONS[next(iter(levels))] if len(levels) == 1 else DRAW_DIVINATIONS["MID"]


def yan_bag_has_level(current, level):
    """Whether the copper bag holds a coin of this lucky level (HIGH 花钱, MID 衡钱, LOW 厉钱)."""
    if "copper" not in current["module"]:
        return False
    data = copper_data()
    return any(data[coin["id"]]["luckyLevel"] == level for _, coin in current["module"]["copper"]["bag"])


def yan_throw_levels(current, keys):
    """The lucky levels of freshly sampled coin keys, before the event is stored."""
    bag, data = current["module"]["copper"]["bag"], copper_data()
    return [data[bag[key]["id"]]["luckyLevel"] for key in keys]


def yan_drawn_levels(current, pending):
    bag, data = current["module"]["copper"]["bag"], copper_data()
    return [data[bag[key]["id"]]["luckyLevel"] for _, key in pending["content"]["drawCopper"]["copper"]]


def copper_effects(coin_id, key, trigger):
    theme = opening_roguelike_theme(THEME)
    for _, item_id in copper_data()[coin_id]["buffItemIdList"]:
        for _, buff in theme["relics"][item_id]["buffs"]:
            if buff["key"] != key:
                continue
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            if fields["trig_type"]["valueStr"] == trigger:
                yield fields


def yan_ticket_changes(current):
    """{ticket: what a thrown coin turns it into} in battle rewards."""
    if "copper" not in current["module"]:
        return {}
    return {
        fields["from"]["valueStr"]: fields["to"]["valueStr"]
        for _, coin in current["module"]["copper"]["bag"] if coin["isDrawn"]
        for fields in copper_effects(coin["id"], "change_reward", "TAKE_OUT")
        if "battle" in fields["mask"]["valueStr"].split(",")
    }


def grant_yan_divination_kit(current, count):
    consumable = current["inventory"]["consumable"]
    consumable[DIVINATION_KIT] = (consumable[DIVINATION_KIT] if DIVINATION_KIT in consumable else 0) + count


def yan_divination_kit_gain(theme, item_id):
    for _, buff in theme["relics"][item_id]["buffs"]:
        if buff["key"] != "immediate_reward":
            continue
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if fields["id"]["valueStr"] == DIVINATION_KIT:
            yield int(fields["count"]["value"])


def confirm_yan_sky_draw(current, pending):
    gained, high_coins = cast_yan_coins(current, pending["content"]["drawCopper"]["copper"].copy())
    return [*gained, *grant_yan_draw_squad_rewards(current, high_coins)]


def cast_yan_coins(current, keys):
    """Draw the coins and grant their TAKE_OUT effects; returns the items granted and the HIGH count."""
    bag = current["module"]["copper"]["bag"]
    prop = current["player"]["property"]
    theme = opening_roguelike_theme(THEME)
    data = copper_data()
    gained = []
    high_coins = 0
    for key in keys:
        coin = bag[key]
        high_coins += data[coin["id"]]["luckyLevel"] == "HIGH"
        coin["isDrawn"] = True
        coin["layer"] += 1
        for fields in copper_effects(coin["id"], "immediate_reward", "TAKE_OUT"):
            item_id = fields["id"]["valueStr"]
            count = int(fields["count"]["value"])
            kind = theme["items"][item_id]["type"]
            apply_run_resource(prop, kind, count)
            gained.append({"id": item_id, "count": count, "type": kind})
    return gained, high_coins


def grant_yan_draw_squad_rewards(current, high_coins):
    """Squad kit reward for a throw that came up with at least `high_min` 花钱; returns the items granted."""
    gained = []
    for fields in yan_squad_buffs(current, "copper_draw_reward_lucky_level"):
        if fields["id"]["valueStr"] == DIVINATION_KIT and high_coins >= int(fields["high_min"]["value"]):
            count = int(fields["count"]["value"])
            grant_yan_divination_kit(current, count)
            kind = opening_roguelike_theme(THEME)["items"][DIVINATION_KIT]["type"]
            gained.append({"id": DIVINATION_KIT, "count": count, "type": kind})
    return gained


def yan_change_target(new_copper):
    change_map = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["changeCopperMap"]
    return change_map[new_copper] if new_copper in change_map else None


def yan_gild_target(coin_id, gild_type):
    data = copper_data()
    coin = data[coin_id]
    if coin["gildTypeId"] is not None:
        return None
    return next((
        key for key, entry in data
        if entry["groupId"] == coin["groupId"] and entry["gildTypeId"] == gild_type
        and "_change_copper_" not in key
    ), None)


def next_yan_coin_key(bag, spent):
    numbers = [int(key.rpartition("_")[-1]) for key in (*(key for key, _ in bag), *spent)]
    return f"c_{max(numbers, default=0) + 1}"


def yan_drawn_keys(bag):
    return [key for key, coin in bag if coin["isDrawn"]]


def put_back_yan_sky_copper(current, keep=()):
    copper = current["module"]["copper"]
    bag = copper["bag"]
    for key, coin in bag:
        if not coin["isDrawn"] or key in keep:
            continue
        coin["isDrawn"] = False
        for fields in copper_effects(coin["id"], "copper_exchange", "PUT_BACK"):
            if fields["id"]["valueStr"] in copper_data():
                coin["id"] = fields["id"]["valueStr"]
                coin["layer"] = 0
    if not keep:
        copper["redrawCost"] = REDRAW_UNAVAILABLE


def yan_redraw_price(grade, done):
    """The kit price of the next redraw on a floor that already had `done` of them."""
    if grade >= REDRAW_HARD_GRADE:
        return REDRAW_HARD_COSTS[min(done, len(REDRAW_HARD_COSTS) - 1)]
    return (1 if done else 0) + (1 if grade >= REDRAW_SURCHARGE_GRADE else 0)


def yan_freeze_price(count):
    """The gold price of keeping `count` coins through a redraw."""
    costs = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["moduleConsts"][
        "copperDrawFreezeCostCount"
    ].copy()
    return 0 if count < 1 else costs[min(count, len(costs)) - 1]


def sync_yan_redraw_cost(current, done):
    """Show the next redraw price on the coin box, or one the box reads as unaffordable when nothing is drawn."""
    copper = current["module"]["copper"]
    drawn = yan_drawn_keys(copper["bag"])
    cost = yan_redraw_price(current["game"]["modeGrade"], done) if drawn else REDRAW_UNAVAILABLE
    if copper["redrawCost"] != cost:
        copper["redrawCost"] = cost


def redraw_yan_copper(current, rng_key, frozen):
    """Put back the drawn coins not frozen and draw as many fresh ones from the unfrozen bag, as the sky draw does.

    Returns the items granted, every drawn key and the divination event id.
    """
    bag = current["module"]["copper"]["bag"]
    count = len(yan_drawn_keys(bag)) - len(frozen)
    put_back_yan_sky_copper(current, frozen)
    pool = [key for key, _ in bag if key not in frozen]
    gained, high_coins = cast_yan_coins(current, Random(rng_key).sample(pool, count))
    drawn = yan_drawn_keys(bag)
    return [*gained, *grant_yan_draw_squad_rewards(current, high_coins)], drawn, yan_divination(bag, drawn)


ENTRY = ThemeModule(id="COPPER")
