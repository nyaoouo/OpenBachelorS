import json
import logging
import math
import os
import re
import time
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..const.filepath import ACTIVITY_TABLE, ITEM_TABLE
from .const_json_loader import ConstJson, ConstJsonLike, const_json_loader
from .faketime import faketime
from ..admin.item_audit_labels import CATEGORIES, origin
from ..resource.inputs import run_file_operation
from .windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)
AUDIT_DIR = "item_audit"
SETTINGS_PATH = Path("admin_data/item_audit.json")
DEFAULT_RETENTION = 500
MAX_RETENTION = 2000
RECORD_NAME = re.compile(r"([0-9]+)\.json")
LOCATIONS = ("inventory", "status", "consumable", "tshop", "retro", "crisis")
ITEM_CAP = 2**31 - 1
GOLD_CAP = 2**63 - 1
STATUS_ITEMS = {
    "gold": "4001", "androidDiamond": "4002", "diamondShard": "4003", "hggShard": "4004", "lggShard": "4005",
    "recruitLicense": "7001", "instantFinishTicket": "7002", "gachaTicket": "7003", "tenGachaTicket": "7004",
    "classicShard": "classic_normal_ticket", "classicGachaTicket": "classic_gacha",
    "classicTenGachaTicket": "classic_gacha_10", "socialPoint": "SOCIAL_PT", "practiceTicket": "6001",
}
DIAMOND = "diamond"
RETRO_ITEM = "RETRO_COIN"
CRISIS_ITEM = "CRISIS_SHOP_COIN_V2"
_shop_cache = (None, {})
_settings_warned = False


class RecordNotFound(Exception):
    pass


class RecordUnreadable(Exception):
    pass


@dataclass(frozen=True)
class AuditRequest:
    route: str
    profile: Path
    recorded_at: int
    game_time: int
    before: dict
    mails: frozenset


def store_dir(profile):
    return profile.parent / AUDIT_DIR


def shop_tokens():
    """shop id -> (token item id, activity id) for side-story shops, rebuilt when the activity table changes."""
    global _shop_cache
    from ..side_story.events import side_story_activity_type, side_story_shop_id, side_story_token_id

    table = const_json_loader[ACTIVITY_TABLE]
    basic = table["basicInfo"]
    if _shop_cache[0] is not table.json_obj:
        shops = {}
        for activity_id, _ in basic:
            shop = side_story_shop_id(activity_id)
            token = side_story_token_id(activity_id) if shop else None
            if shop and token and side_story_activity_type(activity_id) is not None and shop not in shops:
                shops[shop] = (token, activity_id)
        _shop_cache = (table.json_obj, shops)
    return _shop_cache[1]


def _prune(node, trie):
    if not trie or not isinstance(node, dict):
        return deepcopy(node)
    return {key: _prune(node[key], sub) for key, sub in trie.items() if key in node}


def _node(view, *path):
    from .player_data import OverlayJson

    for step in path:
        try:
            if not isinstance(view, OverlayJson) or step not in view:
                return None
            view = view[step]
        except (KeyError, TypeError):
            return None
    return view


def _plain(node):
    return node.copy() if isinstance(node, ConstJsonLike) else node


def _count(value):
    return type(value) is int


def _snapshot(template, saved, pending):
    """{(item id, location, key): (count, slot expiry)} of the audited leaves, read without touching the live layers."""
    from .player_data import DeltaJson, OverlayJson

    shops = shop_tokens()
    trie = {
        "inventory": {}, "consumable": {}, "retro": {"coin": {}}, "crisisV2": {"shop": {"coin": {}}},
        "status": {field: {} for field in STATUS_ITEMS}, "tshop": {shop: {"coin": {}} for shop in shops},
    }
    view = template
    for delta in (saved, pending):
        view = OverlayJson(view, DeltaJson(_prune(delta.modified_dict, trie), _prune(delta.deleted_dict, trie)))
    found = {}
    inventory = _plain(_node(view, "inventory"))
    for item, count in (inventory.items() if isinstance(inventory, dict) else ()):
        if _count(count):
            found[(item, "inventory", None)] = (count, None)
    for field, item in STATUS_ITEMS.items():
        count = _node(view, "status", field)
        if _count(count):
            found[(item, "status", DIAMOND if field == "androidDiamond" else field)] = (count, None)
    consumable = _plain(_node(view, "consumable"))
    for item, stock in (consumable.items() if isinstance(consumable, dict) else ()):
        for slot, entry in (stock.items() if isinstance(stock, dict) else ()):
            if isinstance(entry, dict) and _count(entry.get("count")):
                ts = entry.get("ts")
                found[(item, "consumable", slot)] = (entry["count"], ts if _count(ts) else None)
    for shop, (token, _) in shops.items():
        count = _node(view, "tshop", shop, "coin")
        if _count(count):
            found[(token, "tshop", shop)] = (count, None)
    for item, location, path in (
        (RETRO_ITEM, "retro", ("retro", "coin")), (CRISIS_ITEM, "crisis", ("crisisV2", "shop", "coin")),
    ):
        count = _node(view, *path)
        if _count(count):
            found[(item, location, None)] = (count, None)
    return found


def snapshot(player_data):
    return _snapshot(
        player_data.json_with_delta.const_json_like, player_data.sav_delta_json, player_data.sav_pending_delta_json,
    )


def snapshot_profile(profile):
    from .player_data import DeltaJson

    saved, pending = profile["delta"], profile["pending_delta"]
    return _snapshot(
        ConstJson(profile["template"]), DeltaJson(saved["modified"], saved["deleted"]),
        DeltaJson(pending["modified"], pending["deleted"]),
    )


def totals(found):
    result = Counter()
    for (item, _, _), (count, _) in found.items():
        result[item] += count
    return result


def _part_order(part):
    ts = part["ts"]
    return LOCATIONS.index(part["loc"]), part["key"] or "", ts is not None, ts or 0


def _net(parts):
    gain = sum(part["delta"] for part in parts if part["delta"] > 0)
    loss = -sum(part["delta"] for part in parts if part["delta"] < 0)
    if not gain or not loss:
        return parts
    if gain == loss:
        return []
    keep = 1 if gain > loss else -1
    remaining = min(gain, loss)
    kept = []
    for part in parts:
        if part["delta"] * keep < 0:
            continue
        take = min(abs(part["delta"]), remaining)
        remaining -= take
        if abs(part["delta"]) > take:
            kept.append({**part, "delta": keep * (abs(part["delta"]) - take)})
    return kept


def diff_items(before, after):
    parts = defaultdict(list)
    for key in before.keys() | after.keys():
        item, location, sub = key
        old, new = before.get(key), after.get(key)
        delta = (new[0] if new else 0) - (old[0] if old else 0)
        if delta:
            parts[item].append({"loc": location, "key": sub, "ts": (new or old)[1], "delta": delta})
    balance = totals(after)
    items = []
    for item in sorted(parts):
        net = _net(sorted(parts[item], key=_part_order))
        if net:
            items.append({
                "id": item, "delta": sum(part["delta"] for part in net), "after": balance[item], "shortfall": 0,
                "parts": net,
            })
    return items


def _unclaimed_mails(player_data):
    from ..admin.mail import ADMIN_MAIL_KEY

    return frozenset(
        mail["id"] for mail in player_data.extra_save.save_obj.get(ADMIN_MAIL_KEY, ()) if mail.get("receiveAt", 0) < 0
    )


def begin(request, player_data):
    if request is None or not player_data.is_opening:
        return None
    route = "?"
    try:
        route = request.url.path
        return AuditRequest(
            route, player_data.opening_profile_path, int(time.time()), int(faketime()), snapshot(player_data),
            _unclaimed_mails(player_data),
        )
    except Exception as error:
        logger.warning("Could not prepare item audit for %s: %s", route, type(error).__name__)
        return None


async def finish(audit, player_data):
    if audit is None:
        return
    try:
        items = diff_items(audit.before, snapshot(player_data))
        if not items:
            return
        from ..admin.mail import ADMIN_MAIL_KEY

        claimed = sum(
            1 for mail in player_data.extra_save.save_obj.get(ADMIN_MAIL_KEY, ())
            if mail["id"] in audit.mails and mail.get("receiveAt", -1) >= 0
        )
        fields = {
            "kind": "request", "recordedAt": audit.recorded_at, "gameTime": audit.game_time,
            "endpoint": audit.route, "adminMails": claimed, "reverts": None, "rolledBackBy": None, "items": items,
        }
        await run_file_operation(append_record, store_dir(audit.profile), fields, True, False)
    except Exception as error:
        logger.warning("Could not record item changes for %s: %s", audit.route, type(error).__name__)


def load_retention():
    global _settings_warned
    try:
        value = json.loads(SETTINGS_PATH.read_bytes())["retention"]
        valid = type(value) is int and 1 <= value <= MAX_RETENTION
    except FileNotFoundError:
        _settings_warned = False
        return DEFAULT_RETENTION
    except (OSError, ValueError, KeyError, TypeError):
        valid = False
    if valid:
        _settings_warned = False
        return value
    if not _settings_warned:
        logger.warning("Invalid item audit settings; using %d", DEFAULT_RETENTION)
        _settings_warned = True
    return DEFAULT_RETENTION


def _files(directory):
    try:
        return sorted(
            ((int(match[1]), path) for path in directory.iterdir()
             if (match := RECORD_NAME.fullmatch(path.name)) and int(match[1]) > 0),
            reverse=True,
        )
    except (FileNotFoundError, NotADirectoryError):
        return []


def count_records(directory):
    return len(_files(directory))


def _path(directory, record_id):
    return directory / f"{record_id:08d}.json"


def _write(path, data, durable):
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".record-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            if durable:
                os.fsync(stream.fileno())
        retry_windows_sharing(os.replace, temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _unlink(path):
    try:
        retry_windows_sharing(os.unlink, path)
    except FileNotFoundError:
        pass
    except OSError as error:
        logger.warning("Could not remove an item audit record: %s", type(error).__name__)


def _unlink_strict(path):
    try:
        retry_windows_sharing(os.unlink, path)
    except FileNotFoundError:
        pass


def _encode(record):
    return json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def append_record(directory, fields, trim, durable):
    directory.mkdir(exist_ok=True)
    files = _files(directory)
    record = {"schema": 1, "id": files[0][0] + 1 if files else 1, **fields}
    _write(_path(directory, record["id"]), _encode(record), durable)
    if trim:
        trim_records(directory, load_retention())
    return record


def trim_records(directory, retention):
    for _, old in _files(directory)[retention:]:
        _unlink(old)


def commit_rollback(directory, original, fields):
    record = append_record(directory, fields, False, True)
    marked = {**original, "rolledBackBy": record["id"]}
    try:
        _write(_path(directory, original["id"]), _encode(marked), True)
    except BaseException:
        _unlink_strict(_path(directory, record["id"]))
        raise
    return record, marked


def revert_rollback(directory, original, record_id):
    try:
        _unlink_strict(_path(directory, record_id))
    finally:
        _write(_path(directory, original["id"]), _encode(original), True)


def _check_item(item):
    if not (isinstance(item["id"], str) and all(_count(item[key]) for key in ("delta", "after", "shortfall"))):
        raise ValueError("item")
    for part in item["parts"]:
        if not (
            part["loc"] in LOCATIONS and (part["key"] is None or isinstance(part["key"], str))
            and (part["ts"] is None or _count(part["ts"])) and _count(part["delta"])
        ):
            raise ValueError("part")


def _check(record, record_id):
    request = record["kind"] == "request"
    if not (
        record["schema"] == 1 and record["id"] == record_id and record["kind"] in ("request", "rollback")
        and _count(record["recordedAt"]) and _count(record["gameTime"]) and _count(record["adminMails"])
        and (isinstance(record["endpoint"], str) if request else record["endpoint"] is None)
        and (record["reverts"] is None if request else _count(record["reverts"]))
        and (record["rolledBackBy"] is None or _count(record["rolledBackBy"]))
        and isinstance(record["items"], list) and record["items"]
    ):
        raise ValueError("record")
    for item in record["items"]:
        _check_item(item)


def _read(path, record_id):
    try:
        data = retry_windows_sharing(path.read_bytes)
    except FileNotFoundError:
        raise RecordNotFound from None
    except OSError as error:
        raise RecordUnreadable from error
    try:
        record = json.loads(data)
        _check(record, record_id)
    except (ValueError, KeyError, TypeError) as error:
        raise RecordUnreadable from error
    return record


def load_record(directory, record_id):
    if record_id <= 0:
        raise RecordNotFound
    return _read(_path(directory, record_id), record_id)


def item_info(item_id):
    entry = const_json_loader[ITEM_TABLE]["items"].json_obj.get(item_id)
    entry = entry if isinstance(entry, dict) else {}
    name, icon, sort_id = entry.get("name"), entry.get("iconId"), entry.get("sortId")
    return (
        name if isinstance(name, str) and name else item_id,
        icon if isinstance(icon, str) and icon else item_id,
        sort_id if _count(sort_id) else math.inf,
    )


def order_key(item_id):
    return item_info(item_id)[2], item_id


def _display_key(item):
    return item["delta"] > 0, *order_key(item["id"])


def item_view(item):
    name, icon, _ = item_info(item["id"])
    return {
        "id": item["id"], "name": name, "iconId": icon, "delta": item["delta"], "after": item["after"],
        "shortfall": item["shortfall"],
    }


def serve(record, limit=None):
    items = sorted(record["items"], key=_display_key)
    return {
        "id": record["id"], "kind": record["kind"], "recordedAt": record["recordedAt"],
        "gameTime": record["gameTime"], "endpoint": record["endpoint"], "source": origin(record),
        "items": [item_view(item) for item in items[:limit]], "itemCount": len(items),
        "rolledBackBy": record["rolledBackBy"], "reverts": record["reverts"],
    }


def list_page(directory, category, item, before, limit):
    files = _files(directory)
    first = before is None
    unreadable = matched = 0
    page, categories, in_items = [], Counter(), Counter()
    more = False
    for record_id, path in files:
        if not first and record_id >= before:
            continue
        if not first and more:
            break
        try:
            record = _read(path, record_id)
        except RecordNotFound:
            continue
        except RecordUnreadable:
            unreadable += 1
            continue
        source = origin(record)
        ids = {entry["id"] for entry in record["items"]}
        if first:
            categories[source["category"]] += 1
            in_items.update(ids)
        if category is not None and source["category"] != category:
            continue
        if item and item not in ids:
            continue
        matched += 1
        if len(page) < limit:
            page.append(serve(record, 8))
        elif not first:
            more = True
    facets = None
    if first:
        facets = {
            "categories": [{"category": name, "count": categories[name]} for name in CATEGORIES if categories[name]],
            "items": [
                {"id": item_id, "name": item_info(item_id)[0], "iconId": item_info(item_id)[1], "count": count}
                for item_id, count in sorted(in_items.items(), key=lambda row: (-row[1], *order_key(row[0])))
            ],
        }
    more = matched > limit if first else more
    return {
        "records": page, "next": page[-1]["id"] if more else None, "total": len(files),
        "matched": matched if first else None, "facets": facets, "retention": load_retention(),
        "unreadable": unreadable,
    }
