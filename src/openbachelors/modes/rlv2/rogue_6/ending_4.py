import re
from random import Random

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....push_message import message
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..progress import ordinary_map
from .expedition import EXPEDITION_RELIC


BLACKFLOW_SUN = "blackflowSun"
PRAYER_RELIC = "rogue_6_relic_final_7"
PACT_RELIC = "rogue_6_relic_final_8"
PRAYER_COST = 10

ISLAND_FLOORS = (3, 4, 5)
# Sold on the way: nothing walks to the island, this part goes there and back along a whole row.
ISLAND_VEHICLE, ISLAND_VEHICLE_PRICE = "rogue_6_scrap_M_14", 4
ASH_PIT_STAGE = "ro6_s_1"
BUTTON_SCENE = "scene_ro6_end4_enter"
ISLAND_EXPLORER = "trap_344_shadvr"
ASH_PIT_EXPLORER = "trap_345_shadvt"
EXCAVATION_SKILL = "sktok_shadvt"
RESCUE_RELIC = "rogue_6_relic_final_9"
_FIRST_DEATH, _SECOND_DEATH = "rogue_6_feature_adventurer_disable", "rogue_6_feature_adventurer_dead_2"
RESCUE_SCENE, RESCUE_CHOICE = "scene_ro6_revive_enter", "choice_ro6_revive_1"
BLUEPRINT_RELIC = "rogue_6_relic_final_10"
CHART_SCENE = "scene_ro6_end5_enter"
CHART_RELIC_CHOICE, BLUEPRINT_CHOICE = "choice_ro6_end5_1", "choice_ro6_end5_3"
SUN_SCENES = {
    RESCUE_SCENE: (RESCUE_CHOICE, "choice_ro6_revive_3"),
    "scene_ro6_revive_1": ("choice_ro6_revive_2",),
    "scene_ro6_revive_2": ("choice_leave",),
    CHART_SCENE: (CHART_RELIC_CHOICE, BLUEPRINT_CHOICE, "choice_ro6_end5_5"),
    "scene_ro6_end5_1": ("choice_ro6_end5_2",),
    "scene_ro6_end5_2": ("choice_ro6_end5_4",),
    "scene_ro6_end5_3": ("choice_leave",),
}

_ISLAND_EXPLORERS = ((ISLAND_EXPLORER, None), ("trap_348_shadvr2", None))
_PIT_EXPLORERS = ((ASH_PIT_EXPLORER, EXCAVATION_SKILL), ("trap_349_shadvt2", "sktok_shadvt2"))

_PRAYER_OFFERS = {
    "scene_ro6_final1_enter": ("choice_ro6_final1_8", "scene_ro6_final1_4"),
    "scene_ro6_final1_1": ("choice_ro6_final1_10", "scene_ro6_final1_6"),
}
_PRAYER_FOLLOWUPS = {scene for _, scene in _PRAYER_OFFERS.values()}
_BUTTON_BRANCHES = {
    "choice_ro6_end4_1": "scene_ro6_end4_1",
    "choice_ro6_end4_2": "scene_ro6_end4_2",
}
_ENDINGS = {f"ro6_ending_{number}" for number in range(1, 5)}
_MIDDLE_BOSSES = {f"ro6_b_{number}": f"ro6_b_{number}_dlc1" for number in range(1, 4)}


def offer_sun_route(game, ending_times, *, enroll_time):
    if not ordinary_map(game) or not ending_times:
        return None
    if any(
        ending in _ENDINGS and type(timestamp) is int and timestamp >= enroll_time
        for ending, timestamp in ending_times.items()
    ):
        return {"phase": "offered"}
    return None


def chart_relic_weights(relics):
    """{relic id: weight} which 制图桌 can give of the (id, rarity) a run may offer."""
    weights = economy("chart.relic_weights")
    listed = {item_id: weights[item_id] for item_id, _ in relics if item_id in weights}
    # Without any of them, any precious relic; the choice must not turn empty.
    return listed or {item_id: 1 for item_id, rarity in relics if rarity == "SUPER_RARE"}


def on_island(position):
    """Whether a cell of a floor without a layout record is on its island."""
    # Such saves hold islands at y -2 and -3, or at y 4 and 5.
    return not -2 < position["y"] < 4


def is_island_battle(stage_id):
    return re.fullmatch(r"ro6_[ne]_\d_\d+_dlc1", stage_id) is not None


def sun_explorers(stage_id):
    """The explorer before and after his rescue, each with the skill that shows a finished excavation."""
    return _PIT_EXPLORERS if stage_id == ASH_PIT_STAGE else _ISLAND_EXPLORERS if is_island_battle(stage_id) else ()


def _has_open_prayer(held):
    return PRAYER_RELIC in held and PACT_RELIC not in held


def reopen_sun(route, relic_ids):
    """Without the pact in hand the route goes on, also in runs that an older version had closed."""
    if route["phase"] == "resolved" and _has_open_prayer(set(relic_ids)):
        route["phase"] = "prayer"


def sun_hidden_groups(route, relic_ids):
    """Items whose buffs close the level groups of an explorer who is gone; the client opens those of held relics."""
    held = set(relic_ids)
    if not _has_open_prayer(held):
        return ()
    dead, rescued = route.get("explorer") == "dead", RESCUE_RELIC in held
    return (*((_FIRST_DEATH,) if dead or rescued else ()), *((_SECOND_DEATH,) if dead and rescued else ()))


def sun_floor(route, *, floor, relic_ids, middle_stage_id, stages, seed):
    """The button, the battle pools and perhaps 制图桌 of the island on a new floor, or None."""
    held = set(relic_ids)
    if route:
        reopen_sun(route, held)
    if (
        floor not in ISLAND_FLOORS or not route or route["phase"] != "prayer" or not _has_open_prayer(held)
        or EXPEDITION_RELIC in held
    ):
        return None
    # The islands use the battles of the next floor; floor VI has none of its own.
    level = min(floor + 1, 5)
    pools = {
        kind: sorted(key for key in stages if key.startswith(f"ro6_{kind}_{level}_") and is_island_battle(key))
        for kind in ("n", "e")
    }
    # PRTS: 制图桌 may be the 不期而遇 of the island, until it was met.
    chart = (
        not route.get("chartMet") and BLUEPRINT_RELIC not in held
        and Random(f"{seed}:{floor}:chart").random() < economy("chart.island_chance")
    )
    return {
        "scene": BUTTON_SCENE, "incident": CHART_SCENE if chart else None,
        "stages": pools, "bossStageId": _MIDDLE_BOSSES.get(middle_stage_id),
    }


def rescue_due(route, relic_ids):
    """Whether the next unmarked 不期而遇 is 手术祭坛."""
    held = set(relic_ids)
    return (
        bool(route) and _has_open_prayer(held) and RESCUE_RELIC not in held
        and route.get("explorer") == "dead" and not route.get("rescueDeclined")
    )


def loss_news(route):
    """Once after the explorer first falls: the messages by which the client says so."""
    if not route or "lossNews" not in route:
        return []
    del route["lossNews"]
    constants = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["gridZone"]["moduleConsts"]
    return [
        message("rlv2BattleEventSimple", {"eventId": constants["shadvrDieEventId"], "unitId": unit_id})
        for _, unit_id in constants["shadvrFirstDieTrapIds"]
    ]


def _news_of(explorer, route, rescued):
    """The mark of a first fall, which `loss_news` takes."""
    return {"lossNews": True} if explorer == "dead" and route["explorer"] != "dead" and not rescued else {}


def sun_choices(route, *, node, scene_id, gold, relic_ids, expedition_committed):
    if not route or not node or not node.get("nodeId"):
        return None
    phase = route["phase"]
    floor = node["floor"]
    held = set(relic_ids)
    if node["role"] == "final" and floor in (1, 2) and node["zoneId"] == f"zone_{floor}":
        if phase == "offered" and scene_id in _PRAYER_OFFERS:
            if expedition_committed or PRAYER_RELIC in held or PACT_RELIC in held:
                return {"choice_leave": True}
            choice_id, _ = _PRAYER_OFFERS[scene_id]
            return {choice_id: gold >= PRAYER_COST, "choice_leave": True}
        if phase == "prayer" and PRAYER_RELIC in held and scene_id in _PRAYER_FOLLOWUPS:
            return {"choice_leave": True}

    if (
        node["role"] == "button" and floor in ISLAND_FLOORS and node["zoneId"] in (f"zone_{floor}", "zone_4_1")
        and phase == "prayer" and _has_open_prayer(held)
    ):
        alive = route["explorer"] == "alive"
        if scene_id == BUTTON_SCENE:
            return {"choice_ro6_end4_1": alive, "choice_ro6_end4_2": True}
        if scene_id == "scene_ro6_end4_1":
            return {"choice_ro6_end4_3": alive}
        if scene_id == "scene_ro6_end4_2":
            return {"choice_leave": True}
    return None


def sun_choice(route, *, node, scene_id, choice_id, gold, relic_ids, expedition_committed):
    choices = sun_choices(
        route, node=node, scene_id=scene_id, gold=gold,
        relic_ids=relic_ids, expedition_committed=expedition_committed,
    )
    if not choices or not choices.get(choice_id):
        return None
    if choice_id == "choice_leave":
        return {"leaveNode": True}
    if scene_id in _PRAYER_OFFERS:
        _, next_scene = _PRAYER_OFFERS[scene_id]
        return {
            "route": {"phase": "prayer", "explorer": "alive"}, "sceneId": next_scene,
            "goldCost": PRAYER_COST, "relicId": PRAYER_RELIC,
        }
    if choice_id in _BUTTON_BRANCHES:
        return {"sceneId": _BUTTON_BRANCHES[choice_id]}
    return {
        "route": {**route, "phase": "ashPit", "ashNodeId": node["nodeId"]},
        "stageId": ASH_PIT_STAGE,
    }


def _explorer_state(observation, actor_id, *, skill_id=None):
    if (
        not observation or observation.get("actorId") != actor_id
        or type(observation.get("alive")) is not bool or "skillId" not in observation
    ):
        return "unknown"
    observed_skill = observation["skillId"]
    alive = observation["alive"]
    if observed_skill is not None and (not alive or observed_skill != skill_id):
        return "unknown"
    return "alive" if alive else "dead"


def sun_after_battle(route, *, binding, accepted_battle, relic_ids):
    held = set(relic_ids)
    if (
        not route or not binding or not accepted_battle
        or binding["floor"] not in ISLAND_FLOORS or not binding["nodeId"]
        or accepted_battle.get("won") is not True or not accepted_battle.get("reportId")
        or any(accepted_battle.get(field) != binding[field] for field in ("floor", "nodeId", "stageId"))
        or not _has_open_prayer(held)
    ):
        return None

    observation = accepted_battle.get("observation")
    rescued = RESCUE_RELIC in held
    if binding["role"] == "islandBattle" and is_island_battle(binding["stageId"]) and route["phase"] == "prayer":
        if route["explorer"] == "dead":
            return None
        actor_id, _ = _ISLAND_EXPLORERS[rescued]
        explorer = _explorer_state(observation, actor_id)
        return {
            "route": {**route, "explorer": explorer, **_news_of(explorer, route, rescued)}, "rewardRelicId": None,
        }
    if (
        binding["role"] == "ashPit" and binding["stageId"] == ASH_PIT_STAGE
        and route["phase"] == "ashPit" and route["ashNodeId"] == binding["nodeId"]
    ):
        actor_id, skill_id = _PIT_EXPLORERS[rescued]
        explorer = _explorer_state(observation, actor_id, skill_id=skill_id)
        if explorer == "alive" and observation["skillId"] == skill_id:
            return {
                "route": {"phase": "resolved", "explorer": explorer, "reportId": accepted_battle["reportId"]},
                "rewardRelicId": PACT_RELIC,
            }
        # Without the pact the next floor has another island.
        return {
            "route": {**route, "phase": "prayer", "explorer": explorer, **_news_of(explorer, route, rescued)},
            "rewardRelicId": None,
        }
    return None
