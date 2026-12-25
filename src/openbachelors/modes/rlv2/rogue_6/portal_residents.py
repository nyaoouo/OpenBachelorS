"""未亡者遗怨: the 据点 on its fixed cell and the 流窜居民 around it."""
from ..game import RUN_PROGRESS
from ..map import GRID_EMPTY
from .grid_zone import BLACKFLOW_LAYOUTS, grid_links, load_portal_layout
from .residents import mark_roamers, settle_residents_around


# https://prts.wiki/w/沉沦者的黑流树海
_ROAMERS = 6


def settle_portal_residents(manager, zone):
    progress = manager.player_data.extra_save.save_obj[RUN_PROGRESS]
    index, nodes = zone["index"], zone["nodes"]
    layout, *_ = load_portal_layout(progress[BLACKFLOW_LAYOUTS][str(index)]["layout"])
    (x, y, _), = layout["fixed"]
    settle_residents_around(
        progress, zone, f"{manager.procedural_seed()}:{index}:residents", links=grid_links(nodes),
        start=manager.layout_start(index), hold=manager.get_node_idx(x, y), count=_ROAMERS,
        empty_nodes={node_id for node_id, node in nodes.items() if node["type"] == GRID_EMPTY},
    )


def mark_portal_residents(manager, current):
    index = current["player"]["cursor"]["zone"]
    zone = current["map"]["zones"][str(index)]
    grid_nodes = current["module"]["gridZone"]["zones"][zone["id"]]["nodes"]
    mark_roamers(manager.player_data.extra_save.save_obj[RUN_PROGRESS], index, grid_nodes)
