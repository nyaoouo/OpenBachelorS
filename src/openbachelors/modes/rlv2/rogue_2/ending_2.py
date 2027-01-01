"""rogue_2 水月与深蓝之树: ending 2 静谧时代 and its knight."""
from ..battle_report import report_stats, unit_deaths
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..progress import ordinary_map
from ..route import has_route_relic, route_scene
from .battle import DICE_ITEM
from .dice import dice_table, die_event, roll_die, spend_die


MIZUKI_KNIGHT = "mizukiKnight"
GRACE83 = "rogue_2_relic_grace_83"
KNIGHT_SCENE = "scene_ro2_bossa1_enter"
KNIGHT_JOIN_SCENE = "scene_ro2_bossa1_1"
KNIGHT_REFUSE_SCENE = "scene_ro2_bossa1_2"
KNIGHT_SCENES = (KNIGHT_SCENE, KNIGHT_JOIN_SCENE, KNIGHT_REFUSE_SCENE)
KNIGHT_JOIN_CHOICE = "choice_ro2_bossa1_1"
KNIGHT_CALL_CHOICE = "choice_ro2_bossa1_2"
KNIGHT_SILENT_CHOICE = "choice_ro2_bossa1_3"
KNIGHT_DECLINE_CHOICE = "choice_ro2_bossa1_4"
KNIGHT_BOSS_STAGE = "ro2_b_5"

ESCORT_BOSSES = {
    "ro2_b_1": "trap_079_allydonq",
    "ro2_b_1_b": "trap_079_allydonq",
    "ro2_b_2": "trap_079_allydonq",
    "ro2_b_2_b": "trap_079_allydonq",
    "ro2_b_3": "trap_079_allydonq#1",
    "ro2_b_3_b": "trap_079_allydonq#1",
}
FOURTH_FLOOR_STAGES = frozenset(
    f"ro2_{kind}_4_{index}" for kind in ("n", "e") for index in range(1, 9)
)


def offer_knight_route(game, record):
    if game["theme"] != "rogue_2" or not ordinary_map(game):
        return None

    endings = record["endingCnt"] if "endingCnt" in record else {}
    normal = endings["NORMAL"] if "NORMAL" in endings else {}
    if game["mode"] == "CHALLENGE" or "ro2_ending_1" in normal and normal["ro2_ending_1"] > 0:
        return {"phase": "offered"}


def knight_choices(scene_id, hope, dice):
    if scene_id == KNIGHT_SCENE:
        return {
            KNIGHT_JOIN_CHOICE: hope >= 2, KNIGHT_CALL_CHOICE: dice >= 1,
            KNIGHT_SILENT_CHOICE: True, KNIGHT_DECLINE_CHOICE: True,
        }
    if scene_id in (KNIGHT_JOIN_SCENE, KNIGHT_REFUSE_SCENE):
        return {"choice_leave": True}


def knight_scene(theme_id, current, scene_id):
    population = current["player"]["property"]["population"]
    dice = current["module"]["dice"]["count"]
    choices = knight_choices(scene_id, population["max"] - population["cost"], dice)
    pending = route_scene(
        theme_id, scene_id, choices,
        {KNIGHT_JOIN_CHOICE: [(GRACE83, 1)], KNIGHT_SILENT_CHOICE: [("rogue_2_population", 2)]},
        costs={KNIGHT_JOIN_CHOICE: [("rogue_2_population", 2)], KNIGHT_CALL_CHOICE: [(DICE_ITEM, 1)]},
    )
    pending["content"]["scene"]["choices"] = {choice: int(enabled) for choice, enabled in choices.items()}
    return pending


def knight_bind(route, *, successor_node_id, successor_stage_id):
    if (
        route is not None and route["phase"] == "offered"
        and successor_node_id and successor_stage_id in ESCORT_BOSSES
    ):
        return {"phase": "bound", "nodeId": successor_node_id, "stageId": successor_stage_id}


def knight_activation(route, *, floor, node_id, stage_id, has_relic):
    if route is None or not has_relic:
        return None
    phase = route["phase"]
    if floor == 3 and phase == "bound" and (route["nodeId"], route["stageId"]) == (node_id, stage_id):
        return ESCORT_BOSSES.get(stage_id)
    if (
        floor == 4 and phase in ("escorted", "fourth_floor_clear")
        and stage_id in FOURTH_FLOOR_STAGES
    ):
        return "trap_079_allydonq#1"


def knight_acknowledge(route, *, floor, node_id, stage_id, battle, has_relic):
    if (
        battle is None or not battle["won"]
        or (battle["floor"], battle["nodeId"], battle["stageId"]) != (floor, node_id, stage_id)
    ):
        return None
    if not knight_activation(
        route, floor=floor, node_id=node_id, stage_id=stage_id, has_relic=has_relic,
    ):
        return None

    # An acknowledged victory is the local escort condition.
    if floor == 3:
        return {**route, "phase": "escorted"}
    if route["phase"] == "escorted":
        return {**route, "phase": "fourth_floor_clear"}


def knight_floor(route, *, floor, has_relic):
    if route is None:
        return None
    if floor == 3 and route["phase"] == "offered":
        return {"scene": KNIGHT_SCENE, "stages": None, "extra_floor": False}
    if floor == 5 and route["phase"] in ("escorted", "fourth_floor_clear") and has_relic:
        return {"scene": None, "stages": (KNIGHT_BOSS_STAGE,), "extra_floor": False}


def bind_knight(route, current, choice):
    """The escort which this choice of 狂徒妄念 would start; None where the node cannot."""
    shown = current["player"]["pending"].copy()[0]["content"]["scene"]["choices"]
    node = route.get_current_node()
    if (
        choice not in shown or not shown[choice] or current["player"]["cursor"]["zone"] != route.get_zone_idx(2)
        or "realContent" not in node or node["realContent"]["scene"] != KNIGHT_SCENE or len(node["next"]) != 1
    ):
        return None
    position = node["next"][0]
    nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
    successor = nodes[route.get_node_idx(position["x"], position["y"])]
    return knight_bind(
        route.current_knight_route(), successor_node_id=successor["index"],
        successor_stage_id=successor["stage"] if "stage" in successor else None,
    )


def call_knight(route, current, bound):
    """呼号: spend a die and roll whether he answers."""
    spend_die(route, current, "scene")
    route.record_node_fact("choice_resolve", sceneId=KNIGHT_SCENE, choiceId=KNIGHT_CALL_CHOICE)
    route.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_KNIGHT] = {**bound, "phase": "called"}
    group = dice_table()["diceChoices"][KNIGHT_CALL_CHOICE]
    roll, event = roll_die(current, group)
    result = {"diceRoll": roll, "diceEventId": event["diceEventId"], "diceRuleGroupId": group}
    # The client opens the die of an event only while its scene is still pending below.
    current["player"]["pending"] = [die_event(result), *current["player"]["pending"].copy()]


def knight_falls(route, current, stage_id, won):
    """PRTS: whoever holds 海潮的气息 when the knight dies gets 退行的罗辛南特, and he is gone for the run."""
    const = roguelike_theme(route.theme_id)["gameConst"]
    keepsake = const["trapRewardRelicId"]
    if not has_route_relic(current, GRACE83) or has_route_relic(current, keepsake):
        return
    stats = report_stats(route.player_data, route.request_json, stage_id, won)
    if not unit_deaths(stats, const["specialTrapId"]):
        return
    route.player_data.extra_save.save_obj[RUN_PROGRESS][MIZUKI_KNIGHT] = {"phase": "fallen"}
    route.add_run_relic(keepsake)
    record_roguelike_fact(route.player_data, "item_gain", itemId=keepsake, count=1, source="battle")


def resolve_knight_die(route, current, pending):
    if route.request_json.get("choice") != "LEAVE":
        route.response.update(result=1, error="Unknown Integrated Strategies dice action")
        return
    result = pending["content"]["dice"]["result"]
    answered = dice_table()["diceEvents"][result["diceEventId"]]["diceResultClass"] == "GOOD"
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    knight = progress[MIZUKI_KNIGHT].copy()
    progress[MIZUKI_KNIGHT] = {**knight, "phase": "bound"} if answered else {"phase": "refused"}
    if answered:
        route.add_run_relic(GRACE83)
        record_roguelike_fact(route.player_data, "item_gain", itemId=GRACE83, count=1, source="scene")
    record_roguelike_fact(
        route.player_data, "dice_resolve", floor=3, roll=result["diceRoll"],
        groupId=result["diceRuleGroupId"], eventId=result["diceEventId"],
    )
    route.show_story_scene(KNIGHT_JOIN_SCENE if answered else KNIGHT_REFUSE_SCENE)
