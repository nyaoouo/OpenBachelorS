"""rogue_2 水月与深蓝之树, module DICE: 骰子 (modules.rogue_2.dice)."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.run_random import randint, sample
from ..base import ThemeModule
from ..challenge import opening_challenge_variant
from .challenge import WATER_PERCEPTION


WATER_PERCEPTION_MUTATION = "rogue_2_mutation_7"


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


def water_dice_result(current, theme):
    modules = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_2"]
    dice = modules["dice"]
    lamp = current["module"]["san"]["sanity"]
    lamp_range = min(
        (row for _, row in modules["sanCheck"]["sanRanges"] if lamp <= row["sanMax"]),
        key=lambda row: row["sanMax"],
    )
    group = lamp_range["diceGroupId"]
    sides = water_dice_definition(current)["diceFaceCount"]
    roll = randint(1, sides)
    event = min(
        (row for _, row in dice["diceEvents"] if row["diceGroupId"] == group and row["dicePointMax"] >= roll),
        key=lambda row: row["dicePointMax"],
    )
    result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": group}
    if event["showType"] == "MUTATION":
        preset = opening_challenge_variant(current["game"])
        mutation_id = WATER_PERCEPTION_MUTATION if preset == WATER_PERCEPTION else None
        affected = water_mutation(
            current, 2 if event["diceResultClass"] == "VERYBAD" else 1, mutation_id=mutation_id,
        )
        if affected["chars"]:
            result["mutation"] = affected
    elif event["showType"] == "VIRTUE":
        owned = [buff["buffId"] for _, buff in current["buff"]["squadBuff"]]
        choices = [
            key for key, buff in theme["squadBuffData"]
            if key not in owned and len(buff["buffs"])
            and all(
                effect["key"] in ("global_buff_normal", "char_ability_new", "char_attribute_add")
                for _, effect in buff["buffs"]
            )
        ]
        if choices:
            result["virtue"] = sample(choices, 1)
    return result, event["canReroll"]


def water_mutation(current, count, *, mutation_id=None):
    eligible, existing = [], []
    for inst, char in current["troop"]["chars"]:
        buffs = char["charBuff"].copy() if "charBuff" in char else []
        mutations = [buff for buff in buffs if "_mutation_" in buff]
        if mutations:
            existing.extend(mutations)
        else:
            eligible.append(inst)
    mutation = mutation_id or (existing[0] if existing else "rogue_2_mutation_1")
    return {"id": mutation, "chars": sample(eligible, min(count, len(eligible)))}


def apply_water_mutation(current, mutation):
    chars = current["troop"]["chars"]
    mutation_id = mutation["id"]
    for inst in dict.fromkeys(mutation["chars"].copy()):
        if inst not in chars:
            continue
        char = chars[inst]
        buffs = char["charBuff"].copy() if "charBuff" in char else []
        if mutation_id not in buffs:
            char["charBuff"] = [*buffs, mutation_id]


ENTRY = ThemeModule(id="DICE")
