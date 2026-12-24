_SCOUT = "scene_ro3_scout_enter"
_CAPTIVE = "scene_ro3_story3_enter"
_TAKE_ROADNET = "choice_ro3_scout_3"
_TAKE_GIFT = "choice_ro3_story3_1"
_DECLINE_GIFT = "choice_ro3_story3_2"
_LEAVE = "choice_leave"
_ROADNET = "rogue_3_relic_boss_2b"
_GIFT = "rogue_3_relic_boss_2"
_CHAOS_CHANGE = 3
_URGENT_STAGES = frozenset(f"ro3_e_4_{index}" for index in range(1, 9))
_FOLLOWUP_PHASES = {
    "scene_ro3_scout_1": "roadnet",
    "scene_ro3_story3_1": "claimed",
    "scene_ro3_story3_2": "declined",
}


def sami_abyss_eligible(game, record, *, has_talent) -> bool:
    if (
        not has_talent or game["theme"] != "rogue_3" or game["mode"] != "NORMAL"
        or game["modeGrade"] != 0 or ("predefined" in game and game["predefined"])
    ):
        return False
    if "endingCnt" not in record or "NORMAL" not in record["endingCnt"]:
        return False
    normal = record["endingCnt"]["NORMAL"]
    return "ro3_ending_2" in normal and normal["ro3_ending_2"] > 0


def _phase(route):
    return route["phase"] if route is not None and "phase" in route else None


def sami_abyss_floor(route, *, floor, relic_ids) -> dict | None:
    phase = _phase(route)
    if floor == 3 and phase == "offered":
        return {"scene": _SCOUT}
    if floor == 4 and phase == "roadnet" and _ROADNET in relic_ids:
        return {"scene": _CAPTIVE, "requiresUrgent": True}
    return None


def sami_abyss_choices(route, scene_id, *, has_active_paradigms=False) -> dict[str, bool] | None:
    phase = _phase(route)
    if phase == "offered" and scene_id == _SCOUT:
        return {_TAKE_ROADNET: True, _LEAVE: True}
    if phase == "captive" and scene_id == _CAPTIVE:
        return {_TAKE_GIFT: True, _DECLINE_GIFT: not has_active_paradigms}
    if scene_id in _FOLLOWUP_PHASES and _FOLLOWUP_PHASES[scene_id] == phase:
        return {_LEAVE: True}
    return None


def sami_abyss_choice(
    route, *, scene_id, choice_id, has_active_paradigms=False,
) -> dict | None:
    choices = sami_abyss_choices(route, scene_id, has_active_paradigms=has_active_paradigms)
    if choices is None or not choices.get(choice_id):
        return None
    if choice_id == _TAKE_ROADNET:
        return {"phase": "roadnet", "relicId": _ROADNET, "chaosDelta": 0}
    if choice_id == _TAKE_GIFT:
        return {"phase": "claimed", "relicId": _GIFT, "chaosDelta": _CHAOS_CHANGE}
    if choice_id == _DECLINE_GIFT:
        return {"phase": "declined", "relicId": None, "chaosDelta": -_CHAOS_CHANGE}
    phase = "declined" if scene_id == _SCOUT else route["phase"]
    return {"phase": phase, "relicId": None, "chaosDelta": 0}


def sami_abyss_roadnet_group(*, floor, stage_id, has_roadnet) -> str | None:
    if has_roadnet and floor == 4 and stage_id in _URGENT_STAGES:
        return "bossrelic"
    return None


def sami_abyss_after_urgent(
    route, *, floor, node_id, stage_id, accepted_battle, has_roadnet,
) -> dict | None:
    if (
        _phase(route) != "roadnet" or not node_id or "urgent" not in route
        or sami_abyss_roadnet_group(floor=floor, stage_id=stage_id, has_roadnet=has_roadnet) is None
        or accepted_battle is None or "won" not in accepted_battle or accepted_battle["won"] is not True
    ):
        return None
    urgent = route["urgent"]
    location = {"nodeId": node_id, "stageId": stage_id}
    if urgent is None or any(key not in urgent or urgent[key] != value for key, value in location.items()):
        return None
    location["floor"] = floor
    if any(key not in accepted_battle or accepted_battle[key] != value for key, value in location.items()):
        return None
    result = route.copy()
    result["phase"] = "captive"
    result["urgent"] = urgent.copy()
    return result


def sami_abyss_ready(route, relic_ids) -> bool:
    return _phase(route) == "claimed" and _GIFT in relic_ids
