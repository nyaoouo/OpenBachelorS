"""sandbox_1_tutorial 教程局: the separate world of the 11 training guides, which the first calculation opens."""
from copy import deepcopy

from ....const.filepath import CHARACTER_TABLE
from ....mission.missions import copy_mission_state
from ....quest.stage import COMPLETE, FAILED, PASSED
from ....util.const_json_loader import const_json_loader
from ....util.helper import decode_battle_log
from ....util.run_random import uuid4
from ...run_economy import economy_values
from .base import _apply_operation
from .battle import _drink_cost, _item_drops, _resource_rewards
from .economy import add_balance, can_afford, debit, economy_error, extract_drinks, item_result
from .encounters import _RESULTS, _pay_gains
from .layout import fill_layouts, record_block
from .manager import ACTIVE, EMPTY_PARTS, OpeningReclamationV2, _daily_report, _season
from .missions import _event_choice, refresh_v2_supply
from .progress import PROGRESS_KEY
from .racing import refresh_v2_racing
from .raids import _append_raid, active_raids, settle_raids
from .rift import refresh_v2_rift
from .special import reveal_v2_neighbors


# {"before": the world to come back to, "start": the world at the start of the pending guide, "battle"}, {} afterwards.
TRAINING = "opening_reclamation_v2_training"
_MAP, _ZONE = "sandbox_1_tutorial", "z_1_tutorial"
_RAID_GROUP, _RAID_RUNE, _RAID_ROUTE = "normal_tutorial", "sandbox_1_tutorial", ["nF6AB", "n3839"]
_ENCOUNTER, _EVENT, _GOLD_CHOICE = 9, "event_gold_1", "choice_gold_1_1"
_TOOL_SQUAD = 2
# 森蚺 talks before the guide of these battles; the end of her talk leaves the camera where the guide needs it.
_TALKS = {"nF6AB": "npc_tr01", "n6426": "npc_tr02", "n9985": "npc_tr03"}
_BATTLE = "finish_reclamation_battle"
# The client never reports these guides, so each ends with the request that its last click sends (and its block).
_ENDS = {
    "training_1": ("start_reclamation_battle", "nF6AB"), "training_1_dummy": (_BATTLE, "nF6AB"),
    "training_2": ("extract_drinks", None),
    "training_3": ("start_reclamation_battle", "n6426"), "training_3_dummy": (_BATTLE, "n6426"),
    "training_4": ("next_day", None),
    "training_5": ("start_reclamation_battle", "n9985"), "training_5_dummy": (_BATTLE, "n9985"),
    "training_6": ("craft_item", None), "training_7": ("save_home_buildings", None),
    "training_8": ("choose_event", None), "training_9": ("next_day", None),
    "training_10": ("start_reclamation_battle", "n3839"), "training_10_dummy": (_BATTLE, "n3839"),
}


def in_training(extra):
    return bool(extra.get(TRAINING))


def serves(world, action):
    """The training answers every action while it runs, and the first start of a calculation on the account."""
    if in_training(world.extra):
        return True
    return (
        action == "create_game" and world._game() is None and TRAINING not in world.extra
        and PROGRESS_KEY not in world.extra and not world.theme["collect"]["complete"]["achievement"].copy()
    )


def perform(world, request, action):
    if not in_training(world.extra):
        begin(world)
        return {}
    if action not in _ACTIONS:
        return economy_error("This is not part of the Reclamation training")
    return _ACTIONS[action](world, request)


def _pending(quest_id):
    return [{"id": quest_id, "state": False, "progress": []}]


def _squads(detail):
    roster = detail["tutorialData"]["charRepoData"]
    characters = const_json_loader[CHARACTER_TABLE]
    squads = [{"slots": [], "tools": []} for _ in range(detail["basicConst"]["totalSquadCnt"])]
    for squad, members in zip(squads, economy_values("sandbox_perm", "sandbox_1")["training.squads"]):
        squad["slots"] = [{
            "charInstId": number, "currentEquip": None,
            "skillIndex": 0 if len(characters[roster[str(number)]["charId"]]["skills"]) else -1,
        } for number in members]
    squads[_TOOL_SQUAD]["tools"] = list(economy_values("sandbox_perm", "sandbox_1")["training.tools"])
    return squads


def _start_map(world):
    home = world.detail["mapData"][_MAP]["centerNodeId"]
    nodes, stages = {}, {}
    for depth, (node_id, row) in enumerate(economy_values("sandbox_perm", "sandbox_1")["training.nodes"].items()):
        nodes[node_id] = {
            "zone": _ZONE, "type": row["type"], "state": 2 if depth < 2 else 1, "stageId": row["stage"], "weatherLv": 0,
            "relate": {"pos": list(row["pos"]), "adj": list(row["adj"]), "depth": depth},
        }
        stages[node_id] = {"id": row["stage"], "state": 0, "view": "", "building": [], "action": []}
    stages[home].update(
        animal=[], base=[{"key": world.game_const["baseTrapId"], "pos": [12, 14], "hpRatio": 10000, "isDead": 0}],
    )
    main = {
        "game": {"mapId": _MAP, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": _season(world.game_const, 1), "zone": {_ZONE: {"state": 1, "weather": 0}}, "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {}, "rareAnimal": {}},
        "npc": {"node": {
            node_id: [{
                "id": npc, "instId": number, "type": 1, "enable": True, "dialog": {"1": {}}, "badge": 0,
                "src": {"type": 0, "id": ""},
            }] for number, (node_id, npc) in enumerate(_TALKS.items(), 1)
        }, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }
    fill_layouts(main)
    return main


def begin(world):
    """Put the world of the account aside and open the training."""
    before, basic, status = world._world(), world.detail["basicConst"], world.theme["status"]
    state = {
        "status": {
            "ver": status["ver"], "state": ACTIVE, "ts": world.timestamp, "mode": status["mode"], "exploreMode": True,
            "isRift": False, "isGuide": True, "isChallenge": False,
        },
        "base": {"baseLv": 1},
        "main": _start_map(world),
        "quest": {"pending": _pending("training_1"), "complete": []},
        "troop": {"squad": _squads(world.detail), "food": {}, "usedChar": []},
        "cook": {
            "drink": economy_values("sandbox_perm", "sandbox_1")["training.drinks"],
            "extraDrink": 0, "book": {}, "food": {},
        },
        "build": {
            "book": dict.fromkeys(economy_values("sandbox_perm", "sandbox_1")["training.recipes"], 0),
            "building": {}, "animal": {},
            "tactical": dict(economy_values("sandbox_perm", "sandbox_1")["training.tools"]),
        },
        "bag": {"material": dict(economy_values("sandbox_perm", "sandbox_1")["training.materials"]), "craft": []},
        "bank": {"book": [], "coin": {basic["goldItemId"]: 0, basic["dimensioncoinItemId"]: 0}},
        "tech": {"token": 0, "cent": 0, "unlock": []},
        "buff": {"rune": {"global": world._mode_runes(status["mode"]), "node": {}, "char": {}}},
        **deepcopy(EMPTY_PARTS),
    }
    refresh_v2_rift(state)
    refresh_v2_racing(state)
    refresh_v2_supply(state, world.detail)
    world._restore_world(state)
    world.extra[TRAINING] = {"before": before, "start": world._world()}
    world.summary["day"], world.summary["inChallenge"] = 1, False


def start_by_choice(player_data, timestamp):
    """Open the training on an account that is past it; a run in progress is kept."""
    from ..topics import reclamation_available, refresh_opening_reclamation

    if not reclamation_available(player_data):
        raise ValueError("此存档还没有开放生息演算。")
    refresh_opening_reclamation(player_data, timestamp)
    world = OpeningReclamationV2(player_data, timestamp)
    if in_training(world.extra):
        raise ValueError("此存档已在教程局中。")
    status = world.theme["status"]
    if status["isChallenge"] or "isRift" in status and status["isRift"]:
        raise ValueError("请先在游戏里结束险途或陌域。")
    begin(world)


def leave(world, _request=None):
    """Bring the account back to where it was, after the last guide or when the player gives up."""
    before = world.extra[TRAINING]["before"]
    world._restore_world(before)
    world.extra[TRAINING] = {}
    main = before.get("main")
    world.summary["day"] = main["game"]["day"] if main else 0
    return {}


def _load(world, _request):
    """Entering the map again starts the pending guide anew, also after a battle that was cut off."""
    state = world.extra[TRAINING]
    state.pop("battle", None)
    world._restore_world(deepcopy(state["start"]))
    # An operator taken from the account leaves a gap here, though these are not his.
    world.theme["troop"]["squad"] = _squads(world.detail)
    return {}


def _advance(world, action, node_id=None):
    quest = world.theme["quest"]
    current = quest["pending"].copy()[0]["id"]
    if _ENDS.get(current) != (action, node_id):
        return
    order = world.detail["tutorialData"]["basicConst"]["trainingQuestList"].copy()
    following = order[order.index(current) + 1]
    quest["pending"] = _pending(following)
    if not following.endswith("_dummy"):
        world.extra[TRAINING]["start"] = world._world()


def _start_battle(world, request):
    theme, main, node_id = world.theme, world.theme["main"], request["nodeId"]
    game, node, troop, cook = main["game"], main["map"]["node"][node_id], theme["troop"], theme["cook"]
    previous = world.extra[TRAINING].get("battle")
    if (
        previous and "finish" not in previous and previous["node"] == node_id
        and previous.get("squad") == request["squadIdx"] and previous.get("day") == game["day"]
    ):
        return dict(previous["start"])
    raids = active_raids(main, node_id)
    stage = world.detail["stageData"][node["stageId"]]
    cost = stage["actionCostEnemyRush" if raids else "actionCost"]
    used = troop["usedChar"].copy()
    members = [slot["charInstId"] for slot in troop["squad"].copy()[request["squadIdx"]]["slots"]]
    fresh = [number for number in members if number not in used]
    drinks = _drink_cost(world.detail["basicConst"], len(fresh))
    if node["state"] < 2 or game["ap"] < cost or cook["drink"] < drinks:
        return economy_error("This Reclamation training battle cannot start")
    game["ap"] -= cost
    cook["drink"] -= drinks
    troop["usedChar"] = [*used, *fresh]
    battle_id = str(uuid4())
    start = {
        "battleId": battle_id, "isEnemyRush": bool(raids), "shinyAnimals": {}, "shinyUniEnemy": [], "lureInsect": [],
        "extraRunes": [_RAID_RUNE] if raids else [],
    }
    world.extra[TRAINING]["battle"] = {
        "id": battle_id, "node": node_id, "raids": raids, "squad": request["squadIdx"], "day": game["day"],
        "start": start,
    }
    _advance(world, "start_reclamation_battle", node_id)
    return dict(start)


def _finish_battle(world, request):
    """Settle a battle; the training goes on after a lost one too."""
    try:
        result = decode_battle_log(world.player_data, request["data"])
    except ValueError:
        return economy_error("Invalid Reclamation Algorithm battle result")
    battle, state = world.extra[TRAINING].get("battle"), result.get("completeState")
    if not battle or result.get("battleId") != battle["id"] or state not in (FAILED, PASSED, COMPLETE):
        return economy_error("Reclamation Algorithm battle is no longer active")
    if "finish" in battle:
        return dict(battle["finish"])
    main, node_id = world.theme["main"], battle["node"]
    stage, output = main["stage"]["node"][node_id], _item_drops(world.detail, request["sandboxV2Data"])
    won = state >= PASSED and result.get("giveUp") != 1
    rewards, counts = [], []
    if battle["raids"]:
        counts, _ = settle_raids(main["enemy"]["enemyRush"], battle["raids"], output.get("rushEnemies") or {}, won)
    else:
        rewards = _resource_rewards(world.theme, output.get("entityDroppedThisLevel") or {})
        record_block(stage, output)
        if output.get("exploredMap"):
            stage["view"] = output["exploredMap"]
        stage["state"] = 2 if won else 1
        reveal_v2_neighbors(main["map"], node_id)
        for _, neighbor in main["map"]["node"][node_id]["relate"]["adj"]:
            if main["map"]["node"][neighbor]["type"] == _ENCOUNTER:
                main["event"]["node"][neighbor] = [{
                    "id": _EVENT, "instId": 1, "scene": world.detail["eventData"][_EVENT]["enterSceneId"], "state": 0,
                    "badge": 0, "src": {"type": 0, "id": ""}, "day": main["game"]["day"],
                }]
    finish = {
        "success": won and not (counts and counts[1]), "isEnemyRush": bool(battle["raids"]), "enemyRushCount": counts,
        "rewards": rewards, "randomRewards": [], "costItems": [],
    }
    battle["finish"] = finish
    if node_id in main["npc"]["node"]:
        del main["npc"]["node"][node_id]
    _advance(world, _BATTLE, node_id)
    return dict(finish)


def _discard_ap(world, _request):
    world.theme["main"]["game"]["ap"] = 0
    return {}


def _next_day(world, _request):
    main = world.theme["main"]
    game, raids = main["game"], main["enemy"]["enemyRush"]
    if game["ap"]:
        return economy_error("Reclamation Algorithm decisions remain")
    game["maxDay"], game["day"], game["ap"] = game["day"], game["day"] + 1, game["maxAp"]
    main["map"]["season"] = _season(world.game_const, game["day"])
    main["report"]["daily"] = _daily_report(game["maxDay"])
    world.theme["troop"]["usedChar"] = []
    if game["day"] == 2:
        groups = world.detail["rushEnemyData"]["rushEnemyGroupConfigs"]["NORMAL"]
        group = next(row for _, row in groups if row["enemyGroupKey"] == _RAID_GROUP)
        _append_raid(raids, group, 2, list(_RAID_ROUTE), "", 0)
    else:
        for uid in raids.copy():
            raids[uid]["path"] = raids[uid]["path"].copy()[-1:]
    world.summary["day"] = game["day"]
    _advance(world, "next_day")
    return {}


def _make_drinks(world, request):
    reply = extract_drinks(world, request)
    if "error" not in reply:
        _advance(world, "extract_drinks")
    return reply


def _craft(world, request):
    # The ordinary workshop would count these for missions and achievements.
    item, count, build = request["itemId"], request["count"], world.theme["build"]
    if item not in build["book"]:
        return economy_error("Reclamation recipe is locked")
    costs = {key: amount * count for key, amount in world.detail["craftItemData"][item]["materialItems"]}
    if not can_afford(world.theme["bag"]["material"], costs):
        return economy_error("Not enough Reclamation materials")
    debit(world.theme["bag"]["material"], costs)
    add_balance(build["building"], item, count)
    _advance(world, "craft_item")
    return {"item": item_result(item, count), "toSquad": False}


def _build(world, request):
    theme, stage = world.theme, world.theme["main"]["stage"]["node"][request["nodeId"]]
    buildings, inventory, materials, coins = map(copy_mission_state, (
        stage["building"], theme["build"]["building"], theme["bag"]["material"], theme["bank"]["coin"],
    ))
    for operation in request["operation"]:
        if not _apply_operation(operation, buildings, [], inventory, materials, coins, world.detail, True, 0):
            return economy_error("Reclamation building operation is not available")
    stage["building"], theme["build"]["building"], theme["bag"]["material"] = buildings, inventory, materials
    _advance(world, "save_home_buildings")
    return {}


def _choose(world, request):
    main, node_id, choice = world.theme["main"], request["nodeId"], _event_choice(world, request)
    game = main["game"]
    if choice is None or game["ap"] < choice["costAction"]:
        return economy_error("Unknown Reclamation event choice")
    if choice["type"] == "LEAVE":
        return {"success": True, "items": [], "finish": True}
    row, items = main["event"]["node"][node_id].copy()[0], []
    game["ap"] -= choice["costAction"]
    finish = request["choiceId"] != _GOLD_CHOICE
    if finish:
        row["state"] = 1
        main["stage"]["node"][node_id]["state"] = 2
    else:
        items = _pay_gains(world, _RESULTS["gold_1_1"][1])
        row["scene"] = "scene_gold_1_1"
    main["event"]["node"][node_id] = [row]
    if finish:
        _advance(world, "choose_event")
    return {"success": True, "items": items, "finish": finish}


# By the action of the ordinary world that the route would call.
_ACTIONS = {
    "create_game": lambda world, request: {}, "guide_load": _load, "settle_game": leave,
    "start_reclamation_battle": _start_battle, _BATTLE: _finish_battle,
    "discard_ap": _discard_ap, "next_day": _next_day, "settle_day": lambda world, request: {},
    "extract_drinks": _make_drinks, "craft_item": _craft, "save_home_buildings": _build, "choose_event": _choose,
}
