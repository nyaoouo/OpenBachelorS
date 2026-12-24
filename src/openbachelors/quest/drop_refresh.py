import asyncio
from datetime import UTC, datetime, timedelta
import json
import logging
from pathlib import Path
from time import time

import httpx

from ..const.filepath import OPENING_STAGE_DROP_CALIBRATION
from ..const.region import GAME_REGION, GameRegion
from ..tool.generate_stage_drop_calibration import SOURCE_FILES, build_penguin_calibration, validate_penguin_rows
from ..util.const_json_loader import const_json_loader
from ..util.resource_inputs import acquisition_lock, run_file_operation
from ..util.resource_publications import json_bytes, write_atomic


CACHE_PATH = Path("admin_data/stage-drop-calibration.json")
DOWNLOAD_TIMEOUT = 30
UTC_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
logger = logging.getLogger(__name__)
_cache = (None, None, None)


class DropRefreshError(ValueError):
    pass


def valid_timestamp(value):
    return type(value) is int and 0 <= value <= 253402300799


def validate_drop_snapshot(record):
    if type(record["schema"]) is not int or record["schema"] != 1 or not valid_timestamp(record["updatedAt"]):
        raise ValueError("Invalid stage drop cache")
    validate_penguin_rows(record["stages"])
    return record


def read_drop_snapshot(path):
    return validate_drop_snapshot(json.loads(path.read_bytes()))


def cached_drop_snapshot(path):
    global _cache
    old_path, old_stamp, previous = _cache
    if path != old_path:
        old_stamp, previous = None, None
    try:
        stat = path.stat()
        stamp = stat.st_ino, stat.st_mtime_ns, stat.st_size
    except FileNotFoundError:
        _cache = path, None, None
        return None
    except OSError as error:
        logger.warning("Could not check Penguin Statistics stage drop cache: %s", error)
        return previous
    if stamp == old_stamp:
        return previous
    try:
        current = read_drop_snapshot(path)
    except OSError as error:
        logger.warning("Could not read Penguin Statistics stage drop cache: %s", error)
        return previous
    except (ValueError, KeyError, TypeError) as error:
        logger.warning("Could not parse Penguin Statistics stage drop cache: %s", error)
        current = None
    _cache = path, stamp, current
    return current


def packaged_drop_timestamp():
    try:
        timestamp = const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["penguin"]["updatedAt"]
    except KeyError:
        return None
    return timestamp if valid_timestamp(timestamp) else None


def current_drop_snapshot(packaged_timestamp):
    if GAME_REGION == GameRegion.GAME_REGION_CN:
        snapshot = cached_drop_snapshot(CACHE_PATH.absolute())
        if snapshot and (packaged_timestamp is None or snapshot["updatedAt"] > packaged_timestamp):
            return snapshot
    return None


def refreshed_drop_stages():
    snapshot = current_drop_snapshot(packaged_drop_timestamp())
    return snapshot["stages"] if snapshot else None


def can_refresh_drops():
    return False


def drop_refresh_status():
    timestamp = packaged_drop_timestamp()
    return {
        "source": "packaged",
        "updatedAt": (UTC_EPOCH + timedelta(seconds=timestamp)).isoformat() if timestamp is not None else None,
        "canRefresh": can_refresh_drops(),
    }


async def download_drop_sources(client):
    sources = []
    async with asyncio.timeout(DOWNLOAD_TIMEOUT):
        for url in SOURCE_FILES.values():
            response = await client.get(url, timeout=DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            sources.append(response.content)
    return sources


def publish_drop_snapshot(root, path, previous, sources):
    previous_count = sum(map(len, previous["stages"].values())) if previous else 0
    stages = build_penguin_calibration(root, sources, previous_row_count=previous_count)
    updated_at = int(time())
    current = cached_drop_snapshot(path)
    if current and current["updatedAt"] > updated_at:
        return

    snapshot = {
        "schema": 1,
        "updatedAt": updated_at,
        "provenance": "Data: Penguin Statistics (penguin-stats.io), CC BY-NC 4.0.",
        "stages": stages,
    }
    write_atomic(path, json_bytes(validate_drop_snapshot(snapshot)))
    logger.info("Refreshed Penguin Statistics CN drops for %d stages", len(stages))


async def refresh_drop_snapshot(client, root):
    path = (root / CACHE_PATH).absolute()
    initial = cached_drop_snapshot(path)
    try:
        async with asyncio.timeout(2 * DOWNLOAD_TIMEOUT), acquisition_lock(path.with_suffix(".lock")):
            previous = cached_drop_snapshot(path)
            # A concurrent click can use a snapshot published while it was waiting for the lock.
            if previous and previous is not initial and (
                initial is None or previous["updatedAt"] >= initial["updatedAt"]
            ):
                return
            sources = await download_drop_sources(client)
            await run_file_operation(publish_drop_snapshot, root, path, previous, sources)
    except (httpx.HTTPError, TimeoutError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise DropRefreshError(str(error)) from error
