"""mainline.explore 隐秘战线: the runs, their missions and rewards."""
import copy
import random
from collections.abc import Iterable

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.base import Content
from ..graduation import keep_unique
from ..push_message import message, push
from ..content.requests import json_payload, refused, require_opening_mode
from ..util.player_data import player_data_decorator
from ..util.const_json_loader import ConstJson, ConstJsonLike, const_json_loader
from ..util.faketime import faketime
from ..util.helper import client_bool
from ..mission.missions import grant_mission_reward
from ..quest.stage import PASSED, has_cleared_opening_stage
from ..resource.stock_base import log_off, log_unsupported
from .explore_rules import active_explore_rule_set_id, load_explore_rule_set

# Torappu.PlayerMainlineExplore.GameState and DecisionNodeType (re/explore.md § A).
NONE, WIN, FINISH_NODE, BLOCKING, WAIT_CONFIRM, FAIL = 0, 1, 2, 3, 4, 5
CHECK, EVENT = 1, 2
# Torappu.MissionHoldingState: IN_EFFECT, CONFIRMED (done), FINISHED (claimed).
IN_EFFECT, CONFIRMED, FINISHED = 1, 2, 3
RANDOM = random.SystemRandom()
VALUE_CAP = 999  # R8, PRTS 隐秘战线 page (single source)
HERITAGE_CAP = 50  # R20, PRTS: at most 50 points of the own value
# The lock toast of UILockTarget.YEAR5_EXPLORE names this stage (re/explore.md § D).
OPEN_STAGE = "easy_14-04"
UNLOCK_PUSH = "exploreUnlock"
STAGE_PUSH = "exploreUnlockNewStage"
# R14, PRTS crisis branch table: the options offered after passing a target (None = run start).
BRANCH = {
    None: ("target_1_1",),
    "target_1_1": ("target_2_1", "target_2_2"),
    "target_2_1": ("target_3_1", "target_3_2"),
    "target_2_2": ("target_3_2", "target_3_3"),
    "target_3_1": ("target_4_1", "target_4_2", "target_4_3"),
    "target_3_2": ("target_4_2", "target_4_3", "target_4_4"),
    "target_3_3": ("target_4_3", "target_4_4", "target_4_5"),
}
# R26, cosmetic: control points in the client's 0..400 logic units, one per stage.
MAP_POINTS = ((40, 330), (130, 190), (230, 290), (310, 130), (370, 50))
_VARIANTS = ("21", "22", "23")
_FAMILY = ("easy", "main", "tough")


def _table():
    return const_json_loader[ACTIVITY_TABLE]["fifthAnnivExploreData"]


def _plain(value):
    return value.copy() if isinstance(value, ConstJsonLike) else value


def _is_map(value):
    if isinstance(value, ConstJson):
        return value.is_dict
    return isinstance(value, (dict, ConstJsonLike))


def _get(node, key, default=None):
    return node[key] if key in node else default


def _explore(player_data):
    if "mainline" not in player_data or "explore" not in player_data["mainline"]:
        return None
    explore = player_data["mainline"]["explore"]
    return explore if _is_map(explore) else None


def _store(player_data, create=False):
    save = player_data.extra_save.save_obj
    if create:
        return save.setdefault("opening_content", {}).setdefault("explore", {})
    content = save.get("opening_content")
    store = content.get("explore") if isinstance(content, dict) else None
    return store if isinstance(store, dict) else {}


def _stage_family(stage_id):
    prefix, _, rest = stage_id.partition("_")
    if prefix not in _FAMILY:
        return [stage_id]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    return [f"{kind}_{rest}" for kind in _FAMILY if f"{kind}_{rest}" in stages]


def _family_cleared(player_data, stage_id):
    return any(has_cleared_opening_stage(player_data, member, PASSED) for member in _stage_family(stage_id))


def _gate_ids():
    gates = (row["lockedLevelId"] for _, row in _table()["exploreTargetData"])
    return list(dict.fromkeys(gate for gate in gates if gate))


def _watched_stages():
    return {member for stage_id in (OPEN_STAGE, *_gate_ids()) for member in _stage_family(stage_id)}




def explore_completed_mission_count(player_data) -> int:
    try:
        mission = _plain(player_data["mainline"]["explore"]["outer"]["mission"])
    except (KeyError, TypeError):
        return 0
    if not isinstance(mission, dict):
        return 0
    known = _table()["missionData"]
    return sum(
        1 for key, entry in mission.items()
        if isinstance(entry, dict) and key in known and type(entry.get("state")) is int and entry["state"] in (CONFIRMED, FINISHED)
    )




def _entry_ok(entry):
    entry = _plain(entry)
    if not isinstance(entry, dict):
        return False
    progress = entry.get("progress")
    return (
        type(entry.get("state")) is int and 0 <= entry["state"] <= FINISHED
        and isinstance(progress, list) and len(progress) == 2 and all(type(n) is int for n in progress)
    )


def _mission_limits():
    return {mission_id: row["progressUpLimit"] for mission_id, row in _table()["missionData"]}


def _refresh_structure(explore):
    changed = False
    if "game" not in explore:
        explore["game"] = None
        changed = True
    if "outer" not in explore or not _is_map(explore["outer"]):
        explore["outer"] = {"isOpen": False, "mission": {}, "lastGameResult": None, "historyPaths": []}
        changed = True
    outer = explore["outer"]
    for key, default in (("isOpen", False), ("mission", {}), ("lastGameResult", None), ("historyPaths", [])):
        if key not in outer:
            outer[key] = default
            changed = True
    if not _is_map(outer["mission"]):
        outer["mission"] = {}
        changed = True
    mission = outer["mission"]
    held = _plain(mission)
    limits = _mission_limits()
    for mission_id, limit in limits.items():
        if mission_id not in held or not _entry_ok(held[mission_id]):
            mission[mission_id] = {"state": IN_EFFECT, "progress": [0, limit]}
            changed = True
    for mission_id in held:
        if mission_id not in limits:
            del mission[mission_id]
            changed = True
    return changed


def _release_block(player_data, explore):
    game = _get(explore, "game")
    if not _is_map(game) or "state" not in game or not _is_map(game["state"]):
        return False
    state = game["state"]
    block = _get(state, "blockStageId")
    if _get(state, "state") != BLOCKING or not isinstance(block, str) or not _family_cleared(player_data, block):
        return False
    state["state"] = WAIT_CONFIRM
    state["blockStageId"] = ""
    return True


def _refresh_unlocks(player_data, explore, pushes):
    outer = explore["outer"]
    changed = False
    if _get(outer, "isOpen") is not True and _family_cleared(player_data, OPEN_STAGE):
        outer["isOpen"] = True
        changed = True
        if pushes is not None:
            pushes.append(message(UNLOCK_PUSH, {}))
    seen = _store(player_data).get("gates")
    seen = seen if isinstance(seen, list) else []
    fresh = [gate for gate in _gate_ids() if gate not in seen and _family_cleared(player_data, gate)]
    if fresh:
        _store(player_data, create=True)["gates"] = [*seen, *fresh]
        changed = True
        if pushes is not None and _get(outer, "isOpen") is True:
            pushes.extend(message(STAGE_PUSH, {"stageId": gate}) for gate in fresh)
    return _release_block(player_data, explore) or changed


def sync_explore(player_data, timestamp: int) -> bool:
    explore = _explore(player_data)
    if explore is None:
        log_off("explore:profile", "mainline.explore is missing")
        return False
    changed = _refresh_structure(explore)
    changed = _refresh_unlocks(player_data, explore, None) or changed
    if _get(explore, "game") is None and "run" in _store(player_data):
        del _store(player_data)["run"]
        changed = True
    return changed


def graduate_explore(player_data, timestamp: int) -> None:
    """Every mission not completed yet counts as claimed; a completed one stays claimable."""
    explore = _explore(player_data)
    if explore is None:
        return
    _refresh_structure(explore)
    held = _plain(explore["outer"]["mission"])
    for mission_id, row in _table()["missionData"]:
        if held[mission_id]["state"] == IN_EFFECT:
            keep_unique(player_data, row["rewards"].copy() if row["rewards"] else (), timestamp)
            limit = row["progressUpLimit"]
            explore["outer"]["mission"][mission_id] = {"state": FINISHED, "progress": [limit, limit]}
    sync_explore(player_data, timestamp)


def _hook_refresh(player_data, stage_id, response):
    explore = _explore(player_data)
    if explore is None or "outer" not in explore or not _is_map(explore["outer"]) or stage_id not in _watched_stages():
        return
    pushes = []
    _refresh_unlocks(player_data, explore, pushes)
    push(response, *pushes)


def record_explore_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    _hook_refresh(player_data, attempt["stageId"].removesuffix("#s"), response)


def record_explore_story(player_data, stage_id: str, response: dict, timestamp: int) -> None:
    _hook_refresh(player_data, stage_id, response)


def explore_furniture_rewards(timestamp: int) -> Iterable[dict]:
    for _, row in _table()["missionData"]:
        for reward in (row["rewards"].copy() if row["rewards"] else ()):
            yield {"type": reward["type"], "id": reward["id"], "count": reward["count"]}




def _mission_value(row, context):
    template, param = row["template"], row["param"].copy()
    if template == "PassTargetX":
        return int(param[0] in context["targets"])
    if template == "PassStageX":
        links = {t: _table()["exploreTargetData"][t]["linkStageId"] for t in context["targets"]}
        return int(param[0] in links.values())
    if template == "FinishEventX":
        return int(param[0] in context["events"])
    if template == "FinishGameNTimes":
        return context["wins"]
    if template == "FinishEventNTimes":
        return context["decisions"]
    if template == "ReachAbility":
        wanted = [(key, int(need)) for key, need in zip(param[:3], param[3:6]) if int(need)]
        return int(bool(wanted) and all(context["abilities"].get(key, 0) >= need for key, need in wanted))
    log_unsupported(f"explore:mission/{row['id']}", f"任务进度模板 {template} 本地无法计算，该任务的进度不会推进。")
    return None


def _advance_missions(player_data, explore, game, timestamp):
    """Raises each mission's progress from the run and the counters; completed ones become CONFIRMED."""
    counters = _store(player_data).get("counters")
    counters = counters if isinstance(counters, dict) else {}
    context = {"targets": [], "events": [], "abilities": {}, "wins": counters.get("wins", 0), "decisions": counters.get("decisions", 0)}
    if game is not None:
        context.update(targets=game["log"]["passTargets"], events=game["log"]["passEvents"], abilities=game["state"]["abilities"])
    mission = explore["outer"]["mission"]
    held = _plain(mission)
    completed = 0
    for mission_id, row in _table()["missionData"]:
        entry = held.get(mission_id)
        if not _entry_ok(entry) or entry["state"] != IN_EFFECT:
            continue
        value = _mission_value(row, context)
        if value is None:
            continue
        limit = row["progressUpLimit"]
        value = min(max(entry["progress"][0], value), limit)
        if value == entry["progress"][0] and entry["progress"][1] == limit:
            continue
        mission[mission_id]["progress"] = [value, limit]
        if value >= limit:
            mission[mission_id]["state"] = CONFIRMED
            completed += 1
    if completed:
        from .mission_archive import sync_mission_archive

        sync_mission_archive(player_data, timestamp)
    return completed


def _claimable(held, mission_id):
    entry = held.get(mission_id) if isinstance(mission_id, str) else None
    return _entry_ok(entry) and entry["state"] == CONFIRMED and entry["progress"][0] >= entry["progress"][1]


def claim_missions(player_data, mission_ids) -> list[dict]:
    """Pays every listed completed mission or none; raises ValueError(reason) for a refusal."""
    explore = _explore(player_data)
    if explore is None or "outer" not in explore or not _is_map(explore["outer"]) or "mission" not in explore["outer"]:
        raise ValueError("No mission record")
    if (
        not isinstance(mission_ids, list) or not mission_ids or not all(isinstance(m, str) for m in mission_ids)
        or len(set(mission_ids)) != len(mission_ids)
    ):
        raise ValueError("Invalid mission ids")
    held = _plain(explore["outer"]["mission"])
    table = _table()["missionData"]
    if not isinstance(held, dict) or not all(m in table and _claimable(held, m) for m in mission_ids):
        raise ValueError("A mission cannot be claimed")
    items = []
    for mission_id in mission_ids:
        for reward in (table[mission_id]["rewards"].copy() if table[mission_id]["rewards"] else ()):
            grant_mission_reward(player_data, reward, items)
        explore["outer"]["mission"][mission_id]["state"] = FINISHED
    return items


def claim_mission(player_data, mission_id) -> list[dict]:
    if not isinstance(mission_id, str):
        raise ValueError("Invalid mission id")
    return claim_missions(player_data, [mission_id])




def _half_up(value):
    return int(value + 0.5)


def _keys():
    return _table()["exploreConst"]["choiceValueOrder"].copy()


def _group_index(group_id):
    return [key for key, _ in _table()["exploreGroupData"]].index(group_id)


def _choice_ids(event_id, group_index):
    """R2: 稳健 `_1`, the group's own 灵活 variant `_2<g>`, 激进 `_3`; other events offer all their choices."""
    ids = _table()["exploreEventData"][event_id]["choiceIds"].copy()
    variants = [c for c in ids if c.rsplit("_", 1)[1] in _VARIANTS]
    own = f"2{group_index + 1}"
    return [c for c in ids if c not in variants or c.rsplit("_", 1)[1] == own]


def _rate(values, condition, rate_rules):
    """R4: product over the unmet values of value / requirement, to the exponent; 100 % only when every value is met."""
    ratio, unmet = 1.0, False
    for key, need in condition.items():
        if need > values[key]:
            unmet = True
            ratio *= values[key] / need
    if not unmet:
        return 1.0
    step = rate_rules["step"]
    shaped = int(ratio ** rate_rules["exponent"] / step + 0.5) * step
    return round(min(1.0 - step, max(rate_rules["floor"], shaped)), 6)


def _chain_states(rules, run, passed):
    """(chain, run state, next part index) of every chain whose next part is still to come."""
    states = []
    for chain in rules["series"]["chains"]:
        parts = chain["parts"]
        held = run["chains"].setdefault(chain["id"], {"failed": False, "wait": 0})
        following = next((i for i, part in enumerate(parts) if part["eventId"] not in passed), None)
        states.append((chain, held, following))
    return states


def _draw_events(rules, run, stage_id, index, passed):
    """R1 and R11: the fixed events, at most maxPerDraw series parts, the rest sampled from the stage's pool."""
    per_draw = rules["draw"]["eventsPerDraw"]
    events = [f["eventId"] for f in rules["draw"]["fixed"] if f["stageId"] == stage_id and f["nodeIndex"] == index]
    eligible = [
        (chain, held, following) for chain, held, following in _chain_states(rules, run, passed)
        if not held["failed"] and following is not None and stage_id in chain["parts"][following]["stages"]
    ]
    rolled = [
        item for item in eligible
        if (item[0]["pity"] is not None and item[1]["wait"] >= item[0]["pity"]) or RANDOM.random() < item[0]["drawChance"]
    ]
    shown = []
    room = min(rules["series"]["maxPerDraw"], per_draw - len(events) - 1)
    while rolled and len(shown) < room:
        top = max(held["wait"] for _, held, _ in rolled)
        pick = RANDOM.choice([item for item in rolled if item[1]["wait"] == top])
        rolled = [item for item in rolled if item is not pick]
        shown.append(pick)
    for item in eligible:
        item[1]["wait"] = 0 if any(item is s for s in shown) else item[1]["wait"] + 1
    events += [chain["parts"][following]["eventId"] for chain, _, following in shown]
    events += RANDOM.sample(rules["draw"]["pools"][stage_id], per_draw - len(events))
    return events


def _draw_node(rules, run, game):
    """Draws the three events of the current decision and writes their choices with the rate the roll will use."""
    state = game["state"]
    stage_id, index = state["stageId"], state["stageNodeIndex"]
    events = _draw_events(rules, run, stage_id, index, game["log"]["passEvents"])
    keys = _keys()
    level = rules["levels"][stage_id]
    group = _group_index(state["groupId"])
    choices = []
    for event_id in events:
        for choice_id in _choice_ids(event_id, group):
            row = rules["choices"][choice_id]
            condition = {key: _half_up(row["condition"][key] * level["requirement"][index]) for key in keys}
            delta = {key: _half_up(row["delta"][key] * level["gain"][index]) for key in keys}
            choices.append({
                "eventId": event_id, "choiceId": choice_id, "abilitiesDelta": delta, "abilitiesCondition": condition,
                "successRate": _rate(state["abilities"], condition, rules["successRate"]),
            })
    game["node"] = {"type": EVENT, "event": {"events": events, "choices": choices}}


def _broadcasts(game):
    """R19: every broadcast row of this stage and decision number."""
    state = game["state"]
    for _, row in _table()["broadcastData"]:
        if row["stageId"] == state["stageId"] and row["eventCount"] == state["stageNodeIndex"] and row["id"] not in state["broadCast"]:
            state["broadCast"].append(row["id"])


def _crisis_targets(previous):
    rows = _table()["exploreTargetData"]
    options = []
    for target_id in BRANCH[previous]:
        if target_id in rows:
            options.append(target_id)
        else:
            log_off(f"explore:target/{target_id}", "the branch table names a target the client table lacks")
    return options


def _enabled(game, target_id):
    """R15, the client's check: every value at least the target's, and its required event passed."""
    row = _table()["exploreTargetData"][target_id]
    abilities = game["state"]["abilities"]
    need = row["requireEventId"]
    return all(abilities[key] >= value for key, value in row["targetValues"].copy().items()) and (
        need is None or need in game["log"]["passEvents"]
    )




def _game_ok(game):
    if not isinstance(game, dict):
        return False
    state, node, log = (game.get(key) for key in ("state", "node", "log"))
    if not (isinstance(state, dict) and isinstance(node, dict) and isinstance(log, dict) and isinstance(game.get("map"), dict)):
        return False
    abilities = state.get("abilities")
    event = node.get("event")
    return (
        isinstance(abilities, dict) and all(type(abilities.get(key)) is int for key in _keys())
        and all(isinstance(state.get(key), str) for key in ("groupId", "stageId", "nextStageId", "blockStageId"))
        and all(type(state.get(key)) is int for key in ("state", "stageNodeIndex")) and isinstance(state.get("targets"), list)
        and isinstance(state.get("broadCast"), list) and type(node.get("type")) is int
        and isinstance(event, dict) and isinstance(event.get("choices"), list) and isinstance(event.get("events"), list)
        and isinstance(log.get("passEvents"), list) and isinstance(log.get("passTargets"), list)
        and isinstance(game["map"].get("display"), dict)
    )


def _running(player_data, states=None):
    """(explore node, plain game) of the run in progress; ValueError when there is none or the state is not allowed."""
    explore = _explore(player_data)
    game = _plain(_get(explore, "game")) if explore is not None else None
    if not game:
        raise ValueError("There is no run in progress")
    if not _game_ok(game):
        raise ValueError("The run state is damaged")
    if states is not None and game["state"]["state"] not in states:
        raise ValueError("The run is not in a state that allows this")
    return explore, game


def _run_context(player_data):
    """(rules, run record copy) the next draw plays under; ValueError when no set is usable."""
    stored = _store(player_data).get("run")
    run = copy.deepcopy(stored) if isinstance(stored, dict) else None
    set_id = run.get("set") if run is not None else None
    rules = load_explore_rule_set(set_id)
    if rules is None:
        active = active_explore_rule_set_id()
        rules = load_explore_rule_set(active) if active else None
        if rules is None:
            raise ValueError("No rule set is usable")
        if set_id is not None:
            log_off("explore:run", f"the run's rule set {set_id!r} cannot be loaded, continuing under {active!r}")
        run = run if run is not None else {}
        run["set"] = active
    if not isinstance(run.get("chains"), dict):
        run["chains"] = {}
    return rules, run


def _write_game(explore, game):
    explore["game"] = None
    explore["game"] = game


def _enter_check(game):
    state = game["state"]
    game["node"] = {"type": CHECK, "event": {"events": [], "choices": []}}
    state["state"] = FINISH_NODE if any(_enabled(game, t) for t in state["targets"]) else FAIL


def select_init_group(player_data, group_id, heritage) -> None:
    explore = _explore(player_data)
    if explore is None or "outer" not in explore or not _is_map(explore["outer"]):
        raise ValueError("No explore record")
    heritage = client_bool(heritage)
    if not isinstance(group_id, str) or heritage is None:
        raise ValueError("Invalid request")
    table = _table()
    if group_id not in table["exploreGroupData"]:
        raise ValueError("Unknown group")
    outer = explore["outer"]
    if _get(outer, "isOpen") is not True:
        raise ValueError("隐秘战线 is locked")
    if _plain(_get(explore, "game")):
        raise ValueError("A run is already in progress")
    set_id = active_explore_rule_set_id()
    rules = load_explore_rule_set(set_id) if set_id else None
    if rules is None:
        raise ValueError("No rule set is usable")

    group = table["exploreGroupData"][group_id]
    abilities = group["initialValues"].copy()
    last = _plain(_get(outer, "lastGameResult"))
    if heritage and isinstance(last, dict) and isinstance(last.get("heritageAbilities"), dict):
        own = group["heritageValueType"]
        extra = last["heritageAbilities"].get(own, 0)
        abilities[own] += extra if type(extra) is int else 0
    store = _store(player_data)
    started = store.get("runs_started", 0)
    started = started if type(started) is int else 0
    stages = sorted(((row["stageNum"], stage_id) for stage_id, row in table["exploreStageData"]))
    game = {
        "state": {
            "abilities": abilities, "groupId": group_id, "groupCode": f"{group['code']}-{started + 1:03d}", "state": NONE,
            "targets": _crisis_targets(None), "stageId": "stage_0", "nextStageId": table["exploreStageData"]["stage_0"]["nextStageId"] or "",
            "stageNodeIndex": 0, "blockStageId": "", "broadCast": [], "startTs": int(faketime()),
        },
        "node": {"type": EVENT, "event": {"events": [], "choices": []}},
        "map": {"display": {
            "nodeSeed": RANDOM.randrange(1, 2**31), "pathSeed": RANDOM.randrange(1, 2**31),
            "controlPoints": [{"stageId": stage_id, "pos": {"x": x, "y": y}} for (_, stage_id), (x, y) in zip(stages, MAP_POINTS)],
        }},
        "log": {"passEvents": [], "passTargets": []},
    }
    run = {"set": set_id, "chains": {}}
    _broadcasts(game)
    _draw_node(rules, run, game)

    stored = _store(player_data, create=True)
    stored["runs_started"] = started + 1
    stored["run"] = run
    _write_game(explore, game)


def select_event_choice(player_data, index) -> dict:
    explore, game = _running(player_data, (NONE, FINISH_NODE))
    if game["node"]["type"] != EVENT:
        raise ValueError("The run is not at an event")
    choices = game["node"]["event"]["choices"]
    if type(index) is not int or not 0 <= index < len(choices):
        raise ValueError("Invalid option index")
    rules, run = _run_context(player_data)
    table = _table()
    choice = choices[index]
    state = game["state"]
    success = RANDOM.random() < choice["successRate"]
    if success:
        for key, value in choice["abilitiesDelta"].items():
            state["abilities"][key] = min(VALUE_CAP, state["abilities"][key] + value)
        if choice["eventId"] not in game["log"]["passEvents"]:
            game["log"]["passEvents"].append(choice["eventId"])
    for chain in rules["series"]["chains"]:
        if any(part["eventId"] == choice["eventId"] for part in chain["parts"]):
            held = run["chains"].setdefault(chain["id"], {"failed": False, "wait": 0})
            if success:
                held["wait"] = 0
            else:
                held["failed"] = True
    state["stageNodeIndex"] += 1
    state["state"] = FINISH_NODE
    _broadcasts(game)
    if state["stageNodeIndex"] < table["exploreStageData"][state["stageId"]]["eventCount"]:
        _draw_node(rules, run, game)
    else:
        _enter_check(game)

    stored = _store(player_data, create=True)
    stored["run"] = run
    counters = stored.setdefault("counters", {})
    counters["decisions"] = counters.get("decisions", 0) + 1
    _write_game(explore, game)
    _advance_missions(player_data, explore, game, int(faketime()))
    return {"success": success, "abilitiesDelta": choice["abilitiesDelta"] if success else {}, "choiceChose": choice["choiceId"]}


def select_target_choice(player_data, index) -> None:
    explore, game = _running(player_data, (NONE, FINISH_NODE))
    state = game["state"]
    if game["node"]["type"] != CHECK:
        raise ValueError("The run is not at a crisis")
    if type(index) is not int or not 0 <= index < len(state["targets"]):
        raise ValueError("Invalid option index")
    target_id = state["targets"][index]
    if target_id not in _table()["exploreTargetData"] or not _enabled(game, target_id):
        raise ValueError("The option's requirements are not met")
    row = _table()["exploreTargetData"][target_id]
    game["log"]["passTargets"].append(target_id)
    gate = row["lockedLevelId"]
    if row["isEnd"]:
        state.update(state=WIN, blockStageId="")
    elif gate and not _family_cleared(player_data, gate):
        state.update(state=BLOCKING, blockStageId=gate)
    else:
        state.update(state=WAIT_CONFIRM, blockStageId="")
    _write_game(explore, game)
    _advance_missions(player_data, explore, game, int(faketime()))


def confirm_pass_target(player_data) -> None:
    explore, game = _running(player_data, (WAIT_CONFIRM,))
    state, table = game["state"], _table()
    passed = game["log"]["passTargets"]
    row = table["exploreTargetData"][passed[-1]] if passed and passed[-1] in table["exploreTargetData"] else None
    if row is None or row["isEnd"] or passed[-1] not in BRANCH:
        raise ValueError("There is no crisis to confirm")
    rules, run = _run_context(player_data)
    stage_id = row["linkStageId"]
    state.update(
        stageId=stage_id, nextStageId=table["exploreStageData"][stage_id]["nextStageId"] or "", stageNodeIndex=0,
        targets=_crisis_targets(passed[-1]), blockStageId="", state=NONE,
    )
    _broadcasts(game)
    _draw_node(rules, run, game)
    _store(player_data, create=True)["run"] = run
    _write_game(explore, game)


def _end_run(player_data, explore):
    explore["game"] = None
    store = _store(player_data)
    if "run" in store:
        del store["run"]


def settle_game(player_data) -> None:
    explore, game = _running(player_data, (WIN, FAIL))
    state, outer = game["state"], explore["outer"]
    won = state["state"] == WIN
    history = _plain(_get(outer, "historyPaths"))
    history = history if isinstance(history, list) else []
    display = game["map"]["display"]
    if not won:
        points = display["controlPoints"]
        names = [p.get("stageId") if isinstance(p, dict) else None for p in points]
        if state["nextStageId"] in names:
            display = {**display, "controlPoints": points[: names.index(state["nextStageId"]) + 1]}
    history = [*history, {"success": won, "path": display}][-_table()["exploreConst"]["prevRecordNum"]:]
    result = {
        "groupId": state["groupId"], "groupCode": state["groupCode"],
        "heritageAbilities": {key: min(value, HERITAGE_CAP) for key, value in state["abilities"].items()},
    }
    if won:
        counters = _store(player_data, create=True).setdefault("counters", {})
        counters["wins"] = counters.get("wins", 0) + 1
    _end_run(player_data, explore)
    outer["lastGameResult"] = None
    outer["lastGameResult"] = result
    outer["historyPaths"] = history
    _advance_missions(player_data, explore, None, int(faketime()))


def give_up_game(player_data) -> None:
    explore = _explore(player_data)
    game = _plain(_get(explore, "game")) if explore is not None else None
    if not game:
        raise ValueError("There is no run in progress")
    if isinstance(game.get("state"), dict) and game["state"].get("state") == WIN:
        raise ValueError("A finished run is settled, not given up")
    _end_run(player_data, explore)


router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/explore/selectInitGroup")
@player_data_decorator
async def explore_selectInitGroup(player_data, request: Request):
    payload = await json_payload(request)
    try:
        select_init_group(player_data, payload.get("groupId"), payload.get("heritage"))
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/explore/selectEventChoice")
@player_data_decorator
async def explore_selectEventChoice(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return select_event_choice(player_data, payload.get("index"))
    except ValueError as error:
        raise refused(error)


@router.post("/explore/selectTargetChoice")
@player_data_decorator
async def explore_selectTargetChoice(player_data, request: Request):
    payload = await json_payload(request)
    try:
        select_target_choice(player_data, payload.get("index"))
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/explore/confirmPassTarget")
@player_data_decorator
async def explore_confirmPassTarget(player_data, request: Request):
    await json_payload(request)
    try:
        confirm_pass_target(player_data)
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/explore/settleGame")
@player_data_decorator
async def explore_settleGame(player_data, request: Request):
    await json_payload(request)
    try:
        settle_game(player_data)
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/explore/giveUpGame")
@player_data_decorator
async def explore_giveUpGame(player_data, request: Request):
    await json_payload(request)
    try:
        give_up_game(player_data)
    except ValueError as error:
        raise refused(error)
    return {}


@router.post("/explore/confirmMission")
@player_data_decorator
async def explore_confirmMission(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return {"reward": claim_mission(player_data, payload.get("id"))}
    except ValueError as error:
        raise refused(error)


@router.post("/explore/confirmMissionList")
@player_data_decorator
async def explore_confirmMissionList(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return {"reward": claim_missions(player_data, payload.get("idList"))}
    except ValueError as error:
        raise refused(error)


ENTRY = Content(
    id="explore",
    synced=sync_explore,
    battle_settled=record_explore_battle,
    story_finished=record_explore_story,
    furniture_rewards=explore_furniture_rewards,
    graduated=graduate_explore,
    router=router,
)
