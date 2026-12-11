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

from ..const.filepath import CONFIG_JSON, OPENING_SAV_DIRPATH
from .const_json_loader import const_json_loader
from .faketime import faketime
from .helper import decode_battle_log
from .opening_save import get_opening_profile_lock, iter_opening_profiles
from .resource_inputs import run_file_operation
from .windows_sharing import retry_windows_sharing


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
ZERO_BATTLE_ID = "00000000-0000-0000-0000-000000000000"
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
    from .player_data import DeltaJson, OverlayJson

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
        from .opening_roguelike import RUN_PROGRESS

        progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return len(progress.get("acceptedBattleReports", []))
    if route == MATRIX_FINISH:
        from .opening_recal_rune import MATRIX_RECEIPT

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
    return body, len(encoded)


def _capture_start(battle, path, body, response, outcome):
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
    return {
        "route": start_route, "recordedAt": start["recordedAt"], "request": start["request"],
        "matchedBy": matched_by,
    }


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
            if key in target and target[key] is not None:
                target[key] = _omission(len(orjson.dumps(target[key])))
                record["omitted"].append(".".join(path))
                encoded = orjson.dumps(record)
    return encoded


def _record(battle, response, error, settled):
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
        _capture_start(battle, pending, body, response_body, outcome)
        return

    finish, decoded, decode_error = _finish_payload(battle, body, body_error)
    decoded = decoded or {}
    outer = body or {}
    stage_id = _text(decoded.get("stageId")) or _text(outer.get("stageId"))
    if battle.route == MATRIX_FINISH and outcome == "ok":
        stage_id = _text(response_body.get("stageId")) or stage_id
    battle_id = _text(decoded.get("battleId")) or _text(outer.get("battleId"))
    complete_state = decoded.get("completeState")
    start = _matched_start(pending, battle_id, stage_id, outcome, battle.finish_route, settled)
    files = _files(archive)
    report_id = files[0][0] + 1 if files else 1
    report = {
        "schema": 1, "id": report_id, "recordedAt": battle.recorded_at, "gameTime": battle.game_time,
        "route": battle.route, "stageId": stage_id, "battleId": battle_id,
        "completeState": complete_state if type(complete_state) is int else None,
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
        await run_file_operation(_record, battle, response, failure, settled)
    except Exception as failure:
        logger.warning("Could not archive %s for %s: %s", battle.route, battle.profile, type(failure).__name__)


def _summary(report_id, report, size):
    row = {
        "id": report_id, "bytes": size, "route": _text(report.get("route")) or "",
        "stageId": _text(report.get("stageId")), "battleId": _text(report.get("battleId")),
    }
    for field, default in (("recordedAt", 0), ("gameTime", 0), ("completeState", None)):
        value = report.get(field)
        row[field] = value if type(value) is int else default
    result = report.get("outcome")
    row["outcome"] = result if result in ("ok", "rejected", "error") else "other"
    return row


def _read_report(path):
    report, size = _read(path)
    omitted = report.get("omitted")
    if type(report.get("schema")) is not int or report["schema"] != 1 or not isinstance(omitted, list):
        raise UnreadableReport(path)
    return report, size


def _check_display_fields(path, report):
    """Reject a stored report whose scalar fields have types the admin page cannot render."""
    nullable_text = (str, type(None))
    if not isinstance(report.get("route"), str):
        raise UnreadableReport(path)
    for field in ("stageId", "battleId", "decodeError"):
        if not isinstance(report.get(field), nullable_text):
            raise UnreadableReport(path)
    for field in ("recordedAt", "gameTime"):
        if type(report.get(field, 0)) is not int:
            raise UnreadableReport(path)
    if type(report.get("completeState")) not in (int, type(None)):
        raise UnreadableReport(path)
    error = report.get("error")
    if error is not None and not (
        isinstance(error, dict) and isinstance(error.get("type"), str) and isinstance(error.get("message"), str)
    ):
        raise UnreadableReport(path)


def _list(profile, route, stage, outcome, before, limit):
    if not profile.is_file():
        raise FileNotFoundError(profile)
    reports, unreadable = [], 0
    for report_id, path in _files(profile.parent / REPORT_DIR):
        if before is not None and report_id >= before:
            continue
        if limit is not None and len(reports) >= limit:
            break
        try:
            report, size = _read_report(path)
        except FileNotFoundError:
            continue
        except (OSError, UnreadableReport):
            unreadable += 1
            continue
        row = _summary(report_id, report, size)
        if route and row["route"] != route:
            continue
        if stage and stage not in (row["stageId"] or ""):
            continue
        if outcome and row["outcome"] != outcome:
            continue
        reports.append(row)
    return reports, unreadable


async def list_reports(profile, *, route=None, stage=None, outcome=None, before=None, limit=DEFAULT_LIMIT):
    # Rotation only unlinks whole files, so reading needs no save lock.
    return await run_file_operation(_list, profile, route, stage, outcome, before, limit)


async def list_recent_reports(*, route=None, stage=None, outcome=None, limit=20):
    from .admin_players import is_openable_id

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


def _get(profile, report_id):
    if not profile.is_file():
        raise FileNotFoundError(profile)
    directory = profile.parent / REPORT_DIR
    if report_id > 0:
        for found, path in _files(directory):
            if found == report_id:
                try:
                    report, size = _read_report(path)
                except OSError as error:
                    raise UnreadableReport(path) from error
                _check_display_fields(path, report)
                return dict(report, id=report_id, bytes=size)
    raise ReportNotFound(report_id)


async def get_report(profile, report_id):
    async with get_opening_profile_lock(profile):
        return await run_file_operation(_get, profile, report_id)
