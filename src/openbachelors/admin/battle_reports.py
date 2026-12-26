from base64 import b64decode
from io import BytesIO
import logging
import os
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from hashlib import blake2s
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as CompressionError

import orjson
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.filepath import (
    ACTIVITY_TABLE,
    CLIMB_TOWER_TABLE,
    CONFIG_JSON,
    CRISIS_V2_DATA_DIRPATH,
    CRISIS_V2_TABLE,
    HANDBOOK_INFO_TABLE,
    OPENING_SAV_DIRPATH,
    RES_EXCEL_DIRPATH,
    RETRO_TABLE,
    ROGUELIKE_TOPIC_TABLE,
    SANDBOX_PERM_TABLE,
    STAGE_TABLE,
    STORY_REVIEW_META_TABLE,
)
from ..modes.sandbox_perm import TOPICS
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import decode_battle_log
from ..util.profile_store import get_opening_profile_lock, iter_opening_profiles
from ..resource.inputs import run_file_operation
from ..util.windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)
REPORT_DIR = "battle_reports"
DEFAULT_LIMIT = 100
MAX_LIMIT = 1000
MAX_REPORT_BYTES = 256 * 1024
REPORT_NAME = re.compile(r"([0-9]+)\.json")
ROGUE_STARTS = {"/rlv2/moveAndBattleStart", "/rlv2/gridZone/moveAndBattleStart"}
STARTS_WITHOUT_ID = {"/activity/enemyDuel/multiBattleStart", "/activity/multiplayerV3/battleStart"}
ZIP_FINISH_ROUTES = {"/rlv2/battleFinish", "/recalRune/battleFinish"}
ROGUE_FINISH = "/rlv2/battleFinish"
MATRIX_FINISH = "/recalRune/battleFinish"
CRISIS_V2_FINISH = "/crisisV2/battleFinish"
ROGUELIKE_TABLE = RES_EXCEL_DIRPATH + "roguelike_table.json"
_STAGE_INDEX_SOURCES = (
    STAGE_TABLE,
    RETRO_TABLE,
    ROGUELIKE_TOPIC_TABLE,
    ROGUELIKE_TABLE,
    CLIMB_TOWER_TABLE,
    SANDBOX_PERM_TABLE,
    HANDBOOK_INFO_TABLE,
    CRISIS_V2_TABLE,
    ACTIVITY_TABLE,
    STORY_REVIEW_META_TABLE,
)
_stage_index_cache = (None, None, frozenset())
ZERO_BATTLE_ID = "00000000-0000-0000-0000-000000000000"
BATTLE_RESULTS = frozenset(("fail", "2star", "3star", "4star", "win"))
Outcome = Literal["ok", "rejected", "error", "other"]


class ReportNotFound(Exception):
    pass


class UnreadableReport(Exception):
    pass


@dataclass(frozen=True)
class BattleRequest:
    request: Request
    profile: Path
    route: str
    finish_route: str
    limit: int
    recorded_at: int
    game_time: int
    decode_key: dict
    settlement_before: object


@lru_cache(maxsize=1)
def report_limit():
    config = const_json_loader[CONFIG_JSON]
    limit = config["battle_report_limit"] if "battle_report_limit" in config else DEFAULT_LIMIT
    if type(limit) is int and 0 <= limit <= MAX_LIMIT:
        return limit
    logger.warning("Invalid battle_report_limit; using %d", DEFAULT_LIMIT)
    return DEFAULT_LIMIT


def finish_route_for(route):
    lower = route.lower()
    if lower.endswith("battlefinish"):
        return route
    if route in ROGUE_STARTS:
        return ROGUE_FINISH
    if lower.endswith("battlestart"):
        return route[:-len("Start")] + "Finish"
    return None


def _decode_status(player_data):
    from ..util.player_data import DeltaJson, OverlayJson

    def detached(overlay, base):
        source = overlay.delta_json
        # Reading a nested object can create empty entries in the overlay's root maps.
        return OverlayJson(base, DeltaJson(source.modified_dict.copy(), source.deleted_dict.copy()))

    saved = player_data.json_with_delta
    overlay = detached(player_data, detached(saved, saved.const_json_like))
    try:
        return overlay["pushFlags"]["status"]
    except (KeyError, TypeError):
        return None


def _settlement_marker(route, player_data):
    if route == ROGUE_FINISH:
        from ..modes.rlv2.game import RUN_PROGRESS

        progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return len(progress.get("acceptedBattleReports", []))
    if route == MATRIX_FINISH:
        from ..recal_rune.battle import MATRIX_RECEIPT

        return player_data.extra_save.save_obj.get(MATRIX_RECEIPT, {}).get("digest")
    return None


def prepare(request, player_data):
    if request is None or not player_data.is_opening or request.method != "POST":
        return None
    route = getattr(request.scope.get("route"), "path", "")
    finish_route = finish_route_for(route)
    if finish_route is None:
        return None
    try:
        limit = report_limit()
        if limit == 0:
            return None
        status = _decode_status(player_data) if route == finish_route else None
        return BattleRequest(
            request, player_data.opening_profile_path, route, finish_route, limit,
            int(time.time()), int(faketime()), {"pushFlags": {"status": status}},
            _settlement_marker(route, player_data),
        )
    except Exception as error:
        logger.warning("Could not prepare battle report for %s: %s", route, type(error).__name__)
        return None


def _text(value):
    return value[:128] if isinstance(value, str) and value else None


def _clean_text(value):
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    return trimmed[:128] if trimmed else None


def _is_omitted(value):
    return isinstance(value, dict) and value.get("omitted") is True


def _dict(mapping, key):
    value = mapping.get(key) if isinstance(mapping, dict) else None
    return value if isinstance(value, dict) else {}


def _load_table(path):
    if path not in const_json_loader:
        return None
    table = const_json_loader[path]
    try:
        if hasattr(table, "loaded") and not table.loaded:
            table.load_json_obj()
        raw = table if isinstance(table, dict) else getattr(table, "json_obj", None)
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _variant_tag(entry, *, roguelike=False):
    if roguelike:
        return "（紧急）" if entry.get("isElite") == 1 else ""
    difficulty = entry.get("difficulty")
    if difficulty == "FOUR_STAR":
        return "（突袭）"
    if difficulty == "SIX_STAR":
        return "（险境）"
    diff_group = entry.get("diffGroup")
    if diff_group == "TOUGH":
        return "（磨难）"
    if diff_group == "EASY":
        return "（剧情）"
    return ""


def _register_stage(index, stage_id, raw_code, raw_name, entry, *, roguelike=False):
    stage_id = _text(stage_id)
    if stage_id is None or stage_id in index or not isinstance(entry, dict):
        return
    code = _clean_text(raw_code)
    if code == stage_id:
        code = None
    name = raw_name.strip() if isinstance(raw_name, str) else ""
    if name:
        tag = _variant_tag(entry, roguelike=roguelike)
        name = name[: 128 - len(tag)] + tag if tag else name[:128]
    else:
        name = None
    if code is not None or name is not None:
        index[stage_id] = (code, name)


def _crisis_v2_files():
    return tuple(sorted(
        path for path in const_json_loader.const_json_dict
        if path.startswith(CRISIS_V2_DATA_DIRPATH) and path.endswith(".json")
        and "/" not in path[len(CRISIS_V2_DATA_DIRPATH):]
    ))


def _stage_catalog():
    global _stage_index_cache
    crisis_files = _crisis_v2_files()
    entries = tuple(
        (path, const_json_loader.const_json_dict.get(path))
        for path in _STAGE_INDEX_SOURCES + crisis_files
    )
    cached_entries, cached_index, cached_four_star = _stage_index_cache
    if (
        cached_entries is not None
        and len(cached_entries) == len(entries)
        and all(
            old_path == new_path and old_entry is new_entry
            for (old_path, old_entry), (new_path, new_entry) in zip(cached_entries, entries)
        )
    ):
        return cached_index, cached_four_star

    index = {}
    four_star = set()
    for path, field in ((STAGE_TABLE, "stages"), (RETRO_TABLE, "stageList")):
        for stage_id, entry in _dict(_load_table(path), field).items():
            if isinstance(entry, dict):
                key = _text(entry.get("stageId") or stage_id)
                _register_stage(index, key, entry.get("code"), entry.get("name"), entry)
                if key is not None and entry.get("difficulty") == "FOUR_STAR":
                    four_star.add(key)

    for detail in _dict(_load_table(ROGUELIKE_TOPIC_TABLE), "details").values():
        for stage_id, entry in _dict(detail, "stages").items():
            if isinstance(entry, dict):
                _register_stage(
                    index, entry.get("id") or stage_id, entry.get("code"), entry.get("name"), entry, roguelike=True,
                )
    for stage_id, entry in _dict(_load_table(ROGUELIKE_TABLE), "stages").items():
        if isinstance(entry, dict):
            _register_stage(
                index, entry.get("id") or stage_id, entry.get("code"), entry.get("name"), entry, roguelike=True,
            )

    for stage_id, entry in _dict(_load_table(CLIMB_TOWER_TABLE), "levels").items():
        if isinstance(entry, dict):
            _register_stage(index, entry.get("id") or stage_id, entry.get("code"), entry.get("name"), entry)

    sandbox_detail = _dict(_load_table(SANDBOX_PERM_TABLE), "detail")
    for group in (topic.template for topic in TOPICS):
        for topic in _dict(sandbox_detail, group).values():
            for stage_id, entry in _dict(topic, "stageData").items():
                if isinstance(entry, dict):
                    _register_stage(
                        index, entry.get("stageId") or stage_id, entry.get("code"), entry.get("name"), entry,
                    )

    for entry in _dict(_load_table(HANDBOOK_INFO_TABLE), "handbookStageData").values():
        if isinstance(entry, dict):
            _register_stage(index, entry.get("stageId"), entry.get("code"), entry.get("name"), entry)

    recal_seasons = _dict(_dict(_load_table(CRISIS_V2_TABLE), "recalRuneData"), "seasons")
    for season in recal_seasons.values():
        for stage_id, entry in _dict(season, "stages").items():
            if isinstance(entry, dict):
                for key in (entry.get("stageId") or stage_id, entry.get("levelId")):
                    _register_stage(index, key, entry.get("levelCode"), entry.get("levelName"), entry)

    for path in crisis_files:
        for map_id, entry in _dict(_load_table(path), "mapStageDataMap").items():
            if isinstance(entry, dict):
                for key in (entry.get("stageId"), entry.get("mapId") or map_id):
                    _register_stage(index, key, entry.get("code"), entry.get("name"), entry)

    activity_table = _load_table(ACTIVITY_TABLE)
    for stage_id, entry in _dict(_dict(activity_table, "actFunData"), "stages").items():
        if isinstance(entry, dict):
            _register_stage(index, entry.get("stageId") or stage_id, entry.get("code"), entry.get("name"), entry)
    activities = _dict(activity_table, "activity")
    for activity in _dict(activities, "TYPE_ACT42D0").values():
        for table_key in ("stageInfoData", "challengeInfoData"):
            for stage_id, entry in _dict(activity, table_key).items():
                if isinstance(entry, dict):
                    _register_stage(
                        index, entry.get("stageId") or stage_id, entry.get("code"), entry.get("name"), entry,
                    )
    for activity in _dict(activities, "TYPE_ACT46SIDE").values():
        for stage_id, entry in _dict(activity, "monopolyStageDataMap").items():
            if isinstance(entry, dict):
                _register_stage(
                    index, entry.get("stageId") or stage_id, entry.get("code"),
                    entry.get("stageName") or entry.get("name"), entry,
                )

    training_camp = _dict(_load_table(STORY_REVIEW_META_TABLE), "trainingCampData")
    for stage_id, entry in _dict(training_camp, "stageData").items():
        if isinstance(entry, dict):
            _register_stage(index, entry.get("stageId") or stage_id, entry.get("code"), entry.get("name"), entry)

    four_star_frozen = frozenset(four_star)
    _stage_index_cache = (entries, index, four_star_frozen)
    return index, four_star_frozen


def _stage_index():
    return _stage_catalog()[0]


def _is_four_star_stage(stage_id):
    return isinstance(stage_id, str) and stage_id in _stage_catalog()[1]


def _stage_meta(stage_id):
    if not isinstance(stage_id, str) or not stage_id:
        return None, None
    return _stage_index().get(stage_id, (None, None))


def _display_battle_result(stage_id, value):
    if not isinstance(value, str) or value not in BATTLE_RESULTS:
        return None
    if value == "3star" and _is_four_star_stage(stage_id):
        return "4star"
    return value


def _battle_result(route, complete_state, decoded, outer, stage_id=None):
    state = complete_state if type(complete_state) is int else None
    decoded = decoded if isinstance(decoded, dict) else {}
    outer = outer if isinstance(outer, dict) else {}
    if route in ZIP_FINISH_ROUTES:
        game_result = decoded.get("gameResult")
        if type(game_result) is int:
            if game_result == 1:
                return "win"
            if game_result in (0, 2):
                return "fail"
            return None
        if state == 1:
            return "fail"
        if state in (2, 3):
            return "win"
        return None
    if isinstance(route, str) and route.startswith("/sandboxPerm/"):
        v3_data = outer.get("sandboxV3Data")
        if (
            decoded.get("giveUp") == 1
            or outer.get("giveUp") == 1
            or (isinstance(v3_data, dict) and v3_data.get("giveUp") == 1)
        ):
            return "fail"
        if state == 1:
            return "fail"
        if state in (2, 3):
            return "win"
        return None
    if state == 1:
        return "fail"
    if state == 2:
        return "2star"
    if state == 3:
        return "4star" if _is_four_star_stage(stage_id) else "3star"
    return None


def _omission(size):
    return {"omitted": True, "bytes": size}


def _request_payload(battle):
    # A handler may intentionally return before reading its request stream.
    raw = getattr(battle.request, "_body", None)
    if raw is None:
        return None, "body unavailable"
    if len(raw) > MAX_REPORT_BYTES:
        return _omission(len(raw)), "body exceeds report limit"
    try:
        body = orjson.loads(raw)
    except orjson.JSONDecodeError:
        body = None
    if not isinstance(body, dict):
        return {"text": raw.decode("utf-8", errors="replace")}, "body is not a JSON object"
    return body, None


def _finish_payload(battle, body, error):
    if error:
        return body, None, error
    if battle.route in ZIP_FINISH_ROUTES and "battleLog" in body:
        try:
            with ZipFile(BytesIO(b64decode(body["battleLog"]))) as archive:
                entry = archive.infolist()[0]
                if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                    return body, None, "unsupported battleLog compression"
                if entry.file_size > MAX_REPORT_BYTES:
                    return dict(body, battleLog=_omission(entry.file_size)), None, "battleLog exceeds report limit"
                with archive.open(entry) as stream:
                    raw = stream.read(MAX_REPORT_BYTES + 1)
                if len(raw) > MAX_REPORT_BYTES:
                    return dict(body, battleLog=_omission(len(raw))), None, "battleLog exceeds report limit"
                journal = orjson.loads(raw)
            metadata = journal["journal"]["metadata"]
            if not isinstance(metadata, dict):
                return body, None, "invalid battleLog metadata"
        except (BadZipFile, CompressionError, EOFError, IndexError, KeyError, RuntimeError, TypeError, ValueError) as error:
            return body, None, type(error).__name__
        return dict(body, battleLog=journal), metadata, None
    data = body.get("data")
    if not isinstance(data, str):
        return body, None, "missing or invalid data"
    if battle.decode_key["pushFlags"]["status"] is None:
        return body, None, "missing pushFlags.status"
    try:
        decoded = decode_battle_log(battle.decode_key, data)
        if not isinstance(decoded, dict):
            return body, None, "decoded data is not a JSON object"
        orjson.dumps(decoded)
    except (RecursionError, TypeError, ValueError) as error:
        return body, None, type(error).__name__
    return dict(body, data=decoded), decoded, None


def _outcome(body, status=200):
    if status >= 400:
        return "rejected"
    if isinstance(body, dict):
        result = body.get("result")
        return "rejected" if "errorCode" in body or (type(result) is int and result != 0) else "ok"
    return "other"


def _response_payload(response):
    if isinstance(response, dict):
        return response, response, _outcome(response)
    status = getattr(response, "status_code", 200)
    payload = {"type": type(response).__name__, "status": status}
    body = None
    if isinstance(response, JSONResponse):
        body = orjson.loads(response.body)
        payload["body"] = body
    return payload, body, _outcome(body, status)


def _pending_file(directory, finish_route):
    key = blake2s(finish_route.lower().encode(), digest_size=8).hexdigest()
    return directory / f".start-{key}.json"


def _write(path, data):
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".report-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        retry_windows_sharing(os.replace, temporary, path)
    finally:
        if temporary is not None:
            _unlink(temporary)


def _unlink(path):
    try:
        retry_windows_sharing(os.unlink, path)
    except FileNotFoundError:
        pass
    except OSError as error:
        logger.warning("Could not remove battle archive file %s: %s", path, type(error).__name__)


def _read(path):
    with path.open("rb") as stream:
        encoded = stream.read(MAX_REPORT_BYTES + 1)
    if len(encoded) > MAX_REPORT_BYTES:
        raise UnreadableReport(path)
    try:
        body = orjson.loads(encoded)
    except orjson.JSONDecodeError:
        raise UnreadableReport(path) from None
    if not isinstance(body, dict):
        raise UnreadableReport(path)
    return body, encoded


def _tower_cards(player_data):
    """Tower instance numbers belong to the current deck and are reused on the next run."""
    identities = {}
    for key, card in player_data["tower"]["current"]["cards"]:
        identity = {"charId": card["charId"]}
        if "currentTmpl" in card and card["currentTmpl"] and card["currentTmpl"] != card["charId"]:
            identity["formId"] = card["currentTmpl"]
        identities[key] = identity
    return identities


def _capture_start(battle, path, body, response, outcome, tower_cards):
    if outcome != "ok" or not isinstance(response, dict) or body is None:
        return
    battle_id = _text(response.get("battleId"))
    if battle_id is None and not (battle.route in STARTS_WITHOUT_ID and response.get("result") == 0):
        return
    record = {
        "route": battle.route,
        "recordedAt": battle.recorded_at,
        "battleId": battle_id,
        "stageId": _text(body.get("stageId")),
        "request": body,
    }
    if tower_cards:
        slots = _dict(body, "squad").get("slots") or []
        used = {str(slot["charInstId"]) for slot in slots if isinstance(slot, dict) and "charInstId" in slot}
        record["towerCards"] = {key: identity for key, identity in tower_cards.items() if key in used}
    encoded = orjson.dumps(record)
    if len(encoded) > MAX_REPORT_BYTES:
        record["request"] = _omission(len(orjson.dumps(body)))
        encoded = orjson.dumps(record)
    path.parent.mkdir(exist_ok=True)
    _write(path, encoded)


def _matched_start(path, battle_id, stage_id, outcome, finish_route, settled):
    try:
        start, _ = _read(path)
    except FileNotFoundError:
        return None
    except (OSError, UnreadableReport) as error:
        logger.warning("Could not read pending battle start %s: %s", path, type(error).__name__)
        return None
    start_stage = _text(start.get("stageId"))
    if stage_id is not None and start_stage is not None and stage_id != start_stage:
        return None
    start_id = _text(start.get("battleId"))
    start_route = start.get("route")
    if not isinstance(start_route, str) or type(start.get("recordedAt")) is not int or "request" not in start:
        logger.warning("Invalid pending battle start %s", path)
        return None
    matched_by = "route"
    if start_id is None:
        if outcome != "ok" or start_route not in STARTS_WITHOUT_ID:
            return None
    elif start_id == ZERO_BATTLE_ID:
        if outcome != "ok" or (finish_route == ROGUE_FINISH and not settled):
            return None
        if battle_id is not None and battle_id != start_id:
            return None
        if battle_id is None and not (
            stage_id and (stage_id == start_stage or finish_route == ROGUE_FINISH)
        ):
            return None
    elif battle_id == start_id:
        matched_by = "battleId"
    elif not (
        battle_id is None and finish_route == MATRIX_FINISH and settled and outcome == "ok"
        and stage_id and stage_id == start_stage
    ):
        return None
    matched = {
        "route": start_route, "recordedAt": start["recordedAt"], "request": start["request"],
        "matchedBy": matched_by,
    }
    if "towerCards" in start:
        matched["towerCards"] = start["towerCards"]
    return matched


def _files(directory):
    try:
        files = directory.iterdir()
        return sorted(
            ((int(match[1]), path) for path in files
             if (match := REPORT_NAME.fullmatch(path.name)) and int(match[1]) > 0),
            reverse=True,
        )
    except FileNotFoundError:
        return []


def _bounded_report(record):
    paths = (
        ("response", "playerDataDelta"),
        ("response", "body", "playerDataDelta"),
        ("request", "data", "battleData"),
        ("request", "battleLog"),
        ("start", "request"),
        ("request",),
        ("response",),
    )
    encoded = orjson.dumps(record)
    for path in paths:
        if len(encoded) <= MAX_REPORT_BYTES:
            break
        target = record
        for component in path[:-1]:
            child = target.get(component)
            if not isinstance(child, dict):
                break
            target[component] = child.copy()
            target = target[component]
        else:
            key = path[-1]
            if key in target and target[key] is not None and not _is_omitted(target[key]):
                target[key] = _omission(len(orjson.dumps(target[key])))
                record["omitted"].append(".".join(path))
                encoded = orjson.dumps(record)
    return encoded


def _record(battle, response, error, settled, tower_cards):
    if not battle.profile.is_file():
        return
    body, body_error = _request_payload(battle)
    archive = battle.profile.parent / REPORT_DIR
    pending = _pending_file(archive, battle.finish_route)
    if error is None:
        payload, response_body, outcome = _response_payload(response)
    else:
        payload, response_body, outcome = None, None, "error"
    if battle.route != battle.finish_route:
        _capture_start(battle, pending, body, response_body, outcome, tower_cards)
        return

    finish, decoded, decode_error = _finish_payload(battle, body, body_error)
    decoded = decoded or {}
    outer = body or {}
    stage_id = _text(decoded.get("stageId")) or _text(outer.get("stageId")) or _text(outer.get("mapId"))
    if battle.route == MATRIX_FINISH and outcome == "ok" and isinstance(response_body, dict):
        stage_id = _text(response_body.get("stageId")) or stage_id
    if battle.route == CRISIS_V2_FINISH and outcome == "ok" and isinstance(response_body, dict):
        stage_id = stage_id or _text(response_body.get("mapId"))
    battle_id = _text(decoded.get("battleId")) or _text(outer.get("battleId"))
    complete_state = decoded.get("completeState")
    complete_state = complete_state if type(complete_state) is int else None
    start = _matched_start(pending, battle_id, stage_id, outcome, battle.finish_route, settled)
    if stage_id is None and isinstance(start, dict) and isinstance(start.get("request"), dict):
        stage_id = _text(start["request"].get("stageId")) or _text(start["request"].get("mapId"))
    stage_code, stage_name = _stage_meta(stage_id)
    battle_result = _battle_result(battle.route, complete_state, decoded, outer, stage_id)
    files = _files(archive)
    report_id = files[0][0] + 1 if files else 1
    report = {
        "schema": 1, "id": report_id, "recordedAt": battle.recorded_at, "gameTime": battle.game_time,
        "route": battle.route, "stageId": stage_id, "stageCode": stage_code, "stageName": stage_name,
        "battleId": battle_id, "completeState": complete_state, "battleResult": battle_result,
        "outcome": outcome, "start": start, "request": finish, "decodeError": decode_error,
        "response": payload, "error": error,
        "omitted": [],
    }
    if body_error == "body exceeds report limit":
        report["omitted"].append("request")
    if decode_error == "battleLog exceeds report limit":
        report["omitted"].append("request.battleLog")
    if start is not None and isinstance(start["request"], dict) and start["request"].get("omitted") is True:
        report["omitted"].append("start.request")
    archive.mkdir(exist_ok=True)
    _write(archive / f"{report_id:08d}.json", _bounded_report(report))
    if start is not None and outcome == "ok":
        _unlink(pending)
    for _, old in files[battle.limit - 1:]:
        _unlink(old)


async def record(battle, player_data, response=None, error=None):
    if battle is None or (error is not None and battle.route != battle.finish_route):
        return
    try:
        failure = {"type": type(error).__name__, "message": str(error)[:2000]} if error is not None else None
        settled = _settlement_marker(battle.route, player_data) != battle.settlement_before
        cards = _tower_cards(player_data) if battle.route == "/tower/battleStart" else None
        await run_file_operation(_record, battle, response, failure, settled, cards)
    except Exception as failure:
        logger.warning("Could not archive %s for %s: %s", battle.route, battle.profile, type(failure).__name__)


def _summary(report_id, report, size):
    stage_id = _text(report.get("stageId"))
    stage_code = _clean_text(report.get("stageCode"))
    if stage_code == stage_id:
        stage_code = None
    battle_result = report.get("battleResult")
    row = {
        "id": report_id, "bytes": size, "route": _text(report.get("route")) or "",
        "stageId": stage_id, "stageCode": stage_code, "stageName": _clean_text(report.get("stageName")),
        "battleId": _text(report.get("battleId")),
        "battleResult": _display_battle_result(stage_id, battle_result),
    }
    for field, default in (("recordedAt", 0), ("gameTime", 0), ("completeState", None)):
        value = report.get(field)
        row[field] = value if type(value) is int else default
    result = report.get("outcome")
    row["outcome"] = result if result in ("ok", "rejected", "error") else "other"
    return row


def _read_report(path):
    report, encoded = _read(path)
    omitted = report.get("omitted")
    if type(report.get("schema")) is not int or report["schema"] != 1 or not isinstance(omitted, list):
        raise UnreadableReport(path)
    return report, encoded


def _check_display_fields(path, report):
    """Reject a stored report whose scalar fields have types the admin page cannot render."""
    nullable_text = (str, type(None))
    if not isinstance(report.get("route"), str):
        raise UnreadableReport(path)
    for field in ("stageId", "stageCode", "stageName", "battleId", "decodeError"):
        if not isinstance(report.get(field), nullable_text):
            raise UnreadableReport(path)
    for field in ("recordedAt", "gameTime"):
        if type(report.get(field, 0)) is not int:
            raise UnreadableReport(path)
    if type(report.get("completeState")) not in (int, type(None)):
        raise UnreadableReport(path)
    battle_result = report.get("battleResult")
    if battle_result is not None and (not isinstance(battle_result, str) or battle_result not in BATTLE_RESULTS):
        raise UnreadableReport(path)
    error = report.get("error")
    if error is not None and not (
        isinstance(error, dict) and isinstance(error.get("type"), str) and isinstance(error.get("message"), str)
    ):
        raise UnreadableReport(path)


def _list(profile, route, stage, outcome, before, limit):
    if not profile.is_file():
        raise FileNotFoundError(profile)
    stage_query = stage.casefold() if stage else None
    reports, unreadable = [], 0
    for report_id, path in _files(profile.parent / REPORT_DIR):
        if before is not None and report_id >= before:
            continue
        if limit is not None and len(reports) >= limit:
            break
        try:
            report, encoded = _read_report(path)
        except FileNotFoundError:
            continue
        except (OSError, UnreadableReport):
            unreadable += 1
            continue
        row = _summary(report_id, report, len(encoded))
        if route and row["route"] != route:
            continue
        if stage_query and not any(
            stage_query in value.casefold()
            for value in (row["stageId"], row["stageCode"], row["stageName"])
            if value
        ):
            continue
        if outcome and row["outcome"] != outcome:
            continue
        reports.append(row)
    return reports, unreadable


async def list_reports(profile, *, route=None, stage=None, outcome=None, before=None, limit=DEFAULT_LIMIT):
    # Rotation only unlinks whole files, so reading needs no save lock.
    return await run_file_operation(_list, profile, route, stage, outcome, before, limit)


async def list_recent_reports(*, route=None, stage=None, outcome=None, limit=20):
    from .players import is_openable_id

    rows, unreadable = [], 0
    for player_id, profile in await run_file_operation(iter_opening_profiles, OPENING_SAV_DIRPATH):
        if not is_openable_id(player_id):
            continue
        try:
            reports, count = await list_reports(profile, route=route, stage=stage, outcome=outcome, limit=None)
        except FileNotFoundError:
            continue
        reports.sort(key=lambda report: (-report["recordedAt"], -report["id"]))
        rows.extend(dict(report, playerId=player_id) for report in reports[:limit])
        unreadable += count
    rows.sort(key=lambda report: (-report["recordedAt"], report["playerId"], -report["id"]))
    return {"reports": rows[:limit], "unreadable": unreadable}


def _get(profile, report_id, *, raw=False):
    if not profile.is_file():
        raise FileNotFoundError(profile)
    directory = profile.parent / REPORT_DIR
    if report_id > 0:
        for found, path in _files(directory):
            if found == report_id:
                try:
                    report, encoded = _read_report(path)
                except FileNotFoundError as error:
                    raise ReportNotFound(report_id) from error
                except OSError as error:
                    raise UnreadableReport(path) from error
                _check_display_fields(path, report)
                if raw:
                    return encoded
                result = dict(report, id=report_id, bytes=len(encoded))
                result.setdefault("stageCode", None)
                result.setdefault("stageName", None)
                result["battleResult"] = _display_battle_result(_text(report.get("stageId")), report.get("battleResult"))
                return result
    raise ReportNotFound(report_id)


async def get_report(profile, report_id, *, raw=False):
    async with get_opening_profile_lock(profile):
        return await run_file_operation(_get, profile, report_id, raw=raw)


def _stored_request_parts(route, request):
    if not isinstance(request, dict) or _is_omitted(request):
        return {}, {}
    if route in ZIP_FINISH_ROUTES:
        battle_log = request.get("battleLog")
        if isinstance(battle_log, dict) and not _is_omitted(battle_log):
            journal = battle_log.get("journal")
            metadata = journal.get("metadata") if isinstance(journal, dict) else None
            if isinstance(metadata, dict) and not _is_omitted(metadata):
                return metadata, request
    data = request.get("data")
    if isinstance(data, dict) and not _is_omitted(data):
        return data, request
    return {}, request


def _stored_response_body(response):
    if not isinstance(response, dict) or _is_omitted(response):
        return {}
    body = response.get("body")
    if isinstance(body, dict) and not _is_omitted(body):
        return body
    return response


def migrate_profile_reports(profile_path):
    archive = Path(profile_path).parent / REPORT_DIR
    try:
        files = _files(archive)
    except OSError as error:
        logger.warning("Could not scan battle reports in %s: %s", archive, type(error).__name__)
        return
    for _, path in files:
        try:
            report, _ = _read_report(path)
        except FileNotFoundError:
            continue
        except (OSError, UnreadableReport) as error:
            logger.warning("Skipping unreadable battle report %s: %s", path, type(error).__name__)
            continue
        if "stageCode" in report and "stageName" in report and "battleResult" in report:
            continue
        route = _text(report.get("route")) or ""
        decoded, outer = _stored_request_parts(route, report.get("request"))
        stage_id = _text(report.get("stageId"))
        if stage_id is None:
            stage_id = _text(decoded.get("stageId")) or _text(outer.get("stageId")) or _text(outer.get("mapId"))
        if stage_id is None:
            response_body = _stored_response_body(report.get("response"))
            if route == MATRIX_FINISH:
                stage_id = _text(response_body.get("stageId"))
            elif route == CRISIS_V2_FINISH:
                stage_id = _text(response_body.get("mapId")) or _text(response_body.get("stageId"))
            else:
                stage_id = _text(response_body.get("stageId")) or _text(response_body.get("mapId"))
        if stage_id is None:
            start = report.get("start")
            start_req = start.get("request") if isinstance(start, dict) else None
            if isinstance(start_req, dict) and not _is_omitted(start_req):
                stage_id = _text(start_req.get("stageId")) or _text(start_req.get("mapId"))
        if stage_id is not None:
            report["stageId"] = stage_id
        stage_code, stage_name = _stage_meta(stage_id)
        report["stageCode"] = stage_code
        report["stageName"] = stage_name
        complete_state = report.get("completeState")
        if type(complete_state) is not int:
            decoded_state = decoded.get("completeState")
            if type(decoded_state) is int:
                complete_state = decoded_state
        report["battleResult"] = _battle_result(route, complete_state, decoded, outer, stage_id)
        try:
            _write(path, _bounded_report(report))
        except OSError as error:
            logger.warning("Could not rewrite battle report %s: %s", path, type(error).__name__)
            continue
