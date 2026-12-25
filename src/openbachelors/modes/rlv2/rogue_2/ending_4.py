"""rogue_2 水月与深蓝之树: the ascension route for ending 4."""
from math import inf


MIZUKI_ASCENSION = "mizukiAscension"
BISHOP = "rogue_2_relic_curse_7"
HEART = "rogue_2_relic_curse_8"
MEMORIES = "rogue_2_relic_curse_9"
TREE = "rogue_2_relic_curse_10"

BEGINNING_SCENE = "scene_ro2_bossb1_enter"
RESEARCH_CHOICE = "choice_ro2_bossb1_1"
# The boss of floor V: of ending 1, or of ending 2 when the knight was escorted.
FIFTH_FLOOR_BOSSES = ("ro2_b_4", "ro2_b_5")
RITUAL_SCENE = "scene_ro2_bossc2_enter"
ASCENSION_SCENE = "scene_ro2_bossc3_enter"
ASCENSION_CHOICES = {
    "choice_ro2_bossc3_1": ("rogue_2_relic_grace_88", 90),
    "choice_ro2_bossc3_2": ("rogue_2_relic_grace_89", 50),
    "choice_ro2_bossc3_3": ("rogue_2_relic_grace_90", 0),
}
WATER_ASCENSION_SCENES = {
    "scene_ro2_bossb1_3", RITUAL_SCENE, "scene_ro2_bossc2_1", "scene_ro2_bossc2_2",
    ASCENSION_SCENE, *(choice.replace("choice_", "scene_", 1) for choice in ASCENSION_CHOICES),
}
ASCENSION_RELICS = frozenset(relic for relic, _ in ASCENSION_CHOICES.values())
CHOICE_EFFECTS = {
    "choice_ro2_bossb1_3": (MEMORIES, -100, "memories"),
    "choice_ro2_bossc2_1": (None, 30, "ritual_complete"),
    "choice_ro2_bossc2_2": (TREE, 0, "ritual_complete"),
    **{choice: (relic, 0, "ascended") for choice, (relic, _) in ASCENSION_CHOICES.items()},
}


def mizuki_ascension_route(game, record):
    if game["theme"] != "rogue_2" or game["mode"] != "NORMAL" or game["predefined"]:
        return None

    endings = record["endingCnt"].copy() if "endingCnt" in record else {}
    if any(count > 0 for by_ending in endings.values() for count in by_ending.values()):
        return {"phase": "offered"}


def extend_beginning_scene(pending, route, lamp, *, research_open):
    """开端 holds the research of ending 3, the 深蓝 of ending 4, or both."""
    scene = pending["content"]["scene"]
    if not research_open:
        del scene["choices"][RESEARCH_CHOICE], scene["choiceAdditional"][RESEARCH_CHOICE]
    if route:
        extra = build_mizuki_ascension_scene(BEGINNING_SCENE, lamp, route)["content"]["scene"]
        scene["choices"].update(extra["choices"])
        scene["choiceAdditional"].update(extra["choiceAdditional"])


def mizuki_ascension_choices(scene_id, lamp, route):
    if route is None:
        return None
    phase = route["phase"]
    if scene_id == BEGINNING_SCENE and phase == "offered":
        return {"choice_ro2_bossb1_3": True}
    if not route.get("hasMemory"):
        return None

    if phase == "memories":
        if scene_id == "scene_ro2_bossb1_3":
            return {"choice_leave": True}
        if scene_id == RITUAL_SCENE:
            return {"choice_ro2_bossc2_1": True, "choice_ro2_bossc2_2": True}
    if phase == "ritual_complete" and scene_id in ("scene_ro2_bossc2_1", "scene_ro2_bossc2_2"):
        return {"choice_leave": True}
    if phase in ("memories", "ritual_complete") and scene_id == ASCENSION_SCENE:
        return {choice: lamp >= minimum for choice, (_, minimum) in ASCENSION_CHOICES.items()}
    if (
        phase == "ascended" and route.get("hasAscensionRelic")
        and scene_id in ("scene_ro2_bossc3_1", "scene_ro2_bossc3_2", "scene_ro2_bossc3_3")
    ):
        return {"choice_leave": True}


def mizuki_ascension_effect(choice_id):
    return CHOICE_EFFECTS.get(choice_id, (None, 0, None))


def mizuki_ascension_lamp_gain(route, *, won, hp_before, remaining_hp):
    if (
        not won or route is None or route["phase"] not in ("ritual_complete", "ascended")
        or not route.get("hasMemory") or not route.get("hasTree")
    ):
        return 0
    if not all(type(life) in (int, float) and 0 <= life < inf for life in (hp_before, remaining_hp)):
        return 0
    return 15 if remaining_hp >= hp_before else 0


def mizuki_ascension_floor(route, floor):
    if route is None:
        return None
    phase = route["phase"]
    if floor == 3 and phase == "offered":
        return {"scene": BEGINNING_SCENE, "stages": None, "extra_floor": False}
    if not route.get("hasMemory"):
        return None

    if floor == 4 and phase == "memories":
        return {"scene": RITUAL_SCENE, "stages": None, "extra_floor": False}
    if floor == 5 and phase in ("memories", "ritual_complete"):
        return {"scene": ASCENSION_SCENE, "stages": ("ro2_b_4",), "extra_floor": True}
    if floor == 6 and phase == "ascended" and route.get("hasAscensionRelic"):
        return {
            "scene": None, "stages": ("ro2_b_7",), "extra_floor": False,
            "zoneId": "zone_6", "index": 1005, "level": 6,
        }


def mizuki_ascension_continues(route, *, stage_id):
    return (
        route is not None and route["phase"] == "ascended" and route.get("hasMemory", False)
        and route.get("hasAscensionRelic", False) and stage_id in FIFTH_FLOOR_BOSSES
    )


def mizuki_ascension_state(current, progress):
    route = progress.get(MIZUKI_ASCENSION)
    if route is not None:
        relics = {item["id"] for _, item in current["inventory"]["relic"]}
        return {
            **route, "hasMemory": MEMORIES in relics, "hasTree": TREE in relics,
            "hasAscensionRelic": not ASCENSION_RELICS.isdisjoint(relics),
        }


def build_mizuki_ascension_scene(scene_id, lamp, route):
    from ..route import route_scene

    choices = mizuki_ascension_choices(scene_id, lamp, route) or {}
    costs, rewards = {}, {}
    for choice in choices:
        relic, delta, _ = mizuki_ascension_effect(choice)
        if relic is not None:
            rewards[choice] = [(relic, 1)]
        if delta > 0:
            rewards[choice] = [("rogue_2_san", delta)]
        elif delta < 0:
            costs[choice] = [("rogue_2_san", -delta)]
    pending = route_scene("rogue_2", scene_id, choices, rewards, costs=costs)
    pending["content"]["scene"]["choices"] = {choice: int(enabled) for choice, enabled in choices.items()}
    return pending
