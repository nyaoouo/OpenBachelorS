"""act1sandbox 沙中之火: squads and battles on the blocks of its map."""
from ....quest.stage import COMPLETE, FAILED, PASSED
from ....util.helper import decode_battle_log
from ....util.run_random import uuid4
from ..sandbox_1.battle import _item_drops, _squad_operators, _valid_tools
from ..sandbox_1.layout import BATTLE, roll_layout
from ..sandbox_1.raids import active_raids
from ..sandbox_1.routes import SandboxBasicManager
from .exploration import COMPLETED
from .map import OPEN
from .parts import PARTS
from .stamina import spend, tire
from .table import GATHER_RUNE, TOPIC, rules
from .world import error, told


HOME, MARKET = 1, 13


def _manager(world, request, response):
    return SandboxBasicManager(world.player_data, TOPIC, request, response)


def set_squad(world, request):
    if refused := world.refused():
        return refused
    index, slots, tools = request["index"], request["slots"], request["tools"]
    if not 0 <= index < len(world.theme["troop"]["squad"]):
        return error("Unknown squad")
    if _squad_operators(world.player_data, slots) is None or not _valid_tools(world.detail, tools):
        return error("Unavailable operators or tools")
    _manager(world, request, {}).sandboxPerm_sandboxV2_setSquad()
    return {}


def _refused(world, node_id):
    """A decided run still lets the player into the base."""
    node = world.main["map"]["node"]
    if world.decided() and node_id in node and node[node_id]["type"] == HOME:
        return None
    return world.refused()


def start(world, request):
    node_id, index = request["nodeId"], request["squadIdx"]
    if refused := _refused(world, node_id):
        return refused
    # A repeated request gets its battle back; any other start leaves a battle that was broken off behind.
    previous = world.run.get("battle")
    if previous and "finish" not in previous and (previous["node"], previous["squad"]) == (node_id, index):
        return dict(previous["start"])
    main = world.main
    nodes = main["map"]["node"]
    if node_id not in nodes or nodes[node_id]["state"] != OPEN:
        return error("This block is not open")
    for refuse in PARTS.hooks("battle_refused"):
        if reason := refuse(world, node_id):
            return told(reason)
    node, stage = nodes[node_id], main["stage"]["node"][node_id]
    raids = [] if world.decided() else active_raids(main, node_id)
    visit = node["type"] in (HOME, MARKET) and not raids
    # The base is defended without a decision (its price in the table is 0), also by those without 体力.
    defence = bool(raids) and node["type"] == HOME
    stage_row = world.detail["stageData"][node["stageId"]]
    cost = 0 if visit else stage_row["actionCostEnemyRush" if raids else "actionCost"]
    if main["game"]["ap"] < cost:
        return error("No decision is left today")
    operators = [] if index < 0 else _squad_operators(
        world.player_data, world.theme["troop"]["squad"][index]["slots"].copy(),
    )
    if operators is None:
        return error("Unavailable operators")
    response = {
        "battleId": str(uuid4()), "isEnemyRush": bool(raids), "shinyAnimals": {}, "shinyUniEnemy": [],
        "lureInsect": [], "extraRunes": [GATHER_RUNE],
    }
    if index >= 0:
        _manager(world, request, response).calc_extra_rune()
    roll_layout(stage, (BATTLE,))
    if not visit:
        main["game"]["ap"] -= cost
        # Operators away on a dispatch are absent.
        away = {char for _, row in world.theme["mission"]["squad"] for char in row["charList"].copy()}
        able = [char for char in operators if char not in away]
        operators = (tire if defence else spend)(world, able, rules()["stageStamina"][node["stageId"]])
    attempt = {
        "id": response["battleId"], "node": node_id, "squad": index, "visit": visit, "raids": raids,
        "operators": operators, "day": world.day,
        "free": cost == 0, "completed": stage["state"] == COMPLETED,
    }
    for started in PARTS.hooks("battle_started"):
        started(world, attempt, response)
    world.run["battle"] = {**attempt, "start": response}
    return dict(response)


def finish(world, request):
    attempt = world.run.get("battle")
    result = decode_battle_log(world.player_data, request["data"])
    if (
        not attempt or result.get("battleId") != attempt["id"]
        or result.get("completeState") not in (FAILED, PASSED, COMPLETE)
    ):
        return error("This battle is no longer active")
    if "finish" in attempt:
        return dict(attempt["finish"])
    if refused := _refused(world, attempt["node"]):
        return refused
    output = _item_drops(world.detail, request["sandboxV2Data"])
    retreat = result.get("giveUp") == 1
    outcome = {
        "won": result["completeState"] >= PASSED and not retreat, "retreat": retreat, "rewards": [], "counts": [],
        "randomRewards": [], "costItems": [],
    }
    for finished in PARTS.hooks("battle_finished"):
        finished(world, attempt, output, outcome)
    attempt["finish"] = {
        "success": outcome["won"], "isEnemyRush": bool(attempt["raids"]), "enemyRushCount": outcome["counts"],
        "rewards": outcome["rewards"], "randomRewards": outcome["randomRewards"], "costItems": outcome["costItems"],
    }
    return dict(attempt["finish"])
