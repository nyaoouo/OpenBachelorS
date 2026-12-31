from copy import deepcopy
from itertools import islice

from ..progress import ordinary_map


IDEA = "rogue_4_fragment_I_1"
HORN = "rogue_4_relic_final_2"
TIME_AND_LIGHT = "rogue_4_relic_final_4"
PORTAL_FLOOR = 4
PORTAL_INDEX = 2000
PORTAL_ZONE = "zone_portal_end_1"
PORTAL_BOSS = "ro4_t_7"
FINALE_BOSS = "ro4_b_6"
ENDING = "ro4_ending_3"

SCENE_CHOICES = {
    "scene_ro4_res5_enter": ("choice_ro4_res5_1", "choice_leave"),
    "scene_ro4_res5_1": ("choice_leave",),
    "scene_ro4_sacrifice1_enter": ("choice_ro4_sacrifice1_2", "choice_leave"),
    "scene_ro4_sacrifice1_9": ("choice_ro4_sacrifice1_9", "choice_leave"),
    "scene_ro4_sacrifice1_10": ("choice_leave",),
    "scene_ro4_eportal1_enter": ("choice_ro4_eportal1_1", "choice_ro4_eportal1_2"),
    "scene_ro4_eportal1_1": ("choice_ro4_eportal1_3",),
    "scene_ro4_eportal1_2": ("choice_ro4_eportal1_4",),
    "scene_ro4_eportal1_3": ("choice_leave",),
    "scene_ro4_end2_enter": ("choice_ro4_end2_1", "choice_ro4_end2_2"),
    "scene_ro4_end2_1": ("choice_leave",),
    "scene_ro4_end2_2": ("choice_leave",),
}
SCENE_COSTS = {"choice_ro4_eportal1_1": ((IDEA, 2, "FRAGMENT"),)}
SCENE_REWARDS = {
    "choice_ro4_res5_1": ((IDEA, 3, "FRAGMENT"),),
    "choice_ro4_eportal1_4": ((IDEA, 1, "FRAGMENT"),),
    "choice_ro4_sacrifice1_9": ((HORN, 1, "RELIC"),),
    "choice_ro4_end2_1": ((TIME_AND_LIGHT, 1, "RELIC"),),
}


def offer_angel_route(game, *, cleared_default, has_reality):
    if game["theme"] != "rogue_4" or not ordinary_map(game) or not cleared_default or not has_reality:
        return None
    return {"phase": "offered"}


def angel_pending(scene_id):
    choices = SCENE_CHOICES.get(scene_id)
    if choices is None:
        return None

    def items(spec):
        return [{"id": item, "count": count, "type": kind} for item, count, kind in spec]

    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {
            "id": scene_id,
            "choices": dict.fromkeys(choices, 1),
            "choiceAdditional": {
                choice: {
                    "costs": items(SCENE_COSTS.get(choice, ())),
                    "rewards": items(SCENE_REWARDS.get(choice, ())),
                }
                for choice in choices
            },
        }},
    }


def _spend_ideas(fragments, count):
    available = (
        index for index, fragment in fragments.items()
        if fragment["id"] == IDEA and not fragment["used"]
    )
    selected = list(islice(available, count))
    if len(selected) != count:
        return None
    return {"usedIds": selected, "spentWeight": sum(fragments[index]["weight"] for index in selected)}


def angel_reroll(route, *, floor, node_id, valid_target, has_horn, fragments, cost=1):
    if (
        not route or route.get("phase") != "offered" or floor != PORTAL_FLOOR
        or not isinstance(node_id, str) or not node_id or not valid_target or not has_horn
    ):
        return None
    payment = _spend_ideas(fragments, cost)
    if payment is None:
        return None
    return {
        "state": {"phase": "revealed", "nodeId": node_id},
        **payment,
        "nodeType": "STORY_HIDDEN",
        "sceneId": "scene_ro4_eportal1_enter",
    }


def angel_pay_portal(route, *, floor, node_id, choice, fragments):
    if (
        not route or route.get("phase") != "revealed" or floor != PORTAL_FLOOR
        or route["nodeId"] != node_id or choice != "choice_ro4_eportal1_1"
    ):
        return None
    cost = _spend_ideas(fragments, 2)
    if cost is None:
        return None
    return {"state": {"phase": "paid", "nodeId": node_id}, **cost, "sceneId": "scene_ro4_eportal1_1"}


def _portal_zone(node_types):
    layout = (
        ("0", "shop", {}),
        ("100", "elite", {"stage": "ro4_e_4_1"}),
        ("200", "story", {"realContent": {"scene": "scene_ro4_end2_enter"}}),
        ("300", "boss", {"stage": PORTAL_BOSS}),
    )
    nodes = {
        node_id: {
            "index": node_id,
            "pos": {"x": x, "y": 0},
            "next": [{"x": x + 1, "y": 0}] if x < len(layout) - 1 else [],
            "type": node_types[kind],
            **details,
        }
        for x, (node_id, kind, details) in enumerate(layout)
    }
    return {"id": PORTAL_ZONE, "index": PORTAL_INDEX, "variation": [], "nodes": nodes}


def angel_enter_portal(route, *, floor, node_id, choice, parent_cursor, node_types):
    if (
        not route or route.get("phase") != "paid" or floor != PORTAL_FLOOR
        or route["nodeId"] != node_id or choice != "choice_ro4_eportal1_3"
        or parent_cursor["zone"] != 999 + PORTAL_FLOOR or parent_cursor["position"] is None
    ):
        return None
    return {
        "state": {"phase": "in_portal", "parentFloor": PORTAL_FLOOR, "parentCursor": deepcopy(parent_cursor)},
        "cursor": {"zone": PORTAL_INDEX, "position": None},
        "zone": _portal_zone(node_types),
    }


def angel_portal_context(route, *, zone_index):
    if not route or route.get("phase") != "in_portal" or zone_index != PORTAL_INDEX:
        return None
    return {"floor": route["parentFloor"], "zoneId": PORTAL_ZONE}


def angel_exit_portal(route, *, zone_index, node_id, stage_id=None, accepted_win=False, declined=False):
    if angel_portal_context(route, zone_index=zone_index) is None:
        return None
    if accepted_win and not declined and node_id == "300" and stage_id == PORTAL_BOSS:
        phase = "returned"
    elif declined and not accepted_win and node_id == "200" and stage_id is None:
        phase = "abandoned"
    else:
        return None
    return {"state": {"phase": phase}, "cursor": deepcopy(route["parentCursor"])}


def angel_boss_advance(route, *, floor, stage_id, accepted_win, has_time_and_light, has_final_key):
    if not route or not accepted_win or not has_time_and_light or has_final_key:
        return None
    if route.get("phase") == "returned" and floor == 5 and stage_id in ("ro4_b_4", "ro4_b_5", "ro4_b_4_b", "ro4_b_5_b"):
        return {
            "kind": "advance", "state": {"phase": "finale"}, "floor": 6,
            "zoneId": "zone_6", "stageId": FINALE_BOSS, "endingId": ENDING,
        }
    if route.get("phase") == "finale" and floor == 6 and stage_id == FINALE_BOSS:
        return {"kind": "settle", "endingId": ENDING}
    return None
