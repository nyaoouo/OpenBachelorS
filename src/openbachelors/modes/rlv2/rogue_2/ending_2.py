MIZUKI_KNIGHT = "mizukiKnight"
GRACE83 = "rogue_2_relic_grace_83"
KNIGHT_SCENE = "scene_ro2_bossa1_enter"
KNIGHT_JOIN_SCENE = "scene_ro2_bossa1_1"
KNIGHT_JOIN_CHOICE = "choice_ro2_bossa1_1"
KNIGHT_DECLINE_CHOICE = "choice_ro2_bossa1_4"
KNIGHT_BOSS_STAGE = "ro2_b_5"

ESCORT_BOSSES = {
    "ro2_b_1": "trap_079_allydonq",
    "ro2_b_2": "trap_079_allydonq",
    "ro2_b_3": "trap_079_allydonq#1",
}
FOURTH_FLOOR_STAGES = frozenset(
    f"ro2_{kind}_4_{index}" for kind in ("n", "e") for index in range(1, 9)
)


def mizuki_knight_route(game, record):
    if game["theme"] != "rogue_2" or game["mode"] != "NORMAL" or game["predefined"]:
        return None

    endings = record["endingCnt"] if "endingCnt" in record else {}
    normal = endings["NORMAL"] if "NORMAL" in endings else {}
    if "ro2_ending_2" in normal and normal["ro2_ending_2"] > 0:
        return None
    if "ro2_ending_1" in normal and normal["ro2_ending_1"] > 0:
        return {"phase": "offered"}


def mizuki_knight_choices(scene_id, hope):
    if scene_id == KNIGHT_SCENE:
        return {KNIGHT_JOIN_CHOICE: hope >= 2, KNIGHT_DECLINE_CHOICE: True}
    if scene_id == KNIGHT_JOIN_SCENE:
        return {"choice_leave": True}


def mizuki_knight_bind(route, *, successor_node_id, successor_stage_id):
    if (
        route is not None and route["phase"] == "offered"
        and successor_node_id and successor_stage_id in ESCORT_BOSSES
    ):
        return {"phase": "bound", "nodeId": successor_node_id, "stageId": successor_stage_id}


def mizuki_knight_activation(route, *, floor, node_id, stage_id, has_relic):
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


def mizuki_knight_acknowledge(route, *, floor, node_id, stage_id, battle, has_relic):
    if (
        battle is None or not battle["won"]
        or (battle["floor"], battle["nodeId"], battle["stageId"]) != (floor, node_id, stage_id)
    ):
        return None
    if not mizuki_knight_activation(
        route, floor=floor, node_id=node_id, stage_id=stage_id, has_relic=has_relic,
    ):
        return None

    # An acknowledged victory is the local escort condition.
    if floor == 3:
        return {**route, "phase": "escorted"}
    if route["phase"] == "escorted":
        return {**route, "phase": "fourth_floor_clear"}


def mizuki_knight_floor(route, *, floor, has_relic):
    if route is None:
        return None
    if floor == 3 and route["phase"] == "offered":
        return {"scene": KNIGHT_SCENE, "stages": None, "extra_floor": False}
    if floor == 5 and route["phase"] == "fourth_floor_clear" and has_relic:
        return {"scene": None, "stages": (KNIGHT_BOSS_STAGE,), "extra_floor": False}
