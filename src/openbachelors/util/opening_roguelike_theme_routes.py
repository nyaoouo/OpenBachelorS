from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_challenge import WATER_PERCEPTION, opening_challenge_variant
from .opening_roguelike_mizuki_endings import (
    ASCENSION_CHOICES,
    ASCENSION_RELICS,
    ASCENSION_SCENE,
    MEMORIES,
    MIZUKI_ASCENSION,
    RITUAL_SCENE,
    TREE,
    mizuki_ascension_choices,
    mizuki_ascension_effect,
    mizuki_ascension_floor,
)
from .opening_roguelike_mizuki_knight import GRACE83, MIZUKI_KNIGHT, mizuki_knight_floor
from .opening_roguelike_phantom_ending import PHANTOM_SILENCE, phantom_silence_floor
from .opening_roguelike_route import route_scene
from .run_random import randint, sample


THEME_ROUTES = "themeRoutes"
WATER_REROLL_AVAILABLE = "waterSanRerollAvailable"
WATER_SELF_REVIEW = "rogue_2_outbuff_36"
WATER_PERCEPTION_MUTATION = "rogue_2_mutation_7"

INVITATION = "rogue_1_relic_m19"
STAND_IN = "rogue_1_relic_m20"
INSIGHT = "rogue_1_relic_m21"
PHANTOM_INVITATION_SCENE = "scene_hidden1_enter"
PHANTOM_FOLLOWERS_SCENE = "scene_hidden2_enter"
PHANTOM_SCENES = {
    PHANTOM_INVITATION_SCENE: ("choice_hidden1_1", "choice_hidden1_2"),
    "scene_hidden1_1": ("choice_leave",),
    "scene_hidden1_2": ("choice_leave",),
    PHANTOM_FOLLOWERS_SCENE: ("choice_hidden2_1", "choice_hidden2_2"),
    "scene_hidden2_1": ("choice_leave",),
    "scene_hidden2_2": ("choice_leave",),
}

BISHOP = "rogue_2_relic_curse_7"
HEART = "rogue_2_relic_curse_8"
WATER_RESEARCH_SCENE = "scene_ro2_bossb1_enter"
WATER_HEART_SCENE = "scene_ro2_bossb2_enter"
WATER_ASCENSION_SCENES = {
    "scene_ro2_bossb1_3", RITUAL_SCENE, "scene_ro2_bossc2_1", "scene_ro2_bossc2_2",
    ASCENSION_SCENE, *(choice.replace("choice_", "scene_", 1) for choice in ASCENSION_CHOICES),
}
WATER_SCENES = {
    WATER_RESEARCH_SCENE: ("choice_ro2_bossb1_1", "choice_ro2_bossb1_2", "choice_ro2_bossb1_4"),
    "scene_ro2_bossb1_1": ("choice_leave",),
    "scene_ro2_bossb1_2": ("choice_leave",),
    WATER_HEART_SCENE: ("choice_ro2_bossb2_6", "choice_leave"),
    "scene_ro2_bossb2_1": ("choice_leave",),
}
CHOICE_REWARD_COUNTS = {
    "choice_hidden1_1": 1,
    "choice_hidden1_2": 2,
    "choice_hidden2_1": 1,
    "choice_ro2_bossb1_1": 1,
    "choice_ro2_bossb1_2": 3,
    "choice_ro2_bossb2_6": 1,
}


def has_route_relic(current, item_id):
    return any(item["id"] == item_id for _, item in current["inventory"]["relic"])


def mizuki_ascension_state(current, progress):
    route = progress.get(MIZUKI_ASCENSION)
    if route is not None:
        relics = {item["id"] for _, item in current["inventory"]["relic"]}
        return {
            **route, "hasMemory": MEMORIES in relics, "hasTree": TREE in relics,
            "hasAscensionRelic": not ASCENSION_RELICS.isdisjoint(relics),
        }


def build_mizuki_ascension_scene(scene_id, lamp, route):
    choices = mizuki_ascension_choices(scene_id, lamp, route) or {}
    costs, rewards = {}, {}
    for choice in choices:
        relic, delta, _ = mizuki_ascension_effect(choice)
        if relic is not None:
            rewards[choice] = [(relic, 1)]
        if delta > 0:
            rewards[choice] = [("rogue_2_san", delta)]
        elif delta < 0:
            costs[choice] = [("rogue_2_san", -delta)]
    pending = route_scene("rogue_2", scene_id, choices, rewards, costs=costs)
    pending["content"]["scene"]["choices"] = {choice: int(enabled) for choice, enabled in choices.items()}
    return pending


def initialize_water(current, sanity):
    current["module"]["san"] = {"sanity": sanity}
    current["module"]["dice"] = {"id": "rogue_2_dice_1", "count": 1}


def initialize_theme_route(theme, current, record, progress):
    if theme == "rogue_1":
        previous_ending = "ro_ending_2"
    elif theme == "rogue_2":
        previous_ending = "ro2_ending_2"
        if opening_challenge_variant(current["game"]) != WATER_PERCEPTION:
            initialize_water(current, 100)
    else:
        return
    normal_endings = record.get("endingCnt", {}).get("NORMAL", {})
    progress[THEME_ROUTES] = (
        current["game"]["mode"] in ("NORMAL", "EASY")
        and normal_endings.get(previous_ending, 0) > 0
    )


def theme_floor_route(current, progress, floor, phantom_stage):
    if THEME_ROUTES not in progress:
        return None
    unlocked = progress[THEME_ROUTES]
    theme = current["game"]["theme"]
    stages = None
    scene = None
    extra_floor = False
    extra_scene = None
    if theme == "rogue_1":
        if floor == 3 and unlocked:
            scene = PHANTOM_INVITATION_SCENE
        elif floor == 4 and progress.get("phantomFinale"):
            scene = "scene_side1_enter"
        elif floor == 5:
            stages = (phantom_stage,)
            extra_floor = has_route_relic(current, STAND_IN)
            if extra_floor:
                scene = PHANTOM_FOLLOWERS_SCENE
        elif floor == 6:
            stages = ("ro1_b_8",)
        if progress.get(PHANTOM_SILENCE):
            relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
            if silence := phantom_silence_floor(floor, relic_ids):
                stages = silence["stages"] or stages
                extra_floor = extra_floor or silence["extra_floor"]
                if scene is None:
                    scene = silence["scene"]
                else:
                    extra_scene = silence["scene"]
    elif theme == "rogue_2":
        if knight := progress.get(MIZUKI_KNIGHT):
            if plan := mizuki_knight_floor(knight, floor=floor, has_relic=has_route_relic(current, GRACE83)):
                return plan
        if plan := mizuki_ascension_floor(mizuki_ascension_state(current, progress), floor):
            return plan
        if floor == 3 and unlocked:
            scene = WATER_RESEARCH_SCENE
        elif floor == 5:
            stages = ("ro2_b_4",)
            extra_floor = has_route_relic(current, BISHOP)
            if extra_floor and current["module"]["san"]["sanity"] >= 20:
                scene = WATER_HEART_SCENE
        elif floor == 6:
            stages = ("ro2_b_6",)
    route = {"stages": stages, "scene": scene, "extra_floor": extra_floor}
    if extra_scene is not None:
        route["extra_scene"] = extra_scene
    return route


def can_continue_ending(current, progress, stage_id):
    if not progress.get(THEME_ROUTES):
        return False
    if stage_id in ("ro1_b_6", "ro1_b_7"):
        return all(has_route_relic(current, relic) for relic in (INVITATION, STAND_IN, INSIGHT))
    if stage_id == "ro2_b_4":
        return all(has_route_relic(current, relic) for relic in (BISHOP, HEART))
    return False


def change_water_lamp(current, amount):
    lamp = current["module"]["san"]
    before = lamp["sanity"]
    lamp["sanity"] = max(0, min(100, before + amount))
    return lamp["sanity"] - before


def settle_water_perception_lamp(current, life):
    if type(life) not in (int, float) or not 0 <= life < float("inf"):
        return None
    hp = current["player"]["property"]["hp"]
    loss = 10 * (life < hp["current"]) + 5 * (life * 2 < hp["max"])
    if loss:
        change_water_lamp(current, -loss)
    return life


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
            and all(effect["key"] in ("global_buff_normal", "char_ability_new", "char_attribute_add") for _, effect in buff["buffs"])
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
