"""rogue_2 水月与深蓝之树, module DICE: 骰子 and the check of a new floor (modules.rogue_2.dice)."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.run_random import randint
from ..base import ThemeModule
from ..challenge import challenge_variant
from ..game import (
    RUN_PROGRESS, roguelike_pending, roguelike_theme, record_roguelike_fact,
)
from ..relics import relic_fields
from .battle import DICE_ITEM
from .challenge import DEEP_REJECTION
from .mutation import apply_water_mutation, run_kind, water_mutation
from .san_check import WATER_RULES, lamp_range
from .virtue import GAINED, draw_virtue, gain_virtue


WATER_REROLL_AVAILABLE = "waterSanRerollAvailable"
WATER_SELF_REVIEW = "rogue_2_outbuff_36"
SPENT_GAIN = "gain_on_dice_roll"
# The groups by which 倾听呼唤 rolls on a new floor, for those of the ranges of 灯火.
LISTENING_GROUPS = {f"rogue_2_dicegroup_{number}": f"rogue_2_dicegroup_{number + 18}" for number in range(1, 5)}


def water_dice_definition(current):
    dice = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_2"]["dice"]["dice"]
    return dice[current["module"]["dice"]["id"]]


def water_battle_dice_buffs(current, theme, *, limit=None):
    count = current["module"]["dice"]["count"]
    if limit is not None:
        count = min(count, limit)
    if not count:
        return []
    battle_item = water_dice_definition(current)["battleDiceId"]
    buffs = theme["relics"][battle_item]["buffs"].copy()
    for buff in buffs:
        for field in buff["blackboard"]:
            if field["key"] == "cnt":
                field["value"] = count
    return buffs


def dice_table():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_2"]["dice"]


def roll_die(current, group):
    """A roll of the run's die and the diceEvents row of this group which it lands on."""
    roll = randint(1, water_dice_definition(current)["diceFaceCount"])
    event = min(
        (row for _, row in dice_table()["diceEvents"] if row["diceGroupId"] == group and row["dicePointMax"] >= roll),
        key=lambda row: row["dicePointMax"],
    )
    return roll, event


def die_event(result, rerolls=0):
    """The pending event which shows a roll."""
    return {"index": "e_10", "type": "DICE", "content": {"dice": {"result": result, "rerollCount": rerolls}}}


def dice_spent(route, current, count, source):
    """Record dice which are gone and pay what the held relics give for each."""
    record_roguelike_fact(route.player_data, "item_cost", itemId=DICE_ITEM, count=count, source=source)
    route.pay_relic_items(current, [
        (fields["id"]["valueStr"], int(fields["count"]["value"]) * count)
        for fields in relic_fields(roguelike_theme(route.theme_id), current["inventory"], SPENT_GAIN)
    ])


def spend_die(route, current, source):
    current["module"]["dice"]["count"] -= 1
    dice_spent(route, current, 1, source)


def upgrade_die(route, current):
    """Turn the die of the run into its better form, once; the dice table names it."""
    if "dice" in current["module"]:
        route.apply_squad_dice(roguelike_theme(route.theme_id), current)
        if (better := water_dice_definition(current)["upgradeDiceId"]) is not None:
            current["module"]["dice"]["id"] = better


def water_dice_result(current, theme, progress, mutation_id=None):
    group = lamp_range(current)["diceGroupId"]
    if GAINED in progress:
        group = LISTENING_GROUPS[group]
    roll, event = roll_die(current, group)
    result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": group}
    if event["showType"] == "MUTATION":
        affected = water_mutation(
            current, 2 if event["diceResultClass"] == "VERYBAD" else 1, mutation_id=mutation_id,
        )
        if affected["chars"]:
            result["mutation"] = affected
    elif event["showType"] == "VIRTUE":
        result["virtue"] = draw_virtue(current, theme, progress)
    return result, event["canReroll"]


def die_due(progress, preset):
    """Whether this run rolls on every new floor."""
    return WATER_RULES in progress or preset in DEEP_REJECTION


def new_floor_waits(current):
    """Whether a floor just entered still waits for its first move, or first for its die."""
    player = current["player"]
    if player["state"] == "WAIT_MOVE" and not len(player["pending"]):
        return True
    return roguelike_pending(current, "DICE") is not None


def queue_floor_die(route, current):
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    kind = run_kind(progress, challenge_variant(current["game"]))
    result, can_reroll = water_dice_result(current, roguelike_theme(route.theme_id), progress, kind)
    available = (
        can_reroll and progress.get(WATER_REROLL_AVAILABLE, False)
        and current["module"]["dice"]["count"] > 0
    )
    current["player"]["state"] = "PENDING"
    current["player"]["pending"] = [die_event(result, int(available))]


def reroll_floor_die(route, current, die):
    stash = current["module"]["dice"]
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    if not die["rerollCount"] or not stash["count"] or not progress.get(WATER_REROLL_AVAILABLE):
        route.response.update(result=1, error="Unavailable Integrated Strategies reroll")
        return
    spend_die(route, current, "reroll")
    progress[WATER_REROLL_AVAILABLE] = False
    queue_floor_die(route, current)


def resolve_floor_die(route, current, pending):
    die = pending["content"]["dice"]
    action = route.request_json.get("choice")
    if action == "REROLL":
        reroll_floor_die(route, current, die)
        return
    if action != "LEAVE":
        route.response.update(result=1, error="Unknown Integrated Strategies dice action")
        return

    result = die["result"]
    if "mutation" in result:
        apply_water_mutation(route, current, result["mutation"])
    if "virtue" in result:
        for _, virtue_id in result["virtue"]:
            gain_virtue(route, current, virtue_id)
    current["player"]["state"] = "WAIT_MOVE"
    current["player"]["pending"] = []
    cursor = current["player"]["cursor"]
    record_roguelike_fact(
        route.player_data, "dice_resolve", floor=cursor["zone"] - route.get_zone_idx(0) + 1,
        roll=result["diceRoll"], groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
    )


ENTRY = ThemeModule(id="DICE")
