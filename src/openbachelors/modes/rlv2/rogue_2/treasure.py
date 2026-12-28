"""rogue_2 水月与深蓝之树: 漂流秘匣, a chest of a won battle which a key or a die opens, or a weapon smashes."""
from random import Random

from ....const.json_const import true, false
from ...run_economy import economy
from ..game import roguelike_pending, roguelike_theme, record_roguelike_fact
from ..items import available_run_relics
from ..meta import roguelike_talent_ids
from ..relic_draw import draw_relics
from ..side_route import route_item_count, spend_route_item
from .battle import KEY_ITEM
from .dice import dice_table, die_event, roll_die, spend_die


TREASURE = "rogue_2_treasure"
TALENT = "rogue_2_outbuff_2"
DICE_GROUP = "rogue_2_dicegroup_9"
# `subIndex` of the three ways in the table.
KEY, DICE, SMASH = "0", "1", "2"


def _draws(route, current, purpose):
    zone, node = current["player"]["cursor"]["zone"], route.get_current_node()["index"]
    return Random(f"{route.procedural_seed()}:{purpose}:{zone}:{node}")


def treasure_drops(route, current):
    """The reward groups a won battle adds: the chest with its three ways, or nothing."""
    if (
        route.procedural_seed() is None
        or _draws(route, current, "treasure").random() >= economy("treasure.chance")
        or TALENT not in roguelike_talent_ids(route.player_data, route.theme_id, current["game"])
    ):
        return []
    return [(TREASURE,) * 3]


def treasure_die_waits(current):
    """Whether the die of a chest lies above the reward page."""
    pending = current["player"]["pending"]
    return len(pending) > 1 and pending[0]["type"] == "DICE" and pending[1]["type"] == "BATTLE_REWARD"


def _closed_treasure(groups):
    return next((
        group for group in groups
        if not group["done"] and any(item["id"] == TREASURE for item in group["items"])
    ), None)


def chosen_treasure(current, request):
    """Whether the reward a request chooses is a closed chest, on a reward page with nothing above it."""
    pending = current["player"]["pending"]
    if not len(pending) or pending[0]["type"] != "BATTLE_REWARD":
        return False
    group = _closed_treasure(pending[0]["content"]["battleReward"]["rewards"].copy())
    return group is not None and str(group["index"]) == str(request.get("index"))


def _empty_treasure(route, current, prize):
    """Mark the chest done and lay what was in it beside the other rewards."""
    pending = current["player"]["pending"].copy()
    groups = pending[0]["content"]["battleReward"]["rewards"]
    _closed_treasure(groups)["done"] = true
    if prize is not None:
        item_id, count = prize
        groups.append({
            "index": max(int(group["index"]) for group in groups) + 1, "done": false,
            "items": [{"sub": 0, "id": item_id, "count": count}],
        })
    current["player"]["pending"] = pending


def _relic_prize(route, current):
    pending = roguelike_pending(current, "BATTLE_REWARD")
    shown = {item["id"] for group in pending["content"]["battleReward"]["rewards"].copy() for item in group["items"]}
    relics = available_run_relics(
        roguelike_theme(route.theme_id), current["inventory"], troop=current["troop"],
        grade=current["game"]["modeGrade"],
    )
    picked = draw_relics(
        _draws(route, current, "treasure-relic"), [row for row in relics if row[0] not in shown],
        weights=economy("free.relic_rarity"),
    )
    return (picked[0][0], 1) if picked else None


def open_treasure(route, current):
    """/rlv2/chooseBattleReward on the chest: `sub` is the way taken."""
    way = str(route.request_json.get("sub"))
    if way == KEY and route_item_count(route.theme_id, current, KEY_ITEM):
        spend_route_item(route.theme_id, current, KEY_ITEM, 1)
        record_roguelike_fact(route.player_data, "item_cost", itemId=KEY_ITEM, count=1, source="treasure")
        _empty_treasure(route, current, _relic_prize(route, current))
    elif way == DICE and "dice" in current["module"] and current["module"]["dice"]["count"] > 0:
        spend_die(route, current, "treasure")
        roll, event = roll_die(current, DICE_GROUP)
        result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": DICE_GROUP}
        current["player"]["pending"] = [die_event(result), *current["player"]["pending"].copy()]
    elif way == SMASH:
        _empty_treasure(route, current, None)
    else:
        route.response.update(result=1, error="Unavailable way to open the chest")


def resolve_treasure_die(route, current, pending):
    if route.request_json.get("choice") != "LEAVE":
        route.response.update(result=1, error="Unknown Integrated Strategies dice action")
        return
    result = pending["content"]["dice"]["result"]
    current["player"]["pending"] = current["player"]["pending"].copy()[1:]
    if dice_table()["diceEvents"][result["diceEventId"]]["diceResultClass"] == "GOOD":
        prize = _relic_prize(route, current)
    else:
        prize = roguelike_theme(route.theme_id)["gameConst"]["goldItemId"], economy("treasure.coins")
    _empty_treasure(route, current, prize)
    record_roguelike_fact(
        route.player_data, "dice_resolve", floor=route.logical_floor(current["player"]["cursor"]["zone"]),
        roll=result["diceRoll"], groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
    )
