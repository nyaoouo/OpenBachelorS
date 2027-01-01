import re

from ..battle_report import hp_ratios
from ..progress import ordinary_map


IMPECCABLE_ENROLL_TS = 1736409600
PROPHECY = "rogue_4_relic_final_7"
DESPAIR = "rogue_4_fragment_D_20"
FINAL_KEY = "rogue_4_relic_final_11"
FORGE = "scene_ro4_fin4_enter"
# 热水壶, in place of a relic of the forge which the run already holds.
KETTLE = "rogue_4_relic_legacy_29"
# PRTS: 空无前兆 on floors II to V, 孤注一掷 on IV to VI.
OMEN_FLOORS, FORGE_FLOORS = (2, 3, 4, 5), (4, 5, 6)
# The thought which is forged: (its scene, the relic beside the key). 去伪存真 makes 拯救 of 绝望 and 停止 of 拯救.
FORGES = {
    "rogue_4_fragment_D_22": ("scene_ro4_fin6", "rogue_4_relic_final_10"),
    "rogue_4_fragment_D_21": ("scene_ro4_fin5", "rogue_4_relic_final_9"),
    DESPAIR: ("scene_ro4_fin4", "rogue_4_relic_final_8"),
}
FORGED_RELICS = tuple(relic for _, relic in FORGES.values())
SHADOW_ENEMY = "enemy_2093_skzams"
FINALE_STAGE = "ro4_b_8"
ENDING = "ro4_ending_5"

# PRTS: 终曲合声 comes in every 作战 and 紧急作战.
_SHADOW_BATTLE = re.compile(r"ro4_[ne]_\d+_\d+")
_SHADOW_FULL_HP = 10000
_FIFTH_BOSSES = ("ro4_b_4", "ro4_b_5", "ro4_b_4_b", "ro4_b_5_b")
_PREDECESSORS = {
    "angel": (_FIFTH_BOSSES, "zone_6", "ro4_b_6"),
    "lotus": (("ro4_b_4_c", "ro4_b_5_c", "ro4_b_4_d", "ro4_b_5_d"), "zone_7", "ro4_b_7"),
}
_INTERMEDIATE_BOSSES = {destination[1:] for destination in _PREDECESSORS.values()}


def offer_impeccable_route(game, *, successful_ending_ts):
    if (
        game["theme"] != "rogue_4" or not ordinary_map(game)
        or successful_ending_ts is None or successful_ending_ts < IMPECCABLE_ENROLL_TS
    ):
        return None
    return {"phase": "offered"}


def impeccable_omen(route, *, floor, scene_id, choice_id):
    if (
        not route or route.get("phase") != "offered" or floor not in OMEN_FLOORS
        or scene_id != "scene_ro4_fin3_enter"
    ):
        return None
    if choice_id == "choice_ro4_fin3_1":
        return {
            "state": {"phase": "prophecy", "shadowHpBp": _SHADOW_FULL_HP},
            "sceneId": "scene_ro4_fin3_1", "relicId": PROPHECY, "randomRelic": False,
        }
    if choice_id == "choice_ro4_fin3_2":
        return {
            "state": {"phase": "declined"}, "sceneId": "scene_ro4_fin3_2",
            "relicId": None, "randomRelic": True,
        }
    return None


def impeccable_shadow_start(route, *, floor, zone_id, node_id, stage_id, relics):
    if not route or route.get("phase") != "prophecy" or not node_id or not _SHADOW_BATTLE.fullmatch(stage_id):
        return None
    inst_id = route.get("prophecyInstId")
    hp = route.get("shadowHpBp")
    if not inst_id or relics.get(inst_id, {}).get("id") != PROPHECY:
        return None
    if type(hp) is not int or not 1 <= hp <= _SHADOW_FULL_HP:
        return None
    return {
        "group": "shadow",
        "binding": {
            "floor": floor, "zoneId": zone_id, "nodeId": node_id, "stageId": stage_id,
            "prophecyInstId": inst_id, "shadowHpBp": hp,
        },
    }


def impeccable_shadow_result(route, *, binding, won, events, relics):
    """What a battle with 终曲合声 changes; the client logs its share of life when it leaves or falls."""
    start = impeccable_shadow_start(
        route, floor=binding.get("floor"), zone_id=binding.get("zoneId"),
        node_id=binding.get("nodeId"), stage_id=binding.get("stageId"), relics=relics,
    )
    ratio = min(hp_ratios(events, SHADOW_ENEMY), default=None)
    if start is None or start["binding"] != binding or ratio is None or not won and ratio <= 0:
        return None
    inst_id = binding["prophecyInstId"]
    if ratio > 0:
        remaining = min(max(1, round(ratio * _SHADOW_FULL_HP)), binding["shadowHpBp"])
        return {
            # A lost battle pays nothing for it, but the wounds stay.
            "kind": "escaped" if won else "wounded",
            "state": {"phase": "prophecy", "prophecyInstId": inst_id, "shadowHpBp": remaining},
        }
    return {
        "kind": "defeated",
        "state": {
            "phase": "reward_pending",
            "battle": {key: binding[key] for key in ("floor", "zoneId", "nodeId", "stageId")},
        },
        "removeRelicInstId": inst_id,
        "rewardItemId": DESPAIR,
    }


def shadow_life(binding):
    """enemyHpInfo of its battle: the share of life it comes back with."""
    return {SHADOW_ENEMY: binding["shadowHpBp"] / _SHADOW_FULL_HP}


def impeccable_claim(route, *, battle, fragment):
    if (
        not route or route.get("phase") != "reward_pending" or not battle or route.get("battle") != battle
        or not fragment or fragment.get("id") != DESPAIR
        or fragment.get("used") is not False or not fragment.get("index")
    ):
        return None
    return {"phase": "despair"}


def forge_choice(scene, number):
    return f"{scene.replace('scene', 'choice')}_{number}"


FORGE_CHOICES = tuple(forge_choice(scene, number) for scene, _ in FORGES.values() for number in (1, 2))
FORGE_LEAVES = tuple(forge_choice(scene, 3) for scene, _ in FORGES.values())


def forge_thought(fragments, forged=()):
    """The unused thought the run can still forge, each kind once; None without one."""
    held = {piece["id"]: index for index, piece in fragments.items() if not piece["used"]}
    return next(((thought, held[thought]) for thought in FORGES if thought in held and thought not in forged), None)


def forge_scene(fragments, forged=()):
    held = forge_thought(fragments, forged)
    return FORGE if held is None else f"{FORGES[held[0]][0]}_enter"


def key_forged(route):
    """Whether a key waits for the boss of floor V; the omen and its battles go on beside it."""
    return route["phase"] not in ("intermediate", "finale") and ("forged" in route or route["phase"] == "forged")


def impeccable_forge(route, *, floor, scene_id, choice_id, fragments, held_relics):
    if (
        not route or route.get("phase") == "finale" or floor not in FORGE_FLOORS
        or (held := forge_thought(fragments, route.get("forged", ()))) is None
    ):
        return None
    thought, inst_id = held
    scene, relic_id = FORGES[thought]
    if scene_id != f"{scene}_enter" or choice_id not in (forge_choice(scene, 1), forge_choice(scene, 2)):
        return None
    order = {"thought": thought, "usedIds": [inst_id], "spentWeight": fragments[inst_id]["weight"]}
    if choice_id == forge_choice(scene, 1):
        # The omen, 终曲合声 and the road of floor VI go on beside the key.
        going_on = route if route["phase"] in ("offered", "prophecy", "intermediate") else {"phase": "forged"}
        return {
            **order, "state": {**going_on, "forged": [*route.get("forged", ()), thought]},
            "sceneId": f"{scene}_1", "randomRelic": False,
            "relicIds": [KETTLE if item in held_relics else item for item in (FINAL_KEY, relic_id)],
        }
    # A key already forged stays good when a further thought is given up.
    state = {"phase": "declined"} if route["phase"] == "despair" else route
    return {**order, "state": state, "sceneId": f"{scene}_2", "relicIds": [], "randomRelic": True}


def _finale(floor):
    return {
        "kind": "advance", "state": {"phase": "finale", "floor": floor}, "floor": floor,
        "zoneIndex": 999 + floor, "zoneId": "zone_8", "stageId": FINALE_STAGE,
    }


def impeccable_boss_advance(
    route, *, floor, zone_id, node_id, stage_id, accepted_battle, reward_confirmed, has_final_key, predecessor=None,
):
    if not route:
        return None
    phase = route.get("phase")
    confirmed_win = (
        reward_confirmed and bool(node_id) and accepted_battle is not None
        and accepted_battle.get("kind") == "battle_finish" and accepted_battle.get("won") is True
        and accepted_battle.get("floor") == floor and accepted_battle.get("nodeId") == node_id
        and accepted_battle.get("stageId") == stage_id
    )
    if phase == "finale" and stage_id == FINALE_STAGE:
        if confirmed_win and has_final_key and zone_id == "zone_8" and floor in (6, 7) and route.get("floor") == floor:
            return {"kind": "settle", "endingId": ENDING}
        return {"kind": "blocked"}

    if not confirmed_win or not has_final_key:
        return None
    if phase == "intermediate" and floor == 6:
        if (zone_id, stage_id) != (route.get("zoneId"), route.get("stageId")):
            return None
        if (zone_id, stage_id) in _INTERMEDIATE_BOSSES:
            return _finale(7)
        return None
    # Forged on 辉光天顶 or 逍遥兰若: the last floor comes after their boss.
    if not key_forged(route):
        return None
    if floor == 6 and (zone_id, stage_id) in _INTERMEDIATE_BOSSES:
        return _finale(7)
    if (floor, zone_id) != (5, "zone_5"):
        return None
    if predecessor is None:
        return _finale(6) if stage_id in _FIFTH_BOSSES else None

    preceding_route = predecessor.get("route")
    destination = _PREDECESSORS.get(preceding_route)
    if destination is None or predecessor.get("stageId") != stage_id:
        return None
    stages, next_zone, next_stage = destination
    if stage_id not in stages:
        return None
    return {
        "kind": "intermediate", "predecessor": preceding_route,
        "state": {"phase": "intermediate", "zoneId": next_zone, "stageId": next_stage},
        "floor": 6, "zoneIndex": 1005, "zoneId": next_zone, "stageId": next_stage,
    }
