import json
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from ..const.filepath import CRISIS_V2_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import decode_battle_log
from ..mission.missions import grant_mission_reward
from ..user.profile_cosmetics import player_owns_opening_cosmetic
from ..quest.stage import COMPLETE, FAILED, PASSED, has_cleared_opening_stage


MATRIX_INITIALIZED = "opening_recal_rune_initialized"
MATRIX_ATTEMPT = "opening_recal_rune_attempt"
MATRIX_RECEIPT = "opening_recal_rune_receipt"
MEDAL_TEMPLATES = frozenset({"RecalRuneStageScoreSome"})
REWARD_FIELDS = {0: "junior", 1: "senior", "JUNIOR": "junior", "SENIOR": "senior"}


def _catalog():
    return const_json_loader[CRISIS_V2_TABLE]["recalRuneData"]


def _available(player, data):
    return any(has_cleared_opening_stage(player, stage_id)
               for _, stage_id in data["constData"]["unlockLevelIds"])


def refresh_opening_recal_rune(player, timestamp):
    data = _catalog()
    extra = player.extra_save.save_obj
    initialized = extra.get(MATRIX_INITIALIZED, False)
    seasons = player["recalRune"]["seasons"]
    for season_id, season in data["seasons"]:
        if timestamp < season["startTs"]:
            continue
        reset = not initialized or season_id not in seasons
        if reset:
            # Old opening templates used legacy demonstration scores. That route
            # never recorded an accepted battle or granted a batch reward.
            junior, senior = season["juniorReward"], season["seniorReward"]
            furniture = player["building"]["furniture"]
            seasons[season_id] = {
                "stage": {},
                "reward": {
                    "junior": int(junior["id"] in furniture
                                  and furniture[junior["id"]]["count"] > 0),
                    "senior": int(player_owns_opening_cosmetic(player, senior["type"], senior["id"])),
                },
            }
        stages = seasons[season_id]["stage"]
        for stage_id, _ in season["stages"]:
            if reset or stage_id not in stages:
                stages[stage_id] = {"state": 0, "record": 0, "runes": []}
    extra[MATRIX_INITIALIZED] = True


def _stage(data, season_id, stage_id, timestamp):
    seasons = data["seasons"]
    if not isinstance(season_id, str) or season_id not in seasons:
        return None
    season = seasons[season_id]
    stages = season["stages"]
    if timestamp >= season["startTs"] and isinstance(stage_id, str) and stage_id in stages:
        return stages[stage_id]


def _score(stage, selection):
    if not isinstance(selection, list) or not all(isinstance(rune, str) for rune in selection):
        return None
    runes = stage["runes"]
    chosen = set(selection)
    if len(chosen) != len(selection) or any(rune not in runes for rune in chosen):
        return None
    groups = set()
    required_groups = {
        rune["exclusiveGroupId"] for _, rune in runes
        if rune["essential"] and rune["exclusiveGroupId"]
    }
    for rune_id in selection:
        group = runes[rune_id]["exclusiveGroupId"]
        if group in groups:
            return None
        if group:
            groups.add(group)
    if not required_groups <= groups:
        return None
    return sum(rune["score"] for rune_id, rune in runes if rune_id in chosen
               or (rune["essential"] and not rune["exclusiveGroupId"]))


def start_opening_recal_rune(player, payload, timestamp):
    data = _catalog()
    if not _available(player, data):
        return {"result": 1, "error": "Recalibration Matrix is locked"}
    season_id, stage_id = payload.get("seasonId"), payload.get("stageId")
    selection = payload.get("runes")
    stage = _stage(data, season_id, stage_id, timestamp)
    score = _score(stage, selection) if stage is not None else None
    if score is None:
        return {"result": 1, "error": "Invalid Matrix stage or modifiers"}
    refresh_opening_recal_rune(player, timestamp)
    battle_id = str(uuid4())
    player.extra_save.save_obj[MATRIX_ATTEMPT] = {
        "battleId": battle_id, "seasonId": season_id, "stageId": stage_id,
        "levelId": stage["levelId"], "runes": selection, "score": score,
    }
    return {"result": 0, "battleId": battle_id}


def _battle_result(player, payload):
    try:
        if "battleLog" in payload:
            with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
                report = json.loads(archive.read(archive.infolist()[0]))
            metadata = report["journal"]["metadata"]
            if type(metadata["gameResult"]) is not int or metadata["gameResult"] not in (0, 1, 2):
                return None
            won = metadata["gameResult"] == 1
            hp = metadata.get("remainingLifePoint", 0)
        else:
            report = metadata = decode_battle_log(player, payload["data"])
            if type(metadata["completeState"]) is not int or metadata["completeState"] not in (FAILED, PASSED, COMPLETE):
                return None
            won = metadata["completeState"] in (PASSED, COMPLETE)
            hp = metadata.get("leftHp", 0)
        digest = sha256(json.dumps(report, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return metadata, won, max(0, hp) if type(hp) is int else 0, digest
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


def _grant_medal(player, medal_id, timestamp):
    if medal_id and medal_id not in player["medal"]["medals"]:
        player["medal"]["medals"][medal_id] = {"id": medal_id, "val": [], "fts": timestamp, "rts": timestamp}


def settle_opening_recal_rune(player, payload, timestamp):
    result = _battle_result(player, payload)
    if result is None:
        return {"result": 1, "error": "Invalid Matrix battle result"}
    metadata, won, hp, digest = result
    extra = player.extra_save.save_obj
    prior = extra.get(MATRIX_RECEIPT)
    if prior and prior["digest"] == digest:
        return prior["response"].copy()
    attempt = extra.get(MATRIX_ATTEMPT)
    if not attempt or (
        metadata.get("battleId") and metadata["battleId"] != attempt["battleId"]
    ) or (
        metadata.get("stageId") and metadata["stageId"] not in (attempt["stageId"], attempt["levelId"])
    ):
        return {"result": 1, "error": "Matrix battle does not match the active attempt"}
    season_id, stage_id = attempt["seasonId"], attempt["stageId"]
    data = _catalog()
    stage = _stage(data, season_id, stage_id, timestamp)
    if stage is None:
        return {"result": 1, "error": "The Matrix batch is unavailable"}
    stages = player["recalRune"]["seasons"][season_id]["stage"]
    record = stages[stage_id]
    score = attempt["score"] if won else 0
    new_record = won and (record["state"] == 0 or record["record"] < score)
    if new_record:
        stages[stage_id] = {"state": 1, "record": score, "runes": attempt["runes"]}
    if won:
        for field in ("junior", "senior"):
            if score >= stage[f"{field}MedalScore"]:
                _grant_medal(player, stage[f"{field}MedalId"], timestamp)
        season = data["seasons"][season_id]
        if all(stages[key]["record"] >= config["seniorMedalScore"] for key, config in season["stages"]):
            _grant_medal(player, season["mainMedalId"], timestamp)
    response = {
        "result": 0, "seasonId": season_id, "stageId": stage_id, "state": int(won),
        "score": score, "newRecord": new_record, "runes": attempt["runes"], "hp": hp, "ts": timestamp,
    }
    extra[MATRIX_RECEIPT] = {"digest": digest, "response": response.copy()}
    del extra[MATRIX_ATTEMPT]
    return response


def completed_stages(stages, season, field):
    """How many stages of a batch reach the score of its junior or senior medal."""
    return sum(
        stages[stage_id]["state"] == 1 and stages[stage_id]["record"] >= stage[f"{field}MedalScore"]
        for stage_id, stage in season["stages"]
    )


def claim_opening_recal_rune(player, payload, timestamp):
    data = _catalog()
    season_id, reward_type = payload.get("seasonId"), payload.get("rewardType")
    seasons = data["seasons"]
    if (
        not _available(player, data) or not isinstance(season_id, str) or season_id not in seasons
        or type(reward_type) not in (str, int) or reward_type not in REWARD_FIELDS
    ):
        return {"items": []}
    season = seasons[season_id]
    if timestamp < season["startTs"]:
        return {"items": []}
    refresh_opening_recal_rune(player, timestamp)
    progress = player["recalRune"]["seasons"][season_id]
    field = REWARD_FIELDS[reward_type]
    if progress["reward"][field]:
        return {"items": []}
    if completed_stages(progress["stage"], season, field) < data["constData"][f"{field}RewardMedalCount"]:
        return {"items": []}
    items = []
    grant_mission_reward(player, season[f"{field}Reward"].copy(), items)
    progress["reward"][field] = 1
    return {"items": items}
