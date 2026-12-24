import random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .opening_roguelike_blackflow import (
    BLACKFLOW_DOOR, BLACKFLOW_EVACUATE, BLACKFLOW_SCOUT, BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN,
)
from .opening_roguelike_map import GRID_EMPTY


BLACKFLOW_FOG = "blackflowFog"
FOG_BAND = "rogue_6_band_24"
FOG_RELIC = "rogue_6_relic_cargo_20"
FOG_REVEAL_COUNT = 3
# From this grade on, only one 险路尽头 of a floor is shown in advance.
FOG_EXIT_GRADE = 3
VISIBLE, HIDDEN_EVENT, HIDDEN_BATTLE = 0, 1, 2


def blackflow_fog_visibility(node):
    return HIDDEN_BATTLE if "stage" in node else HIDDEN_EVENT


def hide_blackflow_floor(zone, *, boss_type, grade, seed):
    """Hide every node but those observable at once; 羽瞰点, residents and sight open more."""
    exits = sorted(
        node_id for node_id, node in zone["nodes"].items()
        if "zone_end" in node and "stage" not in node and node["type"] != BLACKFLOW_EVACUATE
    )
    if grade >= FOG_EXIT_GRADE and exits:
        exits = [random.Random(f"{seed}:exits").choice(exits)]
    shown = (GRID_EMPTY, boss_type, BLACKFLOW_DOOR, BLACKFLOW_STORY, BLACKFLOW_STORY_HIDDEN)
    for node_id, node in zone["nodes"].items():
        # 先行一步 is served as a STORY node and is not one of the 命运所指.
        scout = "realContent" in node and node["realContent"]["scene"] == BLACKFLOW_SCOUT
        observable = node_id in exits or node["type"] in shown and not scout
        node["visibility"] = VISIBLE if observable else blackflow_fog_visibility(node)
    return zone


def blackflow_natural_reveal(view, start_id):
    """Nodes seen from `start_id`; only finished nodes and empty ones let the view pass."""
    seen, queue, revealed = {start_id}, [start_id], []
    while queue:
        node_id = queue.pop(0)
        node = view[node_id]
        if node["visibility"]:
            revealed.append(node_id)
        if node_id != start_id and not node["open"]:
            continue
        for following in node["next"]:
            if following in view and following not in seen:
                seen.add(following)
                queue.append(following)
    return revealed


def blackflow_random_reveal(view, seed, count=FOG_REVEAL_COUNT):
    hidden = sorted(node_id for node_id, node in view.items() if node["visibility"])
    return random.Random(seed).sample(hidden, min(count, len(hidden)))


def blackflow_fog_reward(zone_id, view, rewards, *, entering=False):
    """Gold of the Footfall relic: zone clearance for I-V, entry for VI-VII; each zone once."""
    if zone_id in rewards or (not entering and any(node["visibility"] for node in view.values())):
        return 0
    effects = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]["rogue_6"]["relics"][FOG_RELIC]["buffs"]
    key = "zone_into_reward" if entering else "zone_clear_reward"
    for _, buff in effects:
        fields = {item["key"]: item for _, item in buff["blackboard"]}
        if buff["key"] == key and fields["zone" if entering else "zone_id"]["valueStr"] == zone_id:
            return int(fields["count"]["value"])
    return 0
