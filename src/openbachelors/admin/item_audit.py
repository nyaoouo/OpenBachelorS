import asyncio
import json
import logging
import time

from ..const.filepath import OPENING_SAV_DIRPATH
from ..gacha import schedule
from ..util import item_audit
from .players import existing_player_path, is_openable_id, profile_view
from ..util.faketime import faketime
from ..util.profile_store import (
    backup_opening_profile,
    get_opening_profile_lock,
    iter_opening_profiles,
    load_opening_profile,
    write_opening_profile,
)
from ..side_story.events import side_story_wallet, sync_side_story_coin
from ..resource.inputs import run_file_operation


logger = logging.getLogger(__name__)
PLAYER_MISSING = "找不到此玩家的开荒存档。"
RECORD_MISSING = "找不到这条道具记录。"
NOT_REVERTIBLE = "回滚记录不能再回滚。"
ALREADY_REVERTED = "这条记录已经回滚过了。"
BALANCE_MOVED = "道具数量已变化，请重新确认回滚内容。"
OVER_CAP = "回滚后的数量会超过上限，无法回滚。"
READ_FAILED = "读取道具记录失败。"
ROLLBACK_FAILED = "回滚失败，存档未改动。"
SETTINGS_FAILED = "保存道具记录保留条数失败。"


class ItemAuditError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _profile(player_id):
    try:
        path = existing_player_path(player_id)
    except FileNotFoundError:
        raise ItemAuditError(404, PLAYER_MISSING) from None
    if not path.is_file():
        raise ItemAuditError(404, PLAYER_MISSING)
    return path


async def _record(directory, record_id):
    try:
        return await run_file_operation(item_audit.load_record, directory, record_id)
    except item_audit.RecordNotFound:
        raise ItemAuditError(404, RECORD_MISSING) from None
    except item_audit.RecordUnreadable:
        logger.warning("Could not read item record %d", record_id)
        raise ItemAuditError(500, READ_FAILED) from None


async def list_records(player_id, category, item, before, limit):
    directory = item_audit.store_dir(_profile(player_id))
    return await run_file_operation(item_audit.list_page, directory, category, item, before, limit)


async def get_record(player_id, record_id):
    directory = item_audit.store_dir(_profile(player_id))
    return item_audit.serve(await _record(directory, record_id))


def _check_state(record):
    if record["kind"] == "rollback":
        raise ItemAuditError(409, NOT_REVERTIBLE)
    if record["rolledBackBy"] is not None:
        raise ItemAuditError(409, ALREADY_REVERTED)


async def _load_profile(path):
    try:
        profile = await load_opening_profile(path)
    except (OSError, ValueError, KeyError, TypeError):
        profile = False
    if not profile:
        logger.warning("Could not load a profile for an item rollback")
        raise ItemAuditError(500, READ_FAILED)
    return profile


def _plan(profile, record):
    current = item_audit.snapshot_profile(profile)
    balance = item_audit.totals(current)
    lines, writes = [], []
    for item in record["items"]:
        applied = shortfall = 0
        for part in item["parts"]:
            change = -part["delta"]
            state = current.get((item["id"], part["loc"], part["key"]))
            if change > 0:
                cap = item_audit.GOLD_CAP if (item["id"], part["loc"]) == ("4001", "status") else item_audit.ITEM_CAP
                new = (state[0] if state else 0) + change
                if new > cap:
                    raise ItemAuditError(409, OVER_CAP)
                applied += change
            elif state is None or state[0] < 0:
                shortfall -= change
                continue
            else:
                new = max(0, state[0] + change)
                applied += new - state[0]
                shortfall += max(0, -(state[0] + change))
                if new == state[0]:
                    continue
            writes.append((item["id"], part, new))
        change = -item["delta"]
        name, icon, _ = item_audit.item_info(item["id"])
        lines.append({
            "id": item["id"], "name": name, "iconId": icon, "change": change, "current": balance[item["id"]],
            "result": balance[item["id"]] + applied, "shortfall": shortfall, "applied": applied,
        })
    return lines, writes


def _preview(record_id, lines):
    def view(line):
        return {key: line[key] for key in ("id", "name", "iconId", "change", "current", "result", "shortfall")}

    ordered = sorted(lines, key=lambda line: item_audit.order_key(line["id"]))
    return {
        "record": record_id,
        "returns": [view(line) for line in ordered if line["change"] > 0],
        "deductions": [view(line) for line in ordered if line["change"] < 0],
        "shortfall": {line["id"]: line["shortfall"] for line in ordered if line["shortfall"] > 0},
    }


async def preview_rollback(player_id, record_id):
    path = _profile(player_id)
    directory = item_audit.store_dir(path)
    async with get_opening_profile_lock(path):
        record = await _record(directory, record_id)
        _check_state(record)
        lines, _ = _plan(await _load_profile(path), record)
    return _preview(record_id, lines)


def _apply(profile, writes):
    view = profile_view(profile)
    shops = item_audit.shop_tokens()
    for item_id, part, count in writes:
        location, key = part["loc"], part["key"]
        if location == "inventory":
            view["inventory"][item_id] = count
        elif location == "status":
            for field in ("androidDiamond", "iosDiamond") if key == item_audit.DIAMOND else (key,):
                view["status"][field] = count
        elif location == "consumable":
            consumable = view["consumable"]
            if item_id not in consumable:
                consumable[item_id] = {}
            if key in consumable[item_id]:
                consumable[item_id][key]["count"] = count
            else:
                consumable[item_id][key] = {"ts": -1 if part["ts"] is None else part["ts"], "count": count}
        elif location == "tshop":
            side_story_wallet(view, key)["coin"] = count
            if key in shops:
                sync_side_story_coin(view, count, shops[key][1])
        elif location == "retro":
            view["retro"]["coin"] = count
        else:
            if "shop" not in view["crisisV2"]:
                view["crisisV2"]["shop"] = {}
            view["crisisV2"]["shop"]["coin"] = count


async def rollback_record(player_id, record_id, confirmed):
    path = _profile(player_id)
    directory = item_audit.store_dir(path)
    async with get_opening_profile_lock(path):
        original = await _record(directory, record_id)
        _check_state(original)
        profile = await _load_profile(path)
        lines, writes = _plan(profile, original)
        if any(line["shortfall"] > confirmed.get(line["id"], 0) for line in lines):
            raise ItemAuditError(409, BALANCE_MOVED)
        fields = {
            "kind": "rollback", "recordedAt": int(time.time()), "gameTime": int(faketime()), "endpoint": None,
            "adminMails": 0, "reverts": record_id, "rolledBackBy": None,
            "items": sorted((
                {"id": line["id"], "delta": line["applied"], "after": line["result"], "shortfall": line["shortfall"],
                 "parts": []}
                for line in lines if line["applied"] or line["shortfall"]
            ), key=lambda item: item["id"]),
        }
        committed = []

        def commit():
            committed.append(item_audit.commit_rollback(directory, original, fields))

        try:
            backup = backup_opening_profile(path, "item-rollback")
            await run_file_operation(commit)
            _apply(profile, writes)
            write_opening_profile(path, profile)
        except BaseException as error:
            logger.warning("Could not roll back item record %d: %s", record_id, type(error).__name__)
            if committed:
                # Synchronous: an await here would be cancelled again.
                try:
                    item_audit.revert_rollback(directory, original, committed[0][0]["id"])
                except Exception as failure:
                    logger.warning("Could not restore item record %d: %s", record_id, type(failure).__name__)
            if not isinstance(error, Exception):
                raise
            raise ItemAuditError(500, ROLLBACK_FAILED) from None
        record, marked = committed[0]
        try:
            await run_file_operation(item_audit.trim_records, directory, item_audit.load_retention())
        except Exception as error:
            logger.warning("Could not trim item records: %s", type(error).__name__)
    return {"record": item_audit.serve(record), "original": item_audit.serve(marked), "backup": backup.as_posix()}


def _player_counts():
    players = [
        {"id": player_id, "count": item_audit.count_records(item_audit.store_dir(path))}
        for player_id, path in iter_opening_profiles(OPENING_SAV_DIRPATH) if is_openable_id(player_id)
    ]
    return sorted(players, key=lambda player: player["id"])


async def get_settings():
    return {
        "retention": item_audit.load_retention(), "default": item_audit.DEFAULT_RETENTION,
        "max": item_audit.MAX_RETENTION, "players": await run_file_operation(_player_counts),
    }


async def save_settings(retention):
    try:
        await asyncio.to_thread(
            schedule.write_atomic, item_audit.SETTINGS_PATH, json.dumps({"retention": retention}).encode()
        )
    except OSError as error:
        logger.warning("Could not save item audit settings: %s", type(error).__name__)
        raise ItemAuditError(500, SETTINGS_FAILED) from None
    for player_id, path in await run_file_operation(iter_opening_profiles, OPENING_SAV_DIRPATH):
        if not is_openable_id(player_id):
            continue
        async with get_opening_profile_lock(path):
            try:
                await run_file_operation(item_audit.trim_records, item_audit.store_dir(path), retention)
            except Exception as error:
                logger.warning("Could not trim item records: %s", type(error).__name__)
    return await get_settings()
