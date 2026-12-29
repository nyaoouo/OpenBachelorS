from collections.abc import Collection
from fractions import Fraction
from math import ceil
from typing import Literal

from ..const.filepath import CHARACTER_TABLE, GACHA_DATA, GACHA_TABLE
from . import professions
from ..admin.gacha import load_pool_overrides
from ..admin.players import existing_player_path, load_existing_player
from ..util.const_json_loader import const_json_loader
from .attain import attain_pity_key
from .base import AdvancedGachaSimpleManager
from .pools import pool_id_gacha_type_dict, pool_id_is_classic_dict
from .draw_history import DRAW_HISTORY_KEY, DRAW_HISTORY_LIMIT
from ..util.profile_store import get_opening_profile_lock


PityKind = Literal["standard", "classic", "limited", "linkage", "attain", "profession", "newbee", "custom", "unknown"]
NEWBEE_POOL_NAME = "新人特惠寻访"
PITY_RARITY = "TIER_6"


def pity_group(pool_id: str, *, customized: Collection[str]) -> tuple[str, PityKind]:
    if pool_id in professions.LOCAL_POOLS:
        return "profession:" + pool_id, "profession"
    if pool_id in customized:
        return "custom:" + pool_id, "custom"
    if pool_id not in pool_id_gacha_type_dict:
        return "unknown:" + pool_id, "unknown"
    gacha_type = pool_id_gacha_type_dict[pool_id]
    if gacha_type == "newbee":
        return "newbee:" + pool_id, "newbee"
    if gacha_type == "limit":
        return "limited:" + pool_id, "limited"
    if gacha_type == "linkage":
        return "linkage:" + pool_id, "linkage"
    if gacha_type == "attain":
        return "attain:" + pool_id, "attain"
    if pool_id_is_classic_dict[pool_id]:
        return "classic", "classic"
    return "standard", "standard"


def pity_key(group_id: str, kind: PityKind) -> str | None:
    pool = group_id.partition(":")[2]
    if kind == "standard":
        return "advanced_gacha_normal_basic_tier_6_pity"
    if kind == "classic":
        return "advanced_gacha_classic_basic_tier_6_pity"
    if kind == "limited":
        return "advanced_gacha_limit_pity_" + pool
    if kind == "linkage":
        return "advanced_gacha_linkage_basic_tier_6_pity_" + pool
    if kind == "attain":
        return attain_pity_key(pool)
    if kind == "profession":
        return professions.pity_key(pool)
    return None


def pity_scale(kind: PityKind) -> tuple[int, int | None] | None:
    if kind in ("newbee", "custom", "unknown"):
        return None
    soft = AdvancedGachaSimpleManager.BASIC_TIER_6_PITY_THRESHOLD
    step = Fraction(str(AdvancedGachaSimpleManager.BASIC_TIER_6_PITY_PERCENT))
    if kind == "profession":
        rate = Fraction(professions.RATE_POINTS[-1], 100)
    else:
        table = "classic_avail_char_info" if kind == "classic" else "normal_avail_char_info"
        rate = Fraction(str(const_json_loader[GACHA_DATA][table][PITY_RARITY]["total_percent"]))
    if rate <= 0 or step <= 0:
        return soft, None
    return soft, soft + ceil((1 - rate) / step)


def _pool_tables():
    gacha_table = const_json_loader[GACHA_TABLE]
    names = {}
    open_times = {}
    for _, pool in gacha_table["gachaPoolClient"]:
        names[pool["gachaPoolId"]] = pool["gachaPoolName"]
        open_times[pool["gachaPoolId"]] = pool["openTime"]
    names.update((pool.id, pool.title) for pool in professions.LOCAL_POOLS.values())
    for _, pool in gacha_table["newbeeGachaPoolClient"]:
        names[pool["gachaPoolId"]] = NEWBEE_POOL_NAME
        open_times.pop(pool["gachaPoolId"], None)
    for pool_id in professions.LOCAL_POOLS:
        open_times.pop(pool_id, None)
    return names, open_times


def _pity_view(group_id, kind, extra):
    key = pity_key(group_id, kind)
    scale = pity_scale(kind)
    if key is None or scale is None:
        return None
    count = extra.get(key, 0)
    if type(count) is not int or count < 0:
        count = 0
    return {"count": count, "softAfter": scale[0], "guaranteedAt": scale[1]}


def _new_group(kind):
    return {"kind": kind, "segments": [], "open": None, "pools": {}}


def _new_pool_stats():
    return {"pulls": 0, "six": 0, "five": 0, "newest": -1}


def build_gacha_log(profile: dict, pool_id: str | None, *, customized: Collection[str]) -> dict:
    extra = profile["extra"]
    records = extra.get(DRAW_HISTORY_KEY, [])[-DRAW_HISTORY_LIMIT:]
    at_limit = len(records) >= DRAW_HISTORY_LIMIT
    characters = const_json_loader[CHARACTER_TABLE]
    names, open_times = _pool_tables()

    group_of = {}
    groups = {}
    pools = {}
    seq = 0
    for record in records:
        record_pool = record["poolId"]
        created_at = record["createdAt"]
        char_ids = list(record["charIds"])
        if not char_ids:
            continue
        if record_pool not in group_of:
            group_of[record_pool] = pity_group(record_pool, customized=customized)
        group_id, kind = group_of[record_pool]
        group = groups.setdefault(group_id, _new_group(kind))
        pool_stats = pools.setdefault(record_pool, _new_pool_stats())
        for char_id in char_ids:
            if char_id in characters:
                name, rarity = characters[char_id]["name"], int(characters[char_id]["rarity"][-1])
            else:
                name, rarity = char_id, None
            if group["open"] is None:
                group["open"] = []
                group["segments"].append(group["open"])
            group["open"].append({
                "seq": seq, "n": len(group["open"]) + 1, "id": char_id, "name": name,
                "rarity": rarity, "poolId": record_pool, "createdAt": created_at,
            })
            if rarity == 6:
                group["open"] = None
            pool_stats["pulls"] += 1
            pool_stats["six"] += rarity == 6
            pool_stats["five"] += rarity == 5
            pool_stats["newest"] = seq
            seq += 1

    opened = None
    if pool_id:
        known = pool_id in names or pool_id in pools
        opened_group = None
        if known:
            opened_group = group_of.get(pool_id) or pity_group(pool_id, customized=customized)
            group_of[pool_id] = opened_group
            groups.setdefault(opened_group[0], _new_group(opened_group[1]))
            pools.setdefault(pool_id, _new_pool_stats())
        opened = {"poolId": pool_id, "groupId": opened_group[0] if opened_group else None}

    for pool, stats in pools.items():
        groups[group_of[pool][0]]["pools"][pool] = stats

    def newest(group):
        return max((stats["newest"] for stats in group["pools"].values()), default=-1)

    order = sorted(groups, key=lambda group_id: (group_id != (opened and opened["groupId"]), -newest(groups[group_id])))
    group_views = []
    pool_views = {}
    for group_id in order:
        group = groups[group_id]
        pool_ids = sorted(group["pools"], key=lambda pool: (-group["pools"][pool]["newest"], pool))
        segments = group["segments"]
        group_views.append({
            "id": group_id,
            "kind": group["kind"],
            "poolIds": pool_ids,
            "pity": _pity_view(group_id, group["kind"], extra),
            "pullCount": sum(stats["pulls"] for stats in group["pools"].values()),
            "sixStarCount": sum(stats["six"] for stats in group["pools"].values()),
            "fiveStarCount": sum(stats["five"] for stats in group["pools"].values()),
            "segments": [
                {"pulls": pulls, "closed": pulls[-1]["rarity"] == 6, "partial": at_limit and index == 0}
                for index, pulls in reversed(list(enumerate(segments)))
            ],
        })
        for pool in pool_ids:
            stats = group["pools"][pool]
            pool_views[pool] = {
                "id": pool, "name": names.get(pool, pool), "openTime": open_times.get(pool), "groupId": group_id,
                "pullCount": stats["pulls"], "sixStarCount": stats["six"], "fiveStarCount": stats["five"],
            }
    return {
        "limit": DRAW_HISTORY_LIMIT, "atLimit": at_limit, "opened": opened,
        "groups": group_views, "pools": pool_views,
    }


async def load_gacha_log(player_id: str, pool_id: str | None) -> dict:
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    return build_gacha_log(profile, pool_id, customized=set(load_pool_overrides()))
