from math import inf
from random import Random

from ..run_economy import economy, floor_value
from .game import RUN_PROGRESS, roguelike_theme
from .challenge_map import REST, SACRIFICE
from .map import draw_kinds, replace_columns, stage_choices
from .progress import ordinary_map
from .route import MAX_ROWS, STORY, end_column, put_scene
from .scene import INCIDENT, UNPICTURED_TYPES
from .side_route import draw_side_routes, lock_lines


NODE_HOSTS = "nodeHosts"
# Run progress key of the dice a hosted node is waiting on: {"kind", ...}; its content resolves diceChoice.
HOSTED_DICE = "hostedDice"
# Torappu.RoguelikeEventType bit values; see squad-follow-up/shared/nodes-evidence.md.
NODE_KINDS = {
    "REST": REST,
    "INCIDENT": INCIDENT,
    "TREASURE": 64,
    "ENTERTAINMENT": 128,
    "WISH": 512,
    "SACRIFICE": SACRIFICE,
    "EXPEDITION": 2048,
    "PORTAL": 8192,
    "MISSION": 16384,
    "STORY": STORY,
    "DUEL": 262144,
}
# Kinds sharing the extra cell of the `floor.variable` floors; a content says through offers(route, floor) whether it
# can take it and through fixed(route, floor) whether it must.
VARIABLE_KINDS = ("SACRIFICE", "EXPEDITION", "INCIDENT")
# Retyping never turns these into events (PRTS cipher-tablet rules: story nodes stay as they are).
PROTECTED_TYPES = frozenset({STORY})


class DrawnNodes:
    """Content whose kind a floor of drawn kinds may hold; needs content(route) and enter_scene(route, rng)."""

    def room(self, route, floor):
        """How many cells of the floor it can fill."""
        return inf if self.content(route) is not None else 0

    def floor_scene(self, route, floor, rng):
        """The scene of a cell of the floor being built."""
        return self.enter_scene(route, rng)


def host_kind(progress, zone_index, node_id):
    """Kind registered for a node, or None; route nodes that reuse a scene id are never registered."""
    hosts = progress[NODE_HOSTS] if NODE_HOSTS in progress else {}
    zone = hosts[str(zone_index)] if str(zone_index) in hosts else {}
    return zone[node_id] if node_id in zone else None


def register_host(progress, zone_index, node_id, kind):
    progress.setdefault(NODE_HOSTS, {}).setdefault(str(zone_index), {})[node_id] = kind


def node_scene(theme_id, scene_id, choices, rewards=None, costs=None):
    """Pending scene for a hosted node; rewards and costs map a choice to [(item_id, count)] previews.

    The 2.7.91 client reads a reward preview as {id, type: NONE | ITEM | MISSION} and ignores its count,
    while a cost uses the table item type.
    """
    items = roguelike_theme(theme_id)["items"]
    rewards, costs = rewards or {}, costs or {}
    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": {choice: 1 for choice in choices},
            "choiceAdditional": {
                choice: {
                    "costs": [
                        {"id": item, "count": count, "type": items[item]["type"]}
                        for item, count in costs.get(choice, ())
                    ],
                    "rewards": [
                        {"id": item, "count": count, "type": "ITEM"} for item, count in rewards.get(choice, ())
                        if items[item]["type"] not in UNPICTURED_TYPES
                    ],
                }
                for choice in choices
            },
        }},
    }


def show_closed(theme_id, pending, listed):
    """Add the listed options which the scene leaves out, closed, where the table covers them with their condition."""
    scene, choices = pending["content"]["scene"], roguelike_theme(theme_id)["choices"]
    closed = [choice for choice in listed if choice not in scene["choices"] and choices[choice]["lockedCoverDesc"]]
    shown = {**scene["choices"], **dict.fromkeys(closed, 0)}
    scene["choices"] = {choice: shown[choice] for choice in sorted(shown, key=[*listed, *shown].index)}
    scene["choiceAdditional"].update((choice, {"costs": [], "rewards": []}) for choice in closed)
    return pending


def place_node(zone, node_index, x, y, node_type, scene, parent, sibling):
    """Add a scene node on an empty cell, reachable from parent and leading where sibling leads.

    Needs a sibling with outgoing links; use place_end_column_node for a node beside the exit shops.
    """
    nodes = zone["nodes"]
    key = node_index(x, y)
    if key in nodes or not sibling["next"]:
        return None
    nodes[key] = {
        "index": key, "pos": {"x": x, "y": y}, "next": [dict(pos) for pos in sibling["next"]],
        "type": node_type, "realContent": {"scene": scene},
    }
    parent["next"] = [*parent["next"], {"x": x, "y": y}]
    return nodes[key]


def place_end_column_node(zone, node_index, node_type, scene):
    """Add an exit node beside the floor's exit shops; leaving it advances the floor like the shops do."""
    nodes = zone["nodes"]
    exits = [node for node in nodes.values() if "zone_end" in node]
    if not exits:
        return None
    column = min(node["pos"]["x"] for node in exits)
    exits = [node for node in exits if node["pos"]["x"] == column]
    taken = {node["pos"]["y"] for node in nodes.values() if node["pos"]["x"] == column}
    row = next((y for y in range(MAX_ROWS) if y not in taken), None)
    if row is None:
        return None
    key = node_index(column, row)
    nodes[key] = {
        "index": key, "pos": {"x": column, "y": row}, "next": [], "type": node_type,
        "realContent": {"scene": scene}, "zone_end": True,
    }
    exit_positions = [node["pos"] for node in exits]
    for node in nodes.values():
        if node["pos"]["x"] == column - 1 and any(pos in node["next"] for pos in exit_positions):
            node["next"] = [*node["next"], {"x": column, "y": row}]
    return nodes[key]


def talent_unlocked(route, talent_id):
    unlocked = route.player_data["rlv2"]["outer"][route.theme_id]["buff"]["unlocked"]
    return talent_id in unlocked and bool(unlocked[talent_id])


def node_unlocked(route, talent_id):
    """Whether the run holds the nodes which a talent opens; an investigation holds them without it."""
    return route.player_data["rlv2"]["current"]["game"]["mode"] == "CHALLENGE" or talent_unlocked(route, talent_id)


def variable_cell_kind(route, floor):
    """Kind taking the extra cell of a floor, drawn evenly among the contents that offer one."""
    seed = route.procedural_seed()
    if seed is None or floor not in economy("floor.variable"):
        return None
    kinds = [kind for kind in VARIABLE_KINDS if kind in NODE_CONTENT and NODE_CONTENT[kind].offers(route, floor)]
    fixed = [kind for kind in kinds if NODE_CONTENT[kind].fixed(route, floor)]
    if fixed:
        return fixed[0]
    return Random(f"{seed}:nodes:{floor}").choice(kinds) if kinds else None


def place_variable_cell(zone, node_index, node_type, scene):
    """Add a node in column 1, row 3 beside the first battle lane; None when the floor has another layout."""
    nodes = zone["nodes"]
    lanes = [node for node in nodes.values() if node["pos"]["x"] == 1 and "stage" in node]
    entry = nodes[node_index(0, 0)] if node_index(0, 0) in nodes else None
    first = nodes[node_index(1, 0)] if node_index(1, 0) in nodes else None
    if len(lanes) != 2 or entry is None or first is None:
        return None
    return place_node(zone, node_index, 1, 3, node_type, scene, entry, first)


def normal_run(route):
    """Whether this is a procedural run on the ordinary map, where new nodes are placed."""
    if not route.player_data.is_opening or route.procedural_seed() is None:
        return False
    return ordinary_map(route.player_data["rlv2"]["current"]["game"])


def retype_zone_node(zone, node_id, node_type, scene, *, protected=()):
    """Turn a not-yet-visited node into a scene node of another type; False when it must stay."""
    nodes = zone["nodes"]
    if node_id not in nodes:
        return False
    node = nodes[node_id]
    scripted = "realContent" in node and "scene" in node["realContent"]
    if "zone_end" in node or scripted or node["type"] in PROTECTED_TYPES or node["type"] in protected:
        return False
    put_scene(node, node_type, scene)
    return True


# Content by kind. An entry provides kind, bucket, place(route, zone, floor) -> node ids, enter_scene(route, rng)
# -> scene id or None (a pure query: it never changes run state and draws randomness only from rng, so other lines
# may ask it what a kind would show), owns(route, scene_id), scene(route, scene_id, record) -> pending, rewards and
# costs (route, scene_id, choice_id, record) -> [(item_id, count)] and chosen(route, record, scene_id, choice_id),
# which may return a pending event to show instead of the choice's next scene. A kind in VARIABLE_KINDS also provides
# offers(route, floor) and fixed(route, floor). A DrawnNodes fills the cells which a floor of drawn kinds holds of it and
# places none of its own there.
NODE_CONTENT = {}
# theme id -> {kind: the content of that season, in place of a shared one if there is one}
SEASON_CONTENT = {}
# The order in which a floor places the contents; seeded draws depend on it, so it must not follow the imports.
PLACEMENT_ORDER = (
    "EMPLOY", "MISSION", "REST", "WISH", "SACRIFICE", "EXPEDITION", "INCIDENT", "ENTERTAINMENT", "PORTAL",
    "TREASURE", "STORY", "DUEL",
)


def register_node_content(kind, content):
    if kind in NODE_CONTENT and NODE_CONTENT[kind] is not content:
        raise ValueError(f"Node kind {kind} already has content")
    NODE_CONTENT[kind] = content
    for name in sorted(NODE_CONTENT, key=PLACEMENT_ORDER.index):
        NODE_CONTENT[name] = NODE_CONTENT.pop(name)


def register_season_content(theme_id, kind, content):
    """A kind which only this season has, or whose nodes are another thing in it."""
    SEASON_CONTENT.setdefault(theme_id, {})[kind] = content


def node_contents(theme_id):
    """The content of each kind in a run of this season, in the order of placement."""
    contents = {**NODE_CONTENT, **SEASON_CONTENT.get(theme_id, {})}
    return {kind: contents[kind] for kind in sorted(contents, key=PLACEMENT_ORDER.index)}


class NodeHost:
    """Map side of the node line for a theme manager: placement, registry lookup, retyping, type names."""

    # Types of the nodes which no drawn side route joins.
    pathless_types = frozenset({STORY})

    def hosted_kind(self, node):
        if not self.player_data.is_opening:
            return None
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return host_kind(progress, cursor["zone"], node["index"])

    def node_type_name(self, node):
        return self.hosted_kind(node) or super().node_type_name(node)

    def draws_kinds(self, floor):
        """Whether a new floor has the length of `floor.length` and drawn kinds; without node content it stays short."""
        return floor <= len(economy("floor.length")) and normal_run(self)

    def hosted_kinds(self, floor):
        return {
            kind.lower(): (NODE_KINDS[kind], cells) for kind, content in node_contents(self.theme_id).items()
            if isinstance(content, DrawnNodes) and (cells := content.room(self, floor))
        }

    def last_floor(self, zone):
        """The row of `floor.last` for a zone of an ordinary map, else None."""
        plans = economy("floor.last")
        return plans[zone["id"]] if zone["id"] in plans and normal_run(self) else None

    def lay_last_floor(self, zone, floor, types):
        plan = self.last_floor(zone)
        if plan is None:
            return
        hosted = self.hosted_kinds(floor)
        room = {**dict.fromkeys(types, inf), **{kind: cells for kind, (_, cells) in hosted.items()}}
        factor = economy("floor.kind_factor")
        weights = {
            kind: weight * factor.get(kind, 1) for kind, weight in floor_value(economy("floor.kind_weights"), floor).items()
        }
        groups = {
            "fight": {kind: weights.get(kind, 0) for kind in ("battle", "elite")},
            "quiet": {kind: weight for kind, weight in weights.items() if kind not in ("battle", "elite", "duel")},
        }
        rng = Random(f"{self.procedural_seed()}:last-floor:{floor}")
        kinds = [
            draw_kinds(rng.randint(least, most), groups.get(kind, {kind: 1}), room, rng)
            for kind, least, most in plan["columns"]
        ]
        battles, _, _ = stage_choices(self.theme_id)
        stages = {
            kind: [stage for level in plan["battles"] for stage in battles[level, letter]]
            for kind, letter in (("battle", "n"), ("elite", "e"))
        }
        numbers = {**types, **{kind: number for kind, (number, _) in hosted.items()}}
        replace_columns(zone, kinds, end_column(zone["nodes"], types["boss"]), rng, stages, self.get_node_idx, numbers)

    def fill_drawn_cells(self, zone, floor):
        """Give every drawn cell of a hosted kind its scene; cells a route took already have one."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        contents = node_contents(self.theme_id)
        kinds = {NODE_KINDS[kind]: kind for kind, content in contents.items() if isinstance(content, DrawnNodes)}
        for node_id, node in zone["nodes"].items():
            if node["type"] in kinds and "realContent" not in node:
                kind = kinds[node["type"]]
                rng = Random(f"{self.procedural_seed()}:floor-node:{floor}:{node_id}")
                put_scene(node, node["type"], contents[kind].floor_scene(self, floor, rng))
                register_host(progress, zone["index"], node_id, kind)

    def place_floor_nodes(self, zone, floor):
        if drawn := self.draws_kinds(floor) or self.last_floor(zone) is not None:
            self.fill_drawn_cells(zone, floor)
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        for kind, content in node_contents(self.theme_id).items():
            if drawn and isinstance(content, DrawnNodes):
                continue
            for node_id in content.place(self, zone, floor):
                register_host(progress, zone["index"], node_id, kind)
        self.place_side_routes(zone, floor)

    def place_side_routes(self, zone, floor):
        """Draw the side routes and locked lines of an ordinary floor, in a theme with an item to pay them."""
        if (
            not roguelike_theme(self.theme_id)["gameConst"]["unlockRouteItemId"]
            or not self.draws_kinds(floor) or zone["id"] != f"zone_{floor}"
        ):
            return
        nodes = zone["nodes"]
        end = end_column(nodes, self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE))
        rng = Random(f"{self.procedural_seed()}:side-routes:{floor}")
        draw_side_routes(
            zone, self.get_node_idx, end, rng, economy("floor.side_route_chance"), self.pathless_types,
        )
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        route_nodes = {
            key for key, node in nodes.items()
            if "realContent" in node and host_kind(progress, zone["index"], key) is None
        }
        lock_lines(nodes, self.get_node_idx, end, rng, economy("floor.locked_line_chance"), route_nodes)

    def retype_node(self, zone_index, node_id, kind):
        """Turn a node of a zone that has not been visited into a hosted node of `kind`; False if it must stay."""
        current = self.player_data["rlv2"]["current"]
        content = node_contents(self.theme_id).get(kind)
        zones = current["map"]["zones"]
        seed = self.procedural_seed()
        if content is None or seed is None or str(zone_index) not in zones:
            return False
        zone = zones[str(zone_index)]
        if node_id not in zone["nodes"]:
            return False
        scene = content.enter_scene(self, Random(f"{seed}:retype:{zone_index}:{node_id}"))
        pos = zone["nodes"][node_id]["pos"].copy()
        if scene is None or any(
            step["zone"] == zone_index and step["position"] == pos for step in current["player"]["trace"].copy()
        ):
            return False
        boss = self.get_node_type_int(self.theme_id, self.NodeType.BOSS_BATTLE)
        if not retype_zone_node(zone, node_id, NODE_KINDS[kind], scene, protected=(boss,)):
            return False
        register_host(self.player_data.extra_save.save_obj[RUN_PROGRESS], zone_index, node_id, kind)
        return True
