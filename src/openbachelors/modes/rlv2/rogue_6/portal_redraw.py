"""全知者盲区: every move draws the nodes anew that the player has not passed."""
from ..game import RUN_PROGRESS
from .fog import fog_visibility
from .grid_zone import grid_links, place_stages
from .portal_floor import draw_portal_kinds, draw_portal_scenes
from .rules import BLACKFLOW_PORTAL
from ..map import GRID_EMPTY


_CONTENT = ("type", "stage", "realContent", "attach")


def redrawn_nodes(nodes, kept, seed, *, types, stages, incidents):
    """The new content of every node that is not kept, by node id."""
    placed = draw_portal_kinds(sorted(nodes.keys() - kept), seed)
    scenes = draw_portal_scenes(placed, seed, incidents)
    fresh = {
        node_id: {"stage": node["stage"]} if node_id in kept and "stage" in node else {}
        for node_id, node in nodes.items()
    }
    place_stages(fresh, grid_links(nodes), {**dict.fromkeys(nodes, "kept"), **placed}, seed, stages)
    return {
        node_id: {
            "type": types[kind], **fresh[node_id],
            **({"realContent": {"scene": scenes[node_id]}} if node_id in scenes else {}),
        }
        for node_id, kind in placed.items()
    }


def redraw_portal_floor(manager, current):
    """Redraw the floor after a move; a node keeps whether the player sees it."""
    player = current["player"]
    zone = current["map"]["zones"][str(player["cursor"]["zone"])]
    record = manager.player_data.extra_save.save_obj[RUN_PROGRESS][BLACKFLOW_PORTAL]
    nodes = zone["nodes"].copy()
    forest = current["map"]["zones"][str(record["back"]["zone"])]["nodes"].copy()
    grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
    kept = {node_id for node_id, node in grid_nodes if node["state"]} | {manager.get_current_node()["index"]}
    standing = [*forest.values(), *(nodes[node_id] for node_id in kept)]
    drawn = redrawn_nodes(
        nodes, kept, f"{manager.procedural_seed()}:{zone['index']}:{len(player['trace'])}:redraw",
        **manager.portal_draws(current, record["floor"], standing),
    )
    manager.set_entry_scenes({"nodes": drawn})
    for node_id, content in drawn.items():
        node = zone["nodes"][node_id]
        for field in _CONTENT:
            if field in content:
                node[field] = content[field]
            elif field in node:
                del node[field]
        if "visibility" in node and node["visibility"]:
            # 林间空地 are seen from the start, as on every floor.
            node["visibility"] = 0 if content["type"] == GRID_EMPTY else fog_visibility(content)
    if drawn:
        # The client plays its change on these nodes.
        manager.response.setdefault("pushMessage", []).append(
            {"path": "rlv2NodeChange", "payload": {"nodeList": sorted(drawn)}}
        )
