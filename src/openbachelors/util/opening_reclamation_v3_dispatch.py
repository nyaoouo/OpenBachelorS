import random

from .const_json_loader import ConstJsonLike


EXPEDITION_KEY = "opening_reclamation_v3"
_RA4 = "sandbox_2_node_04"
_RA5 = "sandbox_2_node_05"
_SCENES = {
    _RA4: ("scene_afterparty_1_enter", 2, 20, 30),
    _RA5: ("scene_tree_insect_1_enter", 2, 10, 30),
    "sandbox_2_node_06": ("scene_treasure_bird_1_enter", 2, 10, 30),
    "sandbox_2_node_25": ("scene_lofty_character_1_enter", 2, 10, 30),
    "sandbox_2_node_20": ("scene_wander_tamer_2_enter", 3, 20, 55),
    "sandbox_2_node_12": ("scene_war_anxiety_1_enter", 2, 10, 30),
    "sandbox_2_node_28": ("scene_no_where_2_enter", 3, 30, 50),
    "sandbox_2_node_19": ("scene_wanted_research_2_enter", 3, 30, 80),
    "sandbox_2_node_16": ("scene_young_teacher_1_enter", 2, 10, 50),
    "sandbox_2_node_09": ("scene_weird_prank_2_enter", 3, 30, 50),
    "sandbox_2_node_14": ("scene_unfair_distribution_2_enter", 3, 60, 100),
    "sandbox_2_node_07": ("scene_liasion_sos_1_enter", 2, 10, 20),
}
_RESOURCE_POOL = "expedition_resource_pool"
_NORMAL_FOOD_POOL = "expedition_normal_food_pool"
_ADVANCE_RESOURCE_POOL = "expedition_advance_resource_pool"
_ADVANCE_TACTICAL_POOL = "expedition_advance_tactical_pool"
# Local pool assignments by family and option. Keep the fixed rewards for the original windows.
_LOCAL_REWARDS = {
    "choice_afterparty": (
        (_RESOURCE_POOL, "sandbox_2_wood"),
        (_RESOURCE_POOL, "sandbox_2_stone"),
    ),
    "choice_tree_insect": (
        (_RESOURCE_POOL, "sandbox_2_wood"),
        (_NORMAL_FOOD_POOL, "sandbox_2_venison"),
    ),
    "choice_treasure_bird": (
        ("expedition_normal_tactical_pool", "sandbox_2_tactical_1"),
        (_RESOURCE_POOL, "sandbox_2_iron"),
    ),
    "choice_lofty_character": (
        (_NORMAL_FOOD_POOL, "sandbox_2_poultry"),
        ("expedition_ultra_food_pool", "sandbox_2_supermeat"),
    ),
    "choice_wander_tamer": (
        (_NORMAL_FOOD_POOL, "sandbox_2_beef"),
        ("expedition_advance_food_pool", "sandbox_2_supermeat"),
    ),
    "choice_war_anxiety": (
        (_RESOURCE_POOL, "sandbox_2_stone"),
        (_RESOURCE_POOL, "sandbox_2_wood"),
    ),
    "choice_no_where": (
        (_NORMAL_FOOD_POOL, "sandbox_2_crab"),
        (_NORMAL_FOOD_POOL, "sandbox_2_wheat"),
    ),
    "choice_wanted_research": (
        (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_4"),
        (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_8"),
    ),
    "choice_young_teacher": (
        (_NORMAL_FOOD_POOL, "sandbox_2_beef"),
        (_ADVANCE_RESOURCE_POOL, "sandbox_2_plank"),
    ),
    "choice_weird_prank": (
        (_RESOURCE_POOL, "sandbox_2_iron"),
        ("expedition_normal_tactical_pool", "sandbox_2_tactical_2"),
    ),
    "choice_unfair_distribution": (
        ("expedition_ultra_food_pool", "sandbox_2_supermeat"),
        (_ADVANCE_RESOURCE_POOL, "sandbox_2_brick"),
    ),
    "choice_liasion_sos": (
        (_ADVANCE_RESOURCE_POOL, "sandbox_2_steel"),
        (_ADVANCE_TACTICAL_POOL, "sandbox_2_tactical_7"),
    ),
}


def dispatch_day(node_id, day, power, previous, *, stage=None):
    if (
        previous is None or previous.get("day") != day - 1
        or previous.get("terminal") is not False or previous.get("success") is not False
    ):
        return False
    if stage is not None:
        return (
            2 <= day <= stage["maxDay"]
            and stage["dayTargetValues"][day - 2] <= power < stage["targetPowerValue"]
        )
    if node_id not in _SCENES:
        return False
    _, rest_day, minimum_power, target_power = _SCENES[node_id]
    return day == rest_day and minimum_power <= power < target_power


def _dispatched_ids(run):
    if "dispatchedIds" in run:
        return run["dispatchedIds"]
    return run.get("dispatch", {}).get("charInstIds", ())


def dispatch_candidates(owned, characters, *, hired_char_ids, garrison_ids, dispatched_ids):
    hired = set(hired_char_ids)
    occupied = {str(instance) for instance in garrison_ids}
    occupied.update(str(instance) for instance in dispatched_ids)
    candidates = {}
    for instance, operator in owned.items():
        owner_id = str(instance)
        char_id = operator["charId"]
        if owner_id in occupied or char_id in hired or char_id not in characters:
            continue
        candidates[owner_id] = {
            "profession": characters[char_id]["profession"],
            "elite": operator["evolvePhase"],
        }
    return candidates


def _requirement(config, choice_id):
    expedition_id = config["eventChoiceData"][choice_id]["expeditionId"]
    if expedition_id is None:
        return None
    return config["eventExpeditionData"][expedition_id].copy()


def _dispatch_reward(config, choice_id, fixed):
    family, _, option = choice_id.rsplit("_", 2)
    pool_id, reward_id = _LOCAL_REWARDS[family][int(option) - 1]
    pool = config["itemRandomPoolData"][pool_id]["normalItemList"].copy()
    if fixed:
        item = next(row for row in pool if row["itemId"] == reward_id)
    else:
        pool = [row for row in pool if row["weight"] > 0 and row["count"] > 0]
        if not pool:
            return []
        item = random.choices(pool, weights=[row["weight"] for row in pool])[0]
    item_type = config["itemExtraData"][item["itemId"]]["itemType"]
    return [{"id": item["itemId"], "count": item["count"], "type": item_type}]


def _matches(candidate, requirement):
    return (
        candidate["profession"] == requirement["requiredProfession"]
        and candidate["elite"] >= requirement["minEliteRank"]
    )


def dispatch_event(config, candidates, *, node_id=_RA4, day=None):
    scenes = config["eventSceneData"]
    fixed = node_id in _SCENES and (day is None or day == _SCENES[node_id][1])
    if fixed:
        scene_id = _SCENES[node_id][0]
    elif day is None:
        return None
    else:
        # No scene weights or stage bindings in the table. Other days sample the remaining variants.
        scheduled = {row[0] for row in _SCENES.values()}
        scene_id = random.choice([key for key, _ in scenes if key not in scheduled])
    choices = []
    feasible = False
    for choice_id in scenes[scene_id]["choiceIdList"].copy():
        requirement = _requirement(config, choice_id)
        items = [] if requirement is None else _dispatch_reward(config, choice_id, fixed)
        available = requirement is None or (
            bool(items) and sum(_matches(candidate, requirement) for candidate in candidates.values())
            >= requirement["charCount"]
        )
        if requirement is not None and available:
            feasible = True
        choices.append({
            "choiceId": choice_id,
            "available": available,
            "expeditionModel": requirement,
            "rewardItemList": items,
        })
    if feasible or day is not None:
        return {"sceneId": scene_id, "choices": choices}
    return None


def _v3_current(data):
    for key in ("sandboxPerm", "template", "SANDBOX_V3", "sandbox_2", "current"):
        if not isinstance(data, (dict, ConstJsonLike)) or key not in data:
            return None
        data = data[key]
    return data


def _project_v3_removed_crew(current, profile, run):
    if "dispatchedIds" not in run and not isinstance(run.get("dispatch", {}), dict):
        return
    assigned = _dispatched_ids(run)
    if not isinstance(assigned, (list, tuple)) or not assigned:
        return

    owned = profile["troop"]["chars"]
    instances = (str(instance) for instance in assigned)
    removed = [owned[instance]["charId"] for instance in instances if instance in owned]
    if removed:
        saved = _v3_current(profile)
        if saved is None or "troop" not in saved:
            return
        troop = saved["troop"]
        stored = troop["removeChar"] if "removeChar" in troop else None
        previous = stored.copy() if isinstance(stored, (list, ConstJsonLike)) else []
        # The daily roster consumes character IDs, while the run tracks owned instances.
        current.setdefault("troop", {})["removeChar"] = list(dict.fromkeys([*previous, *removed]))


def _legacy_day_report(profile, run, last):
    from .opening_reclamation_v3 import DAY_RESULT

    if run.get("expandedRest") or run.get("localWeather") or not isinstance(last, dict):
        return None
    if last.get("terminal") is not False or last.get("success") is not False:
        return None
    # Traversing a live overlay can create empty pending deltas after the response flush.
    saved = _v3_current(profile.copy())
    if saved is None or saved["state"] != DAY_RESULT or saved["save"] is None:
        return None
    game = saved["game"]
    day = game["day"]
    snapshot = saved["save"]
    if day != last.get("day") or ("day" in snapshot and snapshot["day"] != day):
        return None
    # Mirror the legacy aesthetics payment in next_day; band bonuses remain separate.
    income = 0
    if (
        day == 1 and not run.get("legacy") and saved["nodeId"] == "sandbox_2_node_23"
        and game["difficultyId"] == "difficulty_0"
    ):
        income = int(game["aesth"])
    # Older results may lack the gain because only the current power was retained.
    return {
        "gainPower": int(game["power"]) if day == 1 else last.get("gainPower", 0),
        "pros": int(game["pros"]),
        "aesth": int(game["aesth"]),
        "aesthCoin": income,
        "weather": game["weather"],
    }


def _project_v3_rest_shop_slots(current):
    shop = current.get("shop")
    if not isinstance(shop, dict) or not isinstance(shop.get("slots"), list):
        return

    for slot in shop["slots"]:
        if not isinstance(slot, dict):
            continue
        for client_key, saved_key in (("stock", "count"), ("nowPrice", "price")):
            if type(slot.get(saved_key)) is int:
                slot.setdefault(client_key, slot[saved_key])


def project_v3_rest_for_client(response_data, *, profile=None):
    current = _v3_current(response_data)
    if not isinstance(current, dict):
        return
    _project_v3_rest_shop_slots(current)
    metadata = profile.extra_save.save_obj.get(EXPEDITION_KEY) if profile is not None else None
    run = metadata.get("run") if isinstance(metadata, dict) else None
    if isinstance(run, dict):
        _project_v3_removed_crew(current, profile, run)
    if current.get("state") == 5:
        last = run.get("lastBattle") if isinstance(run, dict) else None
        if isinstance(last, dict) and last.get("terminal") is True:
            # GAME_FINISH opens settlement; NORM_GAP opens the next construction screen.
            current["state"] = 6
        elif isinstance(current.get("dailyReport"), dict):
            current["state"] = 3
        elif run is not None and (report := _legacy_day_report(profile, run, last)) is not None:
            current["dailyReport"] = report
            current["state"] = 3
    event = current.get("event")
    if event is None and current.get("state") == 1:
        game = current.get("game")
        if isinstance(game, dict) and type(game.get("day")) is int and game["day"] > 1:
            # Later rest uses the client's daily recruitment flow.
            current["state"] = 5
    if not isinstance(event, dict):
        return
    scene = event.get("sceneId")
    if not isinstance(scene, str) or not isinstance(event.get("choices"), list):
        return

    # Dispatches keep the server's preparation state until the assigned crew is resolved.
    # The client enters its EXPEDITION view only when this event is projected as state 4.
    if current.get("state", 1) == 1:
        current["state"] = 4
    # The client reads the scene and reward previews from its event DTO.
    event.setdefault("id", scene)
    event.setdefault("scene", scene)
    event.setdefault("choiceReward", {
        offer["choiceId"]: [{"id": reward["id"], "count": reward["count"]} for reward in offer["rewardItemList"]]
        for offer in event["choices"]
    })


def dispatch_choice(config, candidates, choice_id, char_list, *, node_id=_RA4, scene_id=None):
    if not isinstance(choice_id, str) or not isinstance(char_list, list):
        return None
    if scene_id is None:
        if node_id not in _SCENES:
            return None
        scene_id = _SCENES[node_id][0]
    scenes = config["eventSceneData"]
    if scene_id not in scenes or choice_id not in scenes[scene_id]["choiceIdList"].copy():
        return None

    # The caller settles the saved preview. Never draw another reward at claim time.
    requirement = _requirement(config, choice_id)
    if requirement is None:
        return {"charInstIds": []} if not char_list else None
    selected = [str(instance) for instance in char_list]
    if len(selected) != requirement["charCount"] or len(set(selected)) != len(selected):
        return None
    if any(key not in candidates or not _matches(candidates[key], requirement) for key in selected):
        return None
    return {"charInstIds": selected}
