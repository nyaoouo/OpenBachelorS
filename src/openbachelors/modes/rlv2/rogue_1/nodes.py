"""rogue_1 傀影与猩红孤钻: hosted nodes."""
from ..base import NodeData
from .entertainment import ENTERTAINMENTS
from .incidents import INCIDENTS
from .treasure import TREASURES


# Counts come from the choice descriptions in the topic table.
REST_FIRST = {
    "choice_rest_1": ("rogue_1_hp", 5),
    "choice_rest_2": ("rogue_1_upgrade_ticket_all", 1),
    "choice_rest_3": ("rogue_1_population", 3),
    "choice_rest_4": ("rogue_1_squad_capacity", 1),
}

REST_CORNER = {
    "enter": "scene_rest_enter",
    "first": REST_FIRST,
    "scenes": {"scene_rest_enter", *(f"scene_rest_{number}" for number in range(1, 5))},
}


NODES = NodeData(incidents={**INCIDENTS, **ENTERTAINMENTS, **TREASURES}, rest=REST_CORNER)
