PHANTOM_SILENCE = "phantomSilence"

_PRISON_STAGE = "ro1_ev_4"
_OBSERVATION_STAGE = "ro1_ev_5"
_PLAYWRIGHT_STAGE = "ro1_b_9"
_DANCE = "rogue_1_relic_n01"
_FIRST_ACT = "rogue_1_relic_n02"

PHANTOM_SILENCE_STAGE_FLOORS = {
    _PRISON_STAGE: 2,
    _OBSERVATION_STAGE: 5,
    _PLAYWRIGHT_STAGE: 6,
}

_SCENE_CHOICES = {
    "scene_writer1_enter": ("choice_writer1_1", "choice_writer1_2"),
    "scene_writer1_1": ("choice_writer1_3",),
    "scene_writer1_2": ("choice_leave",),
    "scene_writer2_enter": ("choice_writer2_1", "choice_writer2_2"),
    "scene_writer2_1": ("choice_writer2_3",),
    "scene_writer2_2": ("choice_leave",),
}
_SCENE_BATTLES = {
    ("scene_writer1_1", "choice_writer1_3"): _PRISON_STAGE,
    ("scene_writer2_1", "choice_writer2_3"): _OBSERVATION_STAGE,
}
_BATTLE_REWARDS = {_PRISON_STAGE: _DANCE, _OBSERVATION_STAGE: _FIRST_ACT}


def phantom_silence_eligible(game, record):
    if game["theme"] != "rogue_1" or game["mode"] != "NORMAL" or game["predefined"]:
        return False
    endings = record.get("endingCnt", {}).get("NORMAL", {})
    return any(endings.get(f"ro_ending_{number}", 0) > 0 for number in range(1, 5))


def phantom_silence_floor(floor, relic_ids):
    if floor == 2:
        return {"scene": "scene_writer1_enter", "stages": None, "extra_floor": False}
    relics = set(relic_ids)
    if _DANCE not in relics:
        return None
    if floor == 5:
        return {"scene": "scene_writer2_enter", "stages": None, "extra_floor": True}
    if floor == 6 and _FIRST_ACT in relics:
        return {"scene": None, "stages": (_PLAYWRIGHT_STAGE,), "extra_floor": False}
    return None


def phantom_silence_choices(scene_id):
    return _SCENE_CHOICES.get(scene_id)


def phantom_silence_battle(scene_id, choice_id, *, floor, relic_ids):
    stage_id = _SCENE_BATTLES.get((scene_id, choice_id))
    if stage_id is None or floor != PHANTOM_SILENCE_STAGE_FLOORS[stage_id]:
        return None
    if stage_id == _OBSERVATION_STAGE and _DANCE not in relic_ids:
        return None
    return stage_id


def phantom_silence_reward(stage_id, *, floor, won, relic_ids):
    item_id = _BATTLE_REWARDS.get(stage_id)
    if not won or item_id is None or floor != PHANTOM_SILENCE_STAGE_FLOORS[stage_id]:
        return None
    relics = set(relic_ids)
    if item_id in relics or (stage_id == _OBSERVATION_STAGE and _DANCE not in relics):
        return None
    return item_id


def phantom_silence_continues(stage_id, *, floor, won, relic_ids):
    return (
        won and floor == 5 and stage_id in ("ro1_b_6", "ro1_b_7")
        and {_DANCE, _FIRST_ACT}.issubset(relic_ids)
    )
