"""rogue_3 探索者的银凇止境: 树篱之途 and the 深埋迷境 behind it.

Ids and texts from the topic table; layouts, places and amounts from the page of the season on PRTS.
"""
import re
from copy import deepcopy
from math import inf
from random import Random

from ....const.json_const import true
from ....mission.missions import copy_mission_state
from ....util import run_random
from ...run_economy import economy
from ..expedition import EXPEDITION_NODES
from ..game import RUN_PROGRESS, record_roguelike_visit, roguelike_pending, roguelike_theme
from ..map import add_columns, available_stages, draw_kinds, stage_choices
from ..nodes import (
    NODE_KINDS,
    DrawnNodes,
    node_contents,
    node_scene,
    node_unlocked,
    normal_run,
    register_host,
    register_season_content,
)
from ..relics import relic_fields
from ..route import put_scene
from .events import MAZE_EVENTS
from .rules import THEME
from .sight import refresh_sight
from .talents import pay_expedition_gold


KIND = "PORTAL"
TALENT = "rogue_3_outbuff_6"
MAZE_OPEN = "samiMazeOpen"
VISION, GOLD, HOPE, MAX_LIFE = "rogue_3_vision", "rogue_3_gold", "rogue_3_population", "rogue_3_hpmax"
ACCEPT_COST = 1
# Run progress: zone index of a 深埋迷境 -> the cursor on its 树篱之途.
MAZES = "portalMazes"
# Run progress: how many of them the player has walked through.
PASSED = "portalMazesPassed"
# The index of a 深埋迷境 is this, ten for each floor and its number among those of the floor.
ZONE_BASE = 2000
_SCENE = re.compile(r"scene_ro3_portal0(\d)0(\d)(\w)_(enter|1)")
_ZONE = re.compile(r"zone_s_(\d)_(\d\w)_(\d)")
_FIRST, _LAST = 2, 6
# From this floor on the map has no 先行一步; nor has a maze.
_NO_SCOUT = 5
# Number of the option which leads into each of the six environments.
_ENVIRONMENTS = {1: 2, 2: 7, 3: 8, 4: 9, 5: 10, 6: 11}
# 离开 behind 取出伐木斧: number of the option -> what it gives.
_GIFTS = {3: (GOLD, 2), 4: (HOPE, 1), 5: ("rogue_3_hp", 1), 6: ("pool_relic", 1)}
_SHOPS = "2b"
_STEP_HOPE, _ARRIVAL_GOLD, _ARRIVAL_LIFE = 2, 15, 3
_LIFE_ENVIRONMENT = 6


def _buff(effect, **fields):
    return {"key": effect, "blackboard": [
        {"key": name, "valueStr" if isinstance(value, str) else "value": value} for name, value in fields.items()
    ]}


def _global(key, **fields):
    return _buff("global_buff_normal", key=key, **fields)


# Every level of the season has this many places for operators; an environment never leaves fewer than two (PRTS).
_LEVEL_PLACES, _LEAST_PLACES, _PLACES = 6, 2, "level_char_limit_add"
# Battle buffs of the environments, by their number in the zone id. The amounts are those of PRTS.
_BUFFS = {
    1: (
        _buff("char_attribute_mul", max_hp=0.3, atk=0.3),
        _global(
            "rogue_3_blackfog[random_tile]", cnt=12, attack_speed=-50, **{"rogue_3_blackfog[enemy].attack_speed": 0},
        ),
    ),
    2: (
        _buff("char_attribute_mul", atk=-0.4),
        # The scale grows from min_dist to max_dist: two values this close make a step.
        _global("rogue_1_damage_scale_by_distance", damage_scale=1, min_dist=1.99, max_dist=2),
    ),
    3: (_buff(_PLACES, value=-4), _buff("char_attribute_mul", respawn_time=-0.8)),
    4: (_buff("char_skill_cost_mul", scale=0.7), _buff("char_ability_new", key="AutoSkillTrigger")),
    5: (
        _global("enemy_move_speed_down", move_speed=-0.5),
        _buff("enemy_attribute_add", mass_level=1, **{"def": 800}, magic_resistance=30),
    ),
    _LIFE_ENVIRONMENT: (_global("extra_life_point_on_exit", value=1),),
}


def _parse(scene_id):
    """(floor of the maze, its layout, part of the event), or None."""
    match = _SCENE.fullmatch(scene_id)
    return (int(match[1]), match[2] + match[3], match[4]) if match else None


def _choice(scene_id, number):
    return f"choice{scene_id.removeprefix('scene').rpartition('_')[0]}_{number}"


def relic_pool(progress):
    """流浪术师的怀乡 belongs only in a run where the portal can appear."""
    return frozenset(), bool(progress.get(MAZE_OPEN))


def mazes_passed(progress):
    return progress.get(PASSED, 0)


def maze_kind(zone_id):
    """(layout, number of the environment) of a 深埋迷境, (None, None) for another zone."""
    match = _ZONE.fullmatch(zone_id)
    return (match[2], int(match[3])) if match else (None, None)


class PortalNodes(DrawnNodes):
    """PORTAL content: a way into a 深埋迷境 for one point of the index, or a small gift."""

    kind = KIND
    bucket = "portalNodes"

    def content(self, route):
        return KIND if normal_run(route) and node_unlocked(route, TALENT) else None

    def room(self, route, floor):
        return economy("portal.per_floor") if self.content(route) is not None else 0

    def floor_scene(self, route, floor, rng):
        # PRTS: floor I has the mazes of floor II, a floor behind VI those of V or VI.
        level = max(_FIRST, floor) if floor < _LAST else rng.choice((_LAST - 1, _LAST))
        weights = economy("portal.layout_weights")
        [layout] = rng.choices(list(weights), list(weights.values()))
        return f"scene_ro3_portal0{level}0{layout}_enter"

    def enter_scene(self, route, rng):
        if self.content(route) is None:
            return None
        floor = route.logical_floor(route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return self.floor_scene(route, floor, rng)

    def owns(self, route, scene_id):
        return normal_run(route) and _parse(scene_id) is not None

    def environment(self, route, scene_id):
        """The number of the environment behind this node."""
        _, layout, _ = _parse(scene_id)
        return Random(f"{route.procedural_seed()}:portal:{route.node_record_key()}").choice(_environments(layout))

    def way_in(self, route, scene_id):
        """The option which leads into the maze, None once the wood is cleared."""
        if _parse(scene_id)[2] != "enter":
            return None
        return _choice(scene_id, _ENVIRONMENTS[self.environment(route, scene_id)])

    def gift(self, route):
        weights = economy("portal.gift_weights")
        rng = Random(f"{route.procedural_seed()}:portal-gift:{route.node_record_key()}")
        return rng.choices(list(weights), list(weights.values()))[0]

    def scene(self, route, scene_id, record):
        if (way_in := self.way_in(route, scene_id)) is None:
            number = self.gift(route)
            gift = [_GIFTS[number]] if _GIFTS[number][0].startswith("rogue_3_") else []
            choice = _choice(scene_id, number)
            return node_scene(THEME, scene_id, (choice,), {choice: gift})
        pending = node_scene(
            THEME, scene_id, (_choice(scene_id, 1), way_in), costs={way_in: [(VISION, ACCEPT_COST)]},
        )
        module = route.player_data["rlv2"]["current"]["module"]
        if "vision" not in module or module["vision"]["value"] < ACCEPT_COST:
            pending["content"]["scene"]["choices"][way_in] = 0
        return pending

    def rewards(self, route, scene_id, choice_id, record):
        if self.way_in(route, scene_id) is not None:
            return []
        item_id, count = _GIFTS[self.gift(route)]
        key = f"{route.procedural_seed()}:portal-relic:{route.node_record_key()}:0"
        return [(route.resolve_node_pool(item_id, key), count)]

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        return None

    def place(self, route, zone, floor):
        return []


PORTAL_NODES = PortalNodes()
register_season_content(THEME, KIND, PORTAL_NODES)


def _environments(layout):
    # The mazes without battles have one environment; their six zones do not differ.
    return (1,) if layout[0] == "2" else tuple(_ENVIRONMENTS)


def _maze_event(run, floor, taken, rng):
    """An event of the mazes or of this floor which the run has not seen; with none left one of the mazes again."""
    content = node_contents(THEME)["INCIDENT"]
    incidents = content.content(run)
    seen = {*taken, *content.used(run), *content.drawn(run, None)}
    pool = [enter for enter, row in incidents.items() if enter in MAZE_EVENTS or floor in row["floors"]]
    return rng.choice([enter for enter in pool if enter not in seen] or list(MAZE_EVENTS))


def build_maze(run, scene_id, environment, floor, index):
    """The 深埋迷境 of this event, as the zone of that index; registers its hosted nodes."""
    level, layout, _ = _parse(scene_id)
    current = run.player_data["rlv2"]["current"]
    rng = Random(f"{run.procedural_seed()}:maze:{index}")
    contents = {kind.lower(): content for kind, content in node_contents(THEME).items()}
    numbers = {**run.named_node_types(), **{kind.lower(): number for kind, number in NODE_KINDS.items()}}
    room = {kind: content.room(run, floor) for kind, content in contents.items() if isinstance(content, DrawnNodes)}
    room.update(dict.fromkeys(("shop", "battle", "elite", "incident", "entertainment"), inf))
    if level >= _NO_SCOUT:
        room["expedition"] = 0
    drawn = rng.choice(economy("portal.layouts")[layout])
    columns = [draw_kinds(count, weights, room, rng) for count, weights in drawn]

    battles, _, _ = stage_choices(THEME)
    parent = current["map"]["zones"][str(run.get_zone_idx(floor - 1))]["nodes"]
    beside = {node["stage"] for node in copy_mission_state(parent).values() if "stage" in node}
    stages = {}
    for name, kind in (("battle", "n"), ("elite", "e")):
        pool = available_stages(battles, level, kind)
        stages[name] = [stage for stage in pool if stage not in beside] or pool

    nodes, taken = {}, set()

    def add(x, y, kind, *, stage=None):
        key = run.get_node_idx(x, y)
        node = nodes[key] = {"index": key, "pos": {"x": x, "y": y}, "next": [], "type": numbers[kind]}
        if stage is not None:
            node["stage"] = stage
        elif kind != "shop":
            scene = (
                _maze_event(run, floor, taken, rng) if kind == "incident"
                else contents[kind].floor_scene(run, floor, rng)
            )
            taken.add(scene)
            put_scene(node, numbers[kind], scene)
            register_host(run.player_data.extra_save.save_obj[RUN_PROGRESS], index, key, kind.upper())
        return node

    add_columns(columns, rng, stages, add, branching=True)
    return {"id": f"zone_s_{level}_{layout}_{environment}", "index": index, "variation": [], "nodes": nodes}


class MazeRoute:
    """What a run of rogue_3 does for 深埋迷境: the way in, the environment, and back to the 树篱之途."""

    def enter_map(self, current, progress):
        super().enter_map(current, progress)
        progress[MAZE_OPEN] = PORTAL_NODES.content(self) is not None

    def maze(self, current):
        """(layout, environment) of the 深埋迷境 the player is in, (None, None) elsewhere."""
        zone = current["player"]["cursor"]["zone"]
        return maze_kind(current["map"]["zones"][str(zone)]["id"]) if zone >= ZONE_BASE else (None, None)

    def logical_floor(self, zone_index):
        return (zone_index - ZONE_BASE) // 10 if zone_index >= ZONE_BASE else super().logical_floor(zone_index)

    def stage_floor(self, current):
        """The floor whose battles stand where the player is."""
        zone = current["player"]["cursor"]["zone"]
        match = _ZONE.fullmatch(current["map"]["zones"][str(zone)]["id"]) if zone >= ZONE_BASE else None
        return int(match[1]) if match else self.logical_floor(zone)

    def node_record_key(self, node_id=None):
        """A node of a maze has the index of one on the floor itself."""
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        if cursor["zone"] < ZONE_BASE:
            return super().node_record_key(node_id)
        node_id = self.get_current_node()['index'] if node_id is None else node_id
        return f"{self.logical_floor(cursor['zone'])}:{cursor['zone']}-{node_id}"

    def select_hosted_scene(self, content, scene_id):
        choice = self.request_json.get("choice")
        if content is PORTAL_NODES and choice is not None and choice == content.way_in(self, scene_id):
            return self.enter_maze(scene_id)
        return super().select_hosted_scene(content, scene_id)

    def enter_maze(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        choice = PORTAL_NODES.way_in(self, scene_id)
        offered = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        shown = self.hosted_scene(PORTAL_NODES, scene_id)["content"]["scene"]["choices"]
        if choice not in offered or not offered[choice] or not shown[choice]:
            return self.refuse_node_choice()
        [cost] = self.node_items([(VISION, ACCEPT_COST)])
        self.pay_node_cost(current, cost)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        self.pay_totem_passage(current)
        record_roguelike_visit(self.player_data)
        self.record_node_complete()

        cursor = player["cursor"]
        floor = self.logical_floor(cursor["zone"])
        mazes = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(MAZES, {})
        index = ZONE_BASE + 10 * floor + sum(int(key) // 10 == ZONE_BASE // 10 + floor for key in mazes)
        zone = build_maze(self, scene_id, PORTAL_NODES.environment(self, scene_id), floor, index)
        mazes[str(index)] = copy_mission_state(cursor)
        current["map"]["zones"][str(index)] = zone
        player["cursor"] = {"zone": index, "position": None}
        current["module"]["chaos"]["deltaChaos"] = None
        player["state"] = "WAIT_MOVE"
        player["pending"] = []
        self.response["items"] = []
        facts_before = len(self.player_data.extra_save.save_obj[RUN_PROGRESS]["facts"])
        EXPEDITION_NODES.return_expeditions(self, current, everyone=True)
        pay_expedition_gold(self, current, facts_before)
        self.pay_arrival(current)
        refresh_sight(self)

    def pay_arrival(self, current):
        layout, environment = self.maze(current)
        paid = [
            (fields["id"]["valueStr"], int(fields["count"]["value"]))
            for fields in relic_fields(roguelike_theme(THEME), current["inventory"], "secret_into_reward")
        ]
        if layout == _SHOPS:
            paid.append((GOLD, _ARRIVAL_GOLD))
        elif layout[0] != "2" and environment == _LIFE_ENVIRONMENT:
            paid.append((MAX_LIFE, _ARRIVAL_LIFE))
        self.pay_relic_items(current, paid)

    def pay_maze_step(self, current):
        """Each step in a maze of events but that of the 诡意行商 gives hope."""
        layout, _ = self.maze(current)
        if layout is not None and layout[0] == "2" and layout != _SHOPS:
            self.pay_relic_items(current, [(HOPE, _STEP_HOPE)])

    def leave_maze(self, current):
        """Behind its last node the player stands on the 树篱之途 again."""
        player = current["player"]
        zone = player["cursor"]["zone"]
        if zone < ZONE_BASE or player["cursor"]["position"] is None:
            return
        node = self.get_current_node()
        if not any(line["x"] > node["pos"]["x"] for line in node["next"].copy()):
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            player["cursor"] = progress[MAZES][str(zone)].copy()
            # The client shows the last change of 坍缩 again on each zone it opens.
            current["module"]["chaos"]["deltaChaos"] = None
            progress[PASSED] = progress.get(PASSED, 0) + 1

    def maze_buffs(self, current, buffs):
        """What the environment adds to the other buffs of a battle."""
        layout, environment = self.maze(current)
        if layout is None or layout[0] == "2":
            return []
        rows = deepcopy(list(_BUFFS[environment]))
        held = relic_fields(roguelike_theme(self.theme_id), current["inventory"], _PLACES, squad=True)
        places = _LEVEL_PLACES + sum(
            fields["value"]["value"] for fields in held if "validator.roguelike_event_type" not in fields
        ) + sum(
            field["value"] for row in buffs if row["key"] == _PLACES
            for field in row["blackboard"] if field["key"] == "value"
        )
        for row in rows:
            if row["key"] == _PLACES:
                row["blackboard"][0]["value"] = max(row["blackboard"][0]["value"], min(0, _LEAST_PLACES - places))
        return rows

    def lower_maze_prices(self, current, goods):
        """诡意行商 of such a maze sells some goods for half their price."""
        if self.maze(current)[0] != _SHOPS:
            return
        for good in goods:
            if run_random.random() < economy("portal.cheap_chance"):
                good["priceCount"] = min(good["priceCount"], int(good["origCost"] * 0.5))
                good["displayPriceChg"] = true

    def replay_exit_arrival(self, current):
        """A retried exit from a maze finds the player on the 树篱之途 already."""
        player = current["player"]
        trace, mazes = player["trace"], self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MAZES, {})
        if len(trace) and mazes.get(str(trace[-1]["zone"])) == copy_mission_state(player["cursor"]):
            return self.replay_floor_arrival(current)
        return super().replay_exit_arrival(current)

    def replay_maze_entry(self, current):
        """Answer a repeated way in with the maze it already led to; None for another choice."""
        player = current["player"]
        cursor = player["cursor"]
        if cursor["zone"] < ZONE_BASE or cursor["position"] is not None or len(player["pending"]):
            return None
        fact = next(
            fact for fact in reversed(self.player_data.extra_save.save_obj[RUN_PROGRESS]["facts"])
            if fact["kind"] == "choice_resolve"
        )
        if fact["choiceId"] != self.request_json.get("choice"):
            return None
        self.response["items"] = []
        self.replay_floor_arrival(current)
        return self.movement_response()
