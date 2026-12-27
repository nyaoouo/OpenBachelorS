import json
import os
import random
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from ..gacha.professions import special_operator_ids
from ..gacha.schedule import load_schedule, pool_is_live, schedule_supported
from ..util.helper import is_char_id
from .search import pool_fields


GACHA_OVERRIDES_PATH = Path("admin_data/gacha.json")
GACHA_WEIGHT_TOTAL = 10_000
ADMIN_POOL_RULE = "NORMAL"
OBTAINABLE_RARITIES = {"TIER_3", "TIER_4", "TIER_5", "TIER_6"}
pool_overrides_lock = Lock()


def iter_admin_pools():
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if pool["gachaRuleType"] == ADMIN_POOL_RULE:
            yield pool


def require_admin_pool(pool_id):
    if not any(pool["gachaPoolId"] == pool_id for pool in iter_admin_pools()):
        raise FileNotFoundError(f"Unknown or unsupported gacha pool: {pool_id}")


def load_pool_overrides():
    try:
        with GACHA_OVERRIDES_PATH.open(encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_pool_overrides(overrides):
    path = GACHA_OVERRIDES_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as f:
            temporary = Path(f.name)
            json.dump(overrides, f, ensure_ascii=False, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def list_admin_pools():
    overrides = load_pool_overrides()
    schedule = load_schedule() if schedule_supported() else {}
    pools = sorted(iter_admin_pools(), key=lambda pool: pool["openTime"], reverse=True)
    result = [
        {
            "id": pool["gachaPoolId"],
            "name": pool["gachaPoolName"],
            "active": pool_is_live(pool, schedule.get(pool["gachaPoolId"], "default")),
            "customized": pool["gachaPoolId"] in overrides,
            "openTime": pool["openTime"],
            **pool_fields(pool.copy(), overrides.get(pool["gachaPoolId"], ())),
        }
        for pool in pools
    ]
    return sorted(result, key=lambda pool: not pool["active"])


def get_pool_override(pool_id):
    require_admin_pool(pool_id)
    return load_pool_overrides().get(pool_id)


def normalize_pool_override(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("至少需要一名干员和概率。")

    character_table = const_json_loader[CHARACTER_TABLE]
    special = special_operator_ids()
    normalized = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("概率表格式有误。")
        char_id = row.get("id")
        weight = row.get("weight")
        if (
            not isinstance(char_id, str)
            or not is_char_id(char_id)
            or char_id not in character_table
            or char_id in special
        ):
            raise ValueError(f"不认识的干员：{char_id}")
        character = character_table[char_id]
        if character["isNotObtainable"] or character["rarity"] not in OBTAINABLE_RARITIES:
            raise ValueError(f"只能加入可获得的 3–6★ 干员：{char_id}")
        if char_id in seen:
            raise ValueError(f"干员重复：{char_id}")
        if type(weight) is not int or weight <= 0:
            raise ValueError(f"概率需大于 0：{char_id}")
        seen.add(char_id)
        normalized.append({"id": char_id, "weight": weight})
    if sum(row["weight"] for row in normalized) != GACHA_WEIGHT_TOTAL:
        raise ValueError("概率合计需为 100%。")
    return normalized


def set_pool_override(pool_id, rows):
    require_admin_pool(pool_id)
    normalized = normalize_pool_override(rows)
    with pool_overrides_lock:
        overrides = load_pool_overrides()
        overrides[pool_id] = normalized
        save_pool_overrides(overrides)
    return normalized


def clear_pool_override(pool_id):
    require_admin_pool(pool_id)
    with pool_overrides_lock:
        overrides = load_pool_overrides()
        if pool_id in overrides:
            del overrides[pool_id]
            save_pool_overrides(overrides)


def drawable_override_rows(rows):
    special = special_operator_ids()
    return [row for row in rows if row["id"] not in special]


def roll_pool_override(rows):
    rows = drawable_override_rows(rows)
    if not rows:
        raise ValueError("Gacha override has no operator to draw")
    roll = random.randrange(sum(row["weight"] for row in rows))
    for row in rows:
        roll -= row["weight"]
        if roll < 0:
            return row["id"]
