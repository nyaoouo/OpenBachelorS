"""deepSea (act17side 愚人号): exploration shared by the permanent map and its rerun."""
import copy
import re
from collections import defaultdict
from collections.abc import Iterable
from functools import cache

from ...activities import act17side
from ...const.filepath import ACTIVITY_TABLE, RETRO_TABLE
from ...content.base import Content
from ...graduation import keep_unique
from ...push_message import message, push
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...char_build.equipment import battle_stats
from ...mission.missions import mission_progress, refresh_opening_mission_medals
from ...quest.stage import COMPLETE, PASSED, has_cleared_opening_stage
from ...side_story.events import side_story_battle_activity, side_story_can_enter
from ...resource.stock_base import log_off, log_unsupported


CONTENT_KEY = "opening_content"
FEATURE_KEY = "deep_sea"
GROUP_ID = "permanent_sub_4_Stultifera_Navis"
PLACE_UNKNOWN, PLACE_DISCOVERED = 1, 2
NODE_UNLOCK, NODE_TRIGGERED = 1, 2
CHOICE_LOCKED, CHOICE_UNLOCK, CHOICE_SELECTED = 0, 1, 2
TECH_UNLOCK, TECH_ACTIVED = 1, 2
EVENT_READ = STORY_READ = TREASURE_GOT = 1
MAP_KEYS = ("places", "nodes", "choices", "events", "treasures", "stories", "techTrees", "logs")
LANDMARK_PUSH = "deepSeaLandmark"
KILLED_COUNTERS = ("HP_ZERO", "FALLDOWN")
COUNTER_NAMES = ("HP_ZERO", "FALLDOWN", "REACH_EXIT", "ENCOUNTER", "DEADLIKE_REACH_EXIT")
END_EVENT_TYPES = ("EVENT", "TREASURE", "TECH")
# The table gives an `unlockDes` but no condition: (choice node, option index) -> nodes that must be TRIGGERED.
OPTION_NEEDS = {
    ("node_choice2_1", 1): ("node_event2_3",),
    ("node_choice2_3", 1): ("node_event2_3",),
    ("node_choice2_7", 1): ("node_event2_9", "node_event2_12"),
    # 〔本地近似〕 no official source for the ice; it opens with the 下层大厅.
    ("node_choice2_4", 1): ("node_s_st06",),
}


def _int_or_none(text):
    return int(text) if isinstance(text, str) and text.isdigit() else None


def _star_rule(param):
    stars = _int_or_none(param[1]) if len(param) > 2 else None
    return ("star", param[2], stars) if stars and isinstance(param[2], str) else ("never",)


def _parse_mission(mission_id, row):
    """The rule of a treasure's mission: a tuple led by its kind; unreadable rows fall back to their star part."""
    template, param = row["template"], row["param"]
    code = _int_or_none(param[0]) if param else None
    try:
        if template == "CompleteAnyStage":
            return ("stage", tuple(param[1].split("^")), int(param[2]))
        if template == "CompleteStageAct":
            return ("clear", tuple(param[1].split("^")), int(param[2]), int(param[3]))
        if template == "StageWithCondition":
            return ("kills", tuple(param[1].split("^")), param[2], int(param[3]))
        if template == "CompleteStageWithTechTree":
            return ("techs", param[2], int(param[1]), tuple(param[3].split(";")), int(param[4]))
        if template == "CompleteStageCondition":
            stars, stage_id = int(param[1]), param[2]
            if code == 8:
                return ("sum", stage_id, stars, param[3], param[4], int(param[5]), True)
            if code == 10:
                return ("sum", stage_id, stars, None, param[3], int(param[4]), True)
            if code == 11:
                return ("sum", stage_id, stars, None, param[3], int(param[4]), False)
            if code == 15:
                return ("distinct", stage_id, stars, param[4], int(param[3]))
            if code == 14:
                # Sampled (NS-D1): one `SIMPLE,<unit>_<n>,dsdevr_buff` key per 定向进化 kind.
                return ("kinds", stage_id, stars, param[4], int(param[3]))
    except (IndexError, ValueError, AttributeError):
        pass
    log_unsupported(f"deep_sea:{mission_id}", f"任务条件 {template} {param!r} 无法读取，只检查星级部分。")
    return _star_rule(param)


def _option_gates(node_id, row):
    gates = {}
    for index, option in enumerate(row["optionList"]):
        if option["unlockDes"] is None:
            continue
        if (node_id, index) in OPTION_NEEDS:
            gates[index] = OPTION_NEEDS[(node_id, index)]
        else:
            log_unsupported(f"deep_sea:{node_id}", f"选项 {index} 有解锁提示但本地没有规则，一开始就开放。")
    return gates


def _rule_stages(rule):
    if rule[0] in ("stage", "kills", "clear"):
        return rule[1]
    return rule[1:2] if rule[0] != "never" else ()


@cache
def deep_sea_tables(activity_id=None):
    group = (
        const_json_loader[ACTIVITY_TABLE]["activity"][act17side.ACTIVITY_TYPE][activity_id] if activity_id
        else const_json_loader[RETRO_TABLE]["customData"][act17side.ACTIVITY_TYPE][GROUP_ID]
    )
    place_rows = group["placeDataMap"].copy()
    places = {place_id: row["lockEventId"] for place_id, row in place_rows.items()}
    zone_of_place = {place_id: row["zoneId"] for place_id, row in place_rows.items()}
    nodes = {
        node_id: {
            "type": row["nodeType"], "sort": row["sortId"], "place": row["placeId"], "chapter": row["chapterId"],
            "zone": zone_of_place[row["placeId"]],
        }
        for node_id, row in group["nodeInfoDataMap"].copy().items()
    }
    landmarks = {node_id: row["landmarkId"] for node_id, row in group["landmarkNodeDataMap"].copy().items()}
    stories = {node_id: row["storyKey"] for node_id, row in group["storyNodeDataMap"].copy().items()}
    battles = {node_id: row["stageId"] for node_id, row in group["battleNodeDataMap"].copy().items()}
    event_nodes = {node_id: row for node_id, row in group["eventNodeDataMap"].copy().items()}
    techs = {node_id: row for node_id, row in group["techNodeDataMap"].copy().items()}
    choices = {
        node_id: {
            "disposable": row["isDisposable"], "options": [option["eventId"] for option in row["optionList"]],
            "gates": _option_gates(node_id, row),
        }
        for node_id, row in group["choiceNodeDataMap"].copy().items()
    }
    treasures = {}
    for node_id, row in group["treasureNodeDataMap"].copy().items():
        treasures[row["treasureId"]] = {
            "node": node_id, "mission": row["missionIdList"][0], "end": row["endEventId"],
            "rewards": row["rewardList"],
        }
    tech_defaults = {tech_id: row["defaultBranchId"] for tech_id, row in group["techTreeDataMap"].copy().items()}
    branch_tech = {branch_id: row["techTreeId"] for branch_id, row in group["techTreeBranchDataMap"].copy().items()}
    logs = defaultdict(list)
    for item_id, row in group["archiveItemUnlockDataMap"].copy().items():
        if row["itemType"] == "LOG" and row["unlockCondition"] == "NODE":
            logs[row["nodeId"]].append((row["chapterId"], item_id))

    wanted = {treasure["mission"] for treasure in treasures.values()}
    rows = {row["id"]: row.copy() for _, row in const_json_loader[ACTIVITY_TABLE]["missionData"] if row["id"] in wanted}
    rules = {mission_id: _parse_mission(mission_id, rows[mission_id]) for mission_id in wanted}
    return {
        "places": places,
        "nodes": nodes,
        "graph": _build_graph(group, places, nodes, battles, event_nodes, choices),
        "landmarks": landmarks,
        "stories": stories,
        "battles": battles,
        "events": {node_id: row["eventId"] for node_id, row in event_nodes.items()},
        "end_events": {
            **{node_id: row["endEventId"] for node_id, row in event_nodes.items()},
            **{node_id: row["endEventId"] for node_id, row in techs.items()},
            **{treasure["node"]: treasure["end"] for treasure in treasures.values()},
        },
        "techs": {node_id: row["techTreeId"] for node_id, row in techs.items()},
        "choices": choices,
        "treasures": treasures,
        "tech_defaults": tech_defaults,
        "branch_tech": branch_tech,
        "logs": logs,
        "rules": rules,
        "watched": {*battles.values(), *(stage for rule in rules.values() for stage in _rule_stages(rule))},
    }


def _build_graph(group, places, nodes, battles, event_nodes, choices):
    """Rule G of the plan's 愚人号 map decisions: adjacency from the main-line chain, then node sortId."""
    preds, succs, entries = defaultdict(list), defaultdict(list), {}
    for row in group["mainlineDataMap"].copy().values():
        focus = row["focusNodeId"]
        if focus is None:
            continue
        if row["nodeId"] is None:
            entries.setdefault(row["zoneId"], []).append(focus)
        else:
            preds[focus].append(row["nodeId"])
            succs[row["nodeId"]].append(focus)
    zones = group["zoneDataList"].copy()
    for zone in zones:
        zone_id = zone["zoneId"]
        if zone_id not in entries or all(nodes[node_id]["type"] == "ENDING" for node_id in entries[zone_id]):
            entries[zone_id] = [min((n for n in nodes if nodes[n]["zone"] == zone_id), key=lambda n: nodes[n]["sort"])]
    entry_ids = {node_id for ids in entries.values() for node_id in ids}
    fallback = {}
    for node_id, node in nodes.items():
        if node_id in preds or node_id in entry_ids:
            continue
        earlier = [m for m in nodes if nodes[m]["zone"] == node["zone"] and nodes[m]["sort"] < node["sort"]]
        if earlier:
            fallback[node_id] = max(earlier, key=lambda m: nodes[m]["sort"])
    first_node = {}
    for place_id in places:
        owned = [n for n in nodes if nodes[n]["place"] == place_id]
        if owned:
            first_node[place_id] = min(owned, key=lambda n: nodes[n]["sort"])
    lower = {
        node_id: [m for m in nodes if nodes[m]["place"] == node["place"] and nodes[m]["sort"] < node["sort"]]
        for node_id, node in nodes.items()
    }
    hints = defaultdict(list)
    for place_id, first in first_node.items():
        if places[place_id]:
            for pred in preds.get(first, ()):
                hints[pred].append(place_id)
    return {
        "zone_unlock": {zone["zoneId"]: zone["unlockPlaceId"] for zone in zones},
        "entries": entries, "preds": preds, "succs": succs, "fallback": fallback, "hints": hints, "lower": lower,
        "branch_event": {node_id: row["eventId"] for node_id, row in event_nodes.items()},
        "choice_options": {node_id: row["options"] for node_id, row in choices.items()},
    }


def _store(player_data):
    return player_data.extra_save.save_obj.setdefault(CONTENT_KEY, {}).setdefault(FEATURE_KEY, {})


def _starting_options(choice_id, triggered):
    """Option states of a choice by the nodes `triggered` reports: a gated option is LOCKED until its nodes are."""
    choice = deep_sea_tables()["choices"][choice_id]
    return [
        CHOICE_LOCKED if index in choice["gates"] and not all(triggered(node_id) for node_id in choice["gates"][index])
        else CHOICE_UNLOCK
        for index in range(len(choice["options"]))
    ]


def _is_int(value) -> bool:
    return type(value) is int


class _Map:
    """The profile's map as a plain view plus the writes that keep the overlay in step with it."""

    def __init__(self, player_data=None, state=None):
        self.player_data = player_data
        self.overlay = state if state is not None else player_data["deepSea"]
        self.view = state if state is not None else self.overlay.copy()
        self.pushes = []
        self.changed = False

    def valid(self):
        view = self.view
        return isinstance(view, dict) and all(isinstance(view.get(key), dict) for key in MAP_KEYS)

    def put(self, path, value):
        view, overlay = self.view, self.overlay
        for key in path[:-1]:
            view, overlay = view[key], overlay[key]
        view[path[-1]] = copy.deepcopy(value)
        overlay[path[-1]] = value
        self.changed = True

    def status(self, table, key):
        value = self.view[table].get(key)
        return value if _is_int(value) else 0

    def triggered(self, node_id):
        return self.status("nodes", node_id) == NODE_TRIGGERED

    def cleared(self, stage_id, state=PASSED):
        return self.player_data is not None and has_cleared_opening_stage(self.player_data, stage_id, state)

    def done(self, node_id):
        if self.status("nodes", node_id) != NODE_TRIGGERED:
            return False
        stage_id = deep_sea_tables()["battles"].get(node_id)
        return stage_id is None or self.cleared(stage_id)

    def _leads_to(self, choice_id, node_id):
        graph = deep_sea_tables()["graph"]
        event_id = graph["branch_event"].get(node_id)
        return any(
            option.rsplit("_", 1)[0] == event_id and self.view["events"].get(option) == EVENT_READ
            for option in graph["choice_options"][choice_id]
        )

    def resolved(self, node_id):
        """The client's own completion test of a node (`_IsNodeComplete`)."""
        choice = deep_sea_tables()["choices"].get(node_id)
        if choice is None:
            return self.done(node_id)
        held = self.view["choices"].get(node_id)
        picked = [value == CHOICE_SELECTED for value in held] if isinstance(held, list) else []
        if choice["disposable"]:
            return any(picked)
        return (
            self.status("nodes", node_id) == NODE_TRIGGERED and len(picked) == len(choice["options"]) and all(picked)
        )

    def _unpicked(self, node_id):
        """A locked branch node whose choice is resolved without leading to it."""
        graph = deep_sea_tables()["graph"]
        return self.status("nodes", node_id) == 0 and any(
            pred in deep_sea_tables()["choices"] and len(graph["succs"].get(pred, ())) > 1 and self.resolved(pred)
            and not self._leads_to(pred, node_id)
            for pred in graph["preds"].get(node_id, ())
        )

    def _turn_reached(self, graph, node_id):
        """The client shows one node per place, so a node waits for every lower one of its place."""
        return all(self.resolved(other) or self._unpicked(other) for other in graph["lower"][node_id])

    def _ready(self, graph, node_id):
        if not self._turn_reached(graph, node_id):
            return False
        nodes = deep_sea_tables()["nodes"]
        for pred in graph["preds"].get(node_id, ()):
            if not (self.done(pred) and self.resolved(pred)):
                continue
            if nodes[pred]["type"] == "CHOICE" and len(graph["succs"][pred]) > 1:
                if self._leads_to(pred, node_id):
                    return True
            else:
                return True
        fallback = graph["fallback"].get(node_id)
        return fallback is not None and self.done(fallback) and self.resolved(fallback)

    def _unlock(self, node_id):
        tables = deep_sea_tables()
        self.put(("nodes", node_id), NODE_UNLOCK)
        for place_id in [tables["nodes"][node_id]["place"], *tables["graph"]["hints"].get(node_id, ())]:
            if not self.status("places", place_id):
                self.put(("places", place_id), PLACE_UNKNOWN)
        if node_id in tables["choices"]:
            self.put(("choices", node_id), _starting_options(node_id, self.triggered))
        if tables["nodes"][node_id]["type"] == "TREASURE":
            # Passed at once: without the chest mod the client builds no treasure node. The chest stays closed.
            self.trigger(node_id)

    def trigger(self, node_id):
        tables = deep_sea_tables()
        self.put(("nodes", node_id), NODE_TRIGGERED)
        if node_id in tables["events"]:
            self.put(("events", tables["events"][node_id]), EVENT_READ)
        for chapter_id, item_id in tables["logs"].get(node_id, ()):
            held = self.view["logs"].get(chapter_id)
            if not isinstance(held, list) or item_id not in held:
                self.put(("logs", chapter_id), [*(held if isinstance(held, list) else ()), item_id])
        if node_id in tables["landmarks"]:
            self.pushes.append(message(LANDMARK_PUSH, {"landmarkId": tables["landmarks"][node_id]}))

    def _trigger_finished(self):
        """The client rebuilds the map after a story, a battle or a component's guide and sends no /deepSea/node."""
        tables = deep_sea_tables()
        finished = [node_id for node_id, story_key in tables["stories"].items()
                    if self.status("stories", story_key) == STORY_READ]
        finished += [node_id for node_id, stage_id in tables["battles"].items() if self.cleared(stage_id)]
        finished += [node_id for node_id, tech_id in tables["techs"].items()
                     if self.view["techTrees"].get(tech_id, {}).get("state", 0) >= TECH_UNLOCK]
        for node_id in finished:
            place_id = tables["nodes"][node_id]["place"]
            if self.status("nodes", node_id) == NODE_UNLOCK and self.status("places", place_id) == PLACE_DISCOVERED:
                self.trigger(node_id)

    def _trigger_treasures(self):
        for node_id, node in deep_sea_tables()["nodes"].items():
            if node["type"] == "TREASURE" and self.status("nodes", node_id) == NODE_UNLOCK:
                self.trigger(node_id)

    def reopen(self):
        """Raise LOCKED options whose nodes are TRIGGERED to UNLOCK; every other state stays."""
        for node_id, choice in deep_sea_tables()["choices"].items():
            held = self.view["choices"].get(node_id)
            if not choice["gates"] or not isinstance(held, list) or len(held) != len(choice["options"]):
                continue
            want = _starting_options(node_id, self.triggered)
            raised = [
                CHOICE_UNLOCK if index in choice["gates"] and _is_int(value) and value == CHOICE_LOCKED
                and goal == CHOICE_UNLOCK else value
                for index, (value, goal) in enumerate(zip(held, want))
            ]
            if raised != held:
                self.put(("choices", node_id), raised)

    def advance(self):
        """Trigger finished and treasure nodes, then unlock what the finished ones lead to, until nothing opens."""
        graph = deep_sea_tables()["graph"]
        self._trigger_finished()
        self._trigger_treasures()
        self.reopen()
        moved = True
        while moved:
            moved = False
            for zone_id, place_id in graph["zone_unlock"].items():
                if place_id is None or self.status("places", place_id) == PLACE_DISCOVERED:
                    for node_id in graph["entries"][zone_id]:
                        if not self.status("nodes", node_id):
                            self._unlock(node_id)
                            moved = True
            for node_id in deep_sea_tables()["nodes"]:
                if not self.status("nodes", node_id) and self._ready(graph, node_id):
                    self._unlock(node_id)
                    moved = True

    def _mission_value(self, mission_id, rule):
        store = _store(self.player_data)
        if rule[0] == "stage":
            return 1, int(any(self.cleared(stage_id, rule[2]) for stage_id in rule[1]))
        if rule[0] == "clear":
            return rule[2], store.get("clears", {}).get(mission_id, 0)
        if rule[0] == "kills":
            return rule[3], store.get("kills", {}).get(mission_id, 0)
        return 1, int(bool(store.get("flags", {}).get(mission_id)))

    def refresh_missions(self):
        """Only the permanent chests can have been granted by an old completed template."""
        activity_id = act17side.live_id(int(faketime()))
        if activity_id is None and _store(self.player_data).get("kept"):
            return
        tables = deep_sea_tables(activity_id)
        missions = self.player_data["mission"]["missions"]
        if "ACTIVITY" not in missions:
            missions["ACTIVITY"] = {}
        held = missions["ACTIVITY"].copy()
        for treasure in tables["treasures"].values():
            mission_id = treasure["mission"]
            want = mission_progress(2, *self._mission_value(mission_id, tables["rules"][mission_id]))
            if held.get(mission_id) != want:
                missions["ACTIVITY"][mission_id] = want
                self.changed = True

    def mission_holds(self, mission_id):
        record = self.player_data["mission"]["missions"]["ACTIVITY"].copy().get(mission_id)
        progress = record.get("progress") if isinstance(record, dict) else None
        row = progress[0] if isinstance(progress, list) and progress else None
        return (
            isinstance(row, dict) and record.get("state") == 2 and _is_int(row.get("value"))
            and _is_int(row.get("target")) and row["value"] >= row["target"]
        )

    def settle(self):
        self.advance()
        self.refresh_missions()

    def flush(self, response):
        push(response, *self.pushes)


def _fresh_state():
    state = {key: {} for key in MAP_KEYS}
    _Map(state=state).advance()
    return state


def _open_map(player_data):
    if "deepSea" not in player_data:
        return None
    deep = _Map(player_data)
    return deep if deep.valid() else None


def _graduated(player_data) -> bool:
    if "template_checked" in player_data.extra_save.save_obj.get(CONTENT_KEY, {}).get("siracusa_map", {}):
        return False
    ids = [stage_id for stage_id, stage in const_json_loader[RETRO_TABLE]["stageList"] if stage["code"] == "IS-QT"]
    stages = player_data["dungeon"]["stages"]
    for stage_id in ids:
        record = stages[stage_id].copy() if stage_id in stages else None
        if not isinstance(record, dict) or record.get("state") != COMPLETE:
            return False
    return bool(ids)


def _template_complete(state) -> bool:
    return (
        bool(state["treasures"])
        and all(value == 2 for table in ("places", "nodes") for value in state[table].values())
        and all(value == 1 for table in ("events", "stories", "treasures") for value in state[table].values())
        and all(isinstance(row, list) and all(value == 2 for value in row) for row in state["choices"].values())
        and all(isinstance(row, dict) and row.get("state") == 2 for row in state["techTrees"].values())
    )


def repair_deep_sea_template_state(player_data, timestamp) -> bool:
    store = _store(player_data)
    if "template_checked" in store:
        return False
    deep = _open_map(player_data)
    if deep is not None and _graduated(player_data):
        store["kept"] = True
        del deep.overlay["treasures"]
        deep.put(("treasures",), {treasure_id: TREASURE_GOT for treasure_id in deep_sea_tables()["treasures"]})
    elif deep is not None and _template_complete(deep.view):
        del player_data["deepSea"]
        player_data["deepSea"] = _fresh_state()
    store["template_checked"] = timestamp
    return True


def sync_deep_sea(player_data, timestamp: int) -> bool:
    if "deepSea" not in player_data:
        log_off("deep_sea:profile", "deepSea is missing")
        return False
    changed = repair_deep_sea_template_state(player_data, timestamp)
    deep = _open_map(player_data)
    if deep is None:
        log_off("deep_sea:profile", "deepSea is malformed")
        return changed
    deep.settle()
    activity_id = act17side.live_id(timestamp)
    if activity_id and side_story_can_enter(player_data):
        act17side.map_medals(player_data, activity_id, deep.view, timestamp)
    return deep.changed or changed


def fresh_deep_sea_template(template: dict, timestamp: int) -> None:
    if "deepSea" not in template:
        log_off("deep_sea:template", "deepSea is absent from the template")
        return
    template["deepSea"] = _fresh_state()


def _counter_name(counter):
    if isinstance(counter, str):
        return counter
    return COUNTER_NAMES[counter] if _is_int(counter) and 0 <= counter < len(COUNTER_NAMES) else None


def _kills(summary, enemy_id):
    """Kills of one enemy id in the finish; None when the finish carries no readable enemy rows."""
    rows = battle_stats(summary).get("enemyStats")
    if not isinstance(rows, list):
        return None
    total = 0
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        value = row.get("Value") if isinstance(row, dict) else None
        if (
            isinstance(key, dict) and key.get("enemyId") == enemy_id and _is_int(value) and value > 0
            and _counter_name(key.get("counterType")) in KILLED_COUNTERS
        ):
            total += value
    return total


def _extra_counts(summary):
    """{(unit id, key): total} from `SIMPLE,<unit>,<key>` counters; None without a readable counter dict."""
    info = battle_stats(summary).get("extraBattleInfo")
    if not isinstance(info, dict):
        return None
    counts = {}
    for name, value in info.items():
        parts = name.split(",") if isinstance(name, str) else ()
        if len(parts) == 3 and parts[0] == "SIMPLE" and _is_int(value) and value > 0:
            counts[(parts[1], parts[2])] = counts.get((parts[1], parts[2]), 0) + value
    return counts


def _detail_met(rule, summary, tech_trees) -> bool:
    kind = rule[0]
    if kind == "star":
        return True
    if not battle_stats(summary):
        return False
    if kind == "techs":
        carried = sum(
            isinstance(tech_trees.get(tech_id), dict)
            and tech_trees[tech_id].get("state") == TECH_ACTIVED and bool(tech_trees[tech_id].get("branch"))
            for tech_id in rule[3]
        )
        return carried <= rule[4]
    counts = _extra_counts(summary)
    if counts is None:
        return False
    if kind == "sum":
        _, _, _, unit, key, count, at_least = rule
        total = sum(value for (unit_id, name), value in counts.items() if name == key and unit in (None, unit_id))
        return total >= count if at_least else total <= count
    if kind == "kinds":
        return len({re.sub(r"_\d+$", "", unit_id) for (unit_id, name) in counts if name == rule[3]}) >= rule[4]
    # 〔本地近似〕 「干员」 is an operator id: a unit id that starts with `char_`.
    hit = {unit_id for (unit_id, name) in counts if name == rule[3] and unit_id.startswith("char_")}
    return len(hit) <= rule[4]


def _stage_rule_met(rule, attempt, summary, tech_trees) -> bool:
    if rule[0] == "techs" and attempt.get("sideStoryActivityId") in act17side.ACTIVITY_IDS:
        from ...medals.battle_rules.deep_sea_components import carried_at_start

        carried = carried_at_start(attempt)
        return (
            carried is not None and attempt["completeState"] >= rule[2]
            and len(set(rule[3]).intersection(carried)) <= rule[4]
        )
    return attempt["completeState"] >= rule[2] and _detail_met(rule, summary, tech_trees)


def record_deep_sea_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    stage_id = attempt["stageId"]
    if attempt["practice"] or attempt["completeState"] < PASSED or stage_id not in deep_sea_tables()["watched"]:
        return
    activity_id = side_story_battle_activity(attempt)
    tables = deep_sea_tables(activity_id if activity_id in act17side.ACTIVITY_IDS else None)
    repair_deep_sea_template_state(player_data, timestamp)
    deep = _open_map(player_data)
    if deep is None:
        return
    store = _store(player_data)
    times = attempt.get("settledBattleTimes", 1)
    times = times if _is_int(times) and times > 0 else 1
    for mission_id, rule in tables["rules"].items():
        if rule[0] == "clear" and stage_id in rule[1] and attempt["completeState"] >= rule[3]:
            clears = store.setdefault("clears", {})
            clears[mission_id] = min(rule[2], clears.get(mission_id, 0) + times)
        elif rule[0] == "kills" and stage_id in rule[1]:
            count = _kills(summary, rule[2])
            if count:
                kills = store.setdefault("kills", {})
                kills[mission_id] = kills.get(mission_id, 0) + count * times
        elif rule[0] in ("star", "sum", "distinct", "kinds", "techs") and rule[1] == stage_id:
            if not store.get("flags", {}).get(mission_id) and _stage_rule_met(
                rule, attempt, summary, deep.view["techTrees"]
            ):
                store.setdefault("flags", {})[mission_id] = True
    deep.settle()
    deep.flush(response)


def deep_sea_furniture_rewards(timestamp: int) -> Iterable[dict]:
    for treasure in deep_sea_tables()["treasures"].values():
        for reward in treasure["rewards"]:
            if reward["type"] == "FURN":
                yield {"type": "FURN", "id": reward["id"], "count": reward["count"]}


def _require_map(player_data):
    repair_deep_sea_template_state(player_data, int(faketime()))
    deep = _open_map(player_data)
    if deep is None:
        raise ValueError("The map is unavailable")
    return deep


def _require_node(deep, place_id, node_id, kinds=None, state=None):
    node = deep_sea_tables()["nodes"].get(node_id) if isinstance(node_id, str) else None
    if node is None or node["place"] != place_id or (kinds is not None and node["type"] not in kinds):
        raise ValueError("Invalid node")
    if deep.status("places", place_id) != PLACE_DISCOVERED:
        raise ValueError("Place is not discovered")
    held = deep.status("nodes", node_id)
    if held < NODE_UNLOCK or (state is not None and held != state):
        raise ValueError("Node is not open")
    return node


def _response(deep, **fields):
    deep.settle()
    response = dict(fields)
    deep.flush(response)
    return response


def discover_place(player_data, place_id) -> dict:
    deep = _require_map(player_data)
    if not isinstance(place_id, str) or deep.status("places", place_id) != PLACE_UNKNOWN:
        raise ValueError("Place cannot be discovered")
    deep.put(("places", place_id), PLACE_DISCOVERED)
    return _response(deep)


def activate_node(player_data, place_id, node_id) -> dict:
    deep = _require_map(player_data)
    _require_node(deep, place_id, node_id, state=NODE_UNLOCK)
    deep.trigger(node_id)
    return _response(deep)


def read_event(player_data, place_id, node_id, event_id) -> dict:
    deep = _require_map(player_data)
    _require_node(deep, place_id, node_id, END_EVENT_TYPES)
    if event_id != deep_sea_tables()["end_events"].get(node_id) or deep.status("events", event_id) == EVENT_READ:
        raise ValueError("Invalid event")
    deep.put(("events", event_id), EVENT_READ)
    return _response(deep)


def select_choice(player_data, place_id, node_id, choice_idx) -> dict:
    deep = _require_map(player_data)
    _require_node(deep, place_id, node_id, ("CHOICE",))
    choice = deep_sea_tables()["choices"][node_id]
    held = deep.view["choices"].get(node_id)
    if (
        not _is_int(choice_idx) or not 0 <= choice_idx < len(choice["options"]) or not isinstance(held, list)
        or len(held) != len(choice["options"]) or held[choice_idx] != CHOICE_UNLOCK
    ):
        raise ValueError("Invalid choice")
    picked = [CHOICE_SELECTED] * len(held) if choice["disposable"] else [
        CHOICE_SELECTED if index == choice_idx else value for index, value in enumerate(held)
    ]
    deep.put(("choices", node_id), picked)
    deep.put(("events", choice["options"][choice_idx]), EVENT_READ)
    return _response(deep)


def read_story(player_data, place_id, node_id, story_key) -> dict:
    deep = _require_map(player_data)
    _require_node(deep, place_id, node_id, ("STORY",))
    if story_key != deep_sea_tables()["stories"].get(node_id) or deep.status("stories", story_key) == STORY_READ:
        raise ValueError("Invalid story")
    deep.put(("stories", story_key), STORY_READ)
    if deep.status("nodes", node_id) == NODE_UNLOCK:
        deep.trigger(node_id)
    return _response(deep)


def unlock_tech(player_data, place_id, node_id, tech_id) -> dict:
    deep = _require_map(player_data)
    _require_node(deep, place_id, node_id, ("TECH",))
    held = deep.view["techTrees"].get(tech_id)
    if tech_id != deep_sea_tables()["techs"].get(node_id) or (held is not None and not (
        isinstance(held, dict) and held.get("state") == 0
    )):
        raise ValueError("Invalid tech tree")
    deep.put(("techTrees", tech_id), {"state": TECH_UNLOCK, "branch": ""})
    return _response(deep)


def activate_tech(player_data, tech_id) -> dict:
    deep = _require_map(player_data)
    held = deep.view["techTrees"].get(tech_id) if isinstance(tech_id, str) else None
    if not isinstance(held, dict) or held.get("state") != TECH_UNLOCK:
        raise ValueError("Tech tree is not unlocked")
    deep.put(("techTrees", tech_id), {"state": TECH_ACTIVED, "branch": deep_sea_tables()["tech_defaults"][tech_id]})
    now = int(faketime())
    if activity_id := act17side.live_id(now):
        act17side.map_medals(player_data, activity_id, deep.view, now)
        refresh_opening_mission_medals(player_data, now)
    return _response(deep)


def change_deep_sea_branches(player_data, branches) -> dict:
    deep = _require_map(player_data)
    if not isinstance(branches, list):
        raise ValueError("Invalid branches")
    wanted = {}
    for entry in branches:
        row = entry if isinstance(entry, dict) else {}
        tech_id, branch_id = row.get("techTreeId"), row.get("branchId")
        held = deep.view["techTrees"].get(tech_id) if isinstance(tech_id, str) else None
        if (
            not isinstance(held, dict) or held.get("state") != TECH_ACTIVED or not isinstance(branch_id, str)
            or (branch_id and deep_sea_tables()["branch_tech"].get(branch_id) != tech_id)
        ):
            raise ValueError("Invalid branch")
        wanted[tech_id] = branch_id
    for tech_id, branch_id in wanted.items():
        deep.put(("techTrees", tech_id, "branch"), branch_id)
    return {}


def _grant_treasure_reward(player_data, treasure_id, reward, items, timestamp):
    from ...building.rooms import furniture_room
    from ...retro.rewards import grant_retro_reward

    if reward["type"] == "ACTIVITY_ITEM":
        log_off(f"deep_sea:{reward['id']}", "the token has no local consumer and is not paid")
        return
    if reward["type"] == "FURN" and furniture_room(player_data["building"]["furniture"], reward["id"]) == 0:
        return
    before = len(items)
    grant_retro_reward(player_data, reward, items, timestamp)
    if reward["type"] == "CHAR_SKIN" and len(items) == before:
        log_off(f"deep_sea:{treasure_id}", f"skin {reward['id']} is already owned and pays nothing")


def open_treasure(player_data, place_id, node_id, treasure_id) -> dict:
    deep = _require_map(player_data)
    now = int(faketime())
    activity_id = act17side.live_id(now)
    tables = deep_sea_tables(activity_id)
    treasure = tables["treasures"].get(treasure_id) if isinstance(treasure_id, str) else None
    _require_node(deep, place_id, node_id, ("TREASURE",))
    deep.refresh_missions()
    if (
        (activity_id and not side_story_can_enter(player_data))
        or treasure is None or treasure["node"] != node_id or deep.status("treasures", treasure_id) == TREASURE_GOT
        or not deep.mission_holds(treasure["mission"])
    ):
        raise ValueError("Treasure cannot be opened")
    deep.put(("treasures", treasure_id), TREASURE_GOT)
    items = []
    if activity_id:
        act17side.grant_treasure(player_data, activity_id, treasure["rewards"], items, now)
        act17side.map_medals(player_data, activity_id, deep.view, now)
        refresh_opening_mission_medals(player_data, now)
    else:
        for reward in treasure["rewards"]:
            _grant_treasure_reward(player_data, treasure_id, reward, items, now)
    return _response(deep, items=items)


def graduate_deep_sea(player_data, retro_id: str, timestamp: int) -> None:
    """Finishes the permanent map; a chest that could already be opened stays closed for the player."""
    # A running rerun shares the map and pays its own chests, so it is left alone.
    if retro_id != GROUP_ID or act17side.live_id(timestamp):
        return
    deep = _open_map(player_data)
    if deep is None:
        return
    tables = deep_sea_tables()
    records = "ACTIVITY" in player_data["mission"]["missions"]
    for treasure_id, treasure in tables["treasures"].items():
        if deep.status("treasures", treasure_id) == TREASURE_GOT or records and deep.mission_holds(treasure["mission"]):
            continue
        keep_unique(player_data, treasure["rewards"], timestamp)
        deep.put(("treasures", treasure_id), TREASURE_GOT)

    finished = {
        "places": dict.fromkeys(tables["places"], PLACE_DISCOVERED),
        "nodes": dict.fromkeys(tables["nodes"], NODE_TRIGGERED),
        "events": dict.fromkeys(
            (
                *filter(None, tables["places"].values()), *tables["events"].values(), *tables["end_events"].values(),
                *(option for choice in tables["choices"].values() for option in choice["options"]),
            ),
            EVENT_READ,
        ),
        "stories": dict.fromkeys(tables["stories"].values(), STORY_READ),
    }
    for table, rows in finished.items():
        for key, value in rows.items():
            if deep.status(table, key) < value:
                deep.put((table, key), value)
    for node_id, choice in tables["choices"].items():
        picked = [CHOICE_SELECTED] * len(choice["options"])
        if deep.view["choices"].get(node_id) != picked:
            deep.put(("choices", node_id), picked)
    for tech_id, branch_id in tables["tech_defaults"].items():
        held = deep.view["techTrees"].get(tech_id)
        if held is None or held["state"] < TECH_ACTIVED:
            deep.put(("techTrees", tech_id), {"state": TECH_ACTIVED, "branch": branch_id})
    for chapter_id, item_id in (row for rows in tables["logs"].values() for row in rows):
        held = deep.view["logs"].get(chapter_id, [])
        if item_id not in held:
            deep.put(("logs", chapter_id), [*held, item_id])
    # The map is the player's own from here on: no login resets it or takes the chest missions back.
    _store(player_data).update(template_checked=timestamp, kept=True)


from .routes import router  # the routes import the rules above

ENTRY = Content(
    id="deep_sea",
    fresh_template=fresh_deep_sea_template,
    synced=sync_deep_sea,
    battle_settled=record_deep_sea_battle,
    furniture_rewards=deep_sea_furniture_rewards,
    retro_graduated=graduate_deep_sea,
    router=router,
)
