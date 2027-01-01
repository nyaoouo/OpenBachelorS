"""Search terms shared by the admin pool and event pickers."""
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import cache

from ..const.filepath import ACTIVITY_TABLE, BUILDING_DATA, CHARACTER_TABLE, GACHA_DATA, GACHA_TABLE, RETRO_TABLE
from ..gacha.professions import LOCAL_POOLS
from ..gacha.supplements import pool_up_supplements
from ..side_story.records import RECORDS
from ..util.const_json_loader import const_json_loader


SEARCH = "data/admin_search.json"
RELEASES = "data/opening_stage_cutoff_releases.json"
CN = timezone(timedelta(hours=8))
PROFESSIONS = {pool.profession: pool.label for pool in LOCAL_POOLS.values() if pool.profession}
RULES = {
    "NORMAL": "标准寻访", "SINGLE": "标准寻访", "DOUBLE": "标准选调",
    "CLASSIC": "中坚寻访", "CLASSIC_DOUBLE": "中坚选调", "FESCLASSIC": "中坚甄选",
    "SPECIAL": "定向甄选", "GACHAWITHSPECIFIED6": "卫戍寻访",
    "LIMITED": "限定寻访", "LINKAGE": "联动寻访",
}


def _date_words(timestamp):
    when = datetime.fromtimestamp(timestamp, CN)
    return [when.strftime("%Y-%m"), f"{when.year}年{when.month}月"]


def _operator_words(ids):
    chars = const_json_loader[CHARACTER_TABLE]
    for key in ids:
        if key not in chars:
            continue
        yield chars[key]["name"]
        if profession := PROFESSIONS.get(chars[key]["profession"]):
            yield profession


@cache
def _char_ids():
    return {row["name"]: key for key, row in const_json_loader[CHARACTER_TABLE] if key.startswith("char_")}


const_json_loader.local_operator.watchers.append(_char_ids.cache_clear)


def _up_ids(pool):
    key = pool["gachaPoolId"]
    featured = const_json_loader[GACHA_DATA]["up_char_info"]
    if key in featured:
        return [char for _, rate in featured[key] for _, char in rate["char_id_lst"]]
    rosters = const_json_loader[GACHA_DATA]["override_avail_char_info"]
    if key in rosters:
        return [char for rank, rate in rosters[key] if rank in ("TIER_6", "TIER_5")
                for _, char in rate["char_id_lst"]]
    meta = pool.get("dynMeta") or {}
    if "main6RarityCharId" in meta:
        return [meta["main6RarityCharId"], meta["sub6RarityCharId"], *meta["rare5CharList"]]
    # Early NORMAL pools give the UP names only in the text above the complete roster.
    detail = (pool.get("gachaPoolDetail") or "").partition("<@ga.subtitle>")[0]
    if "<@ga.up>" in detail:
        names = re.findall(r"★+\\n([^（\n]+)（占", detail)
        ids = _char_ids()
        return [ids[name.strip()] for line in names for name in line.split("/") if name.strip() in ids]
    historic = const_json_loader[SEARCH]["rateUps"]
    return historic[key].copy() if key in historic else []


def _fields(up, words, partner_ids=()):
    operators = list(dict.fromkeys(up))
    if operators:
        words.append("UP")
    partners = const_json_loader[SEARCH]["partners"]
    fields = {"upOperators": operators}
    for key in partner_ids:
        if key in partners:
            aliases = partners[key].copy()
            fields["partner"] = aliases[0]
            words.extend(["联动", *aliases])
            break
    fields["keywords"] = list(dict.fromkeys([*operators, *words]))
    return fields


def pool_fields(pool, overrides=(), limited=(), supplements=()):
    key, rule = pool["gachaPoolId"], pool["gachaRuleType"]
    if key in LOCAL_POOLS:
        local = LOCAL_POOLS[key]
        kind = "职业寻访" if local.profession else local.title
        return {**_fields([], ["职能", "职业寻访", local.label]), "poolKind": kind}
    up = [*_up_ids(pool), *supplements]
    chars = const_json_loader[CHARACTER_TABLE]
    kind = RULES.get(rule)
    words = [kind or rule, *_date_words(pool["openTime"])]
    if rule == "NORMAL" and key in const_json_loader[SEARCH]["jointOperations"].json_obj:
        kind = "联合行动"
        words.append(kind)
    if rule in ("NORMAL", "SINGLE", "DOUBLE", "CLASSIC", "CLASSIC_DOUBLE"):
        words.append("普通")
    if rule == "LIMITED":
        when = datetime.fromtimestamp(pool["openTime"], CN)
        month = str(when.month)
        series = const_json_loader[SEARCH]["series"]
        if month in series:
            words.extend(series[month].copy())
        if when.month in (5, 11):
            years = when.year - const_json_loader[SEARCH]["launchYear"] + (0.5 if when.month == 11 else 0)
            words.append(f"{years}周年")
    # A player chooses these individually. Candidates are searchable without claiming they are UP.
    meta = pool.get("dynMeta") or {}
    ranks = meta.get("rarityPickCharDict") or {}
    candidates = [i for ids in ranks.values() for i in ids]
    candidates.extend(meta.get("charIdList") or [])
    words.extend(_operator_words([*up, *limited, *candidates, *(row["id"] for row in overrides)]))
    fields = _fields([chars[i]["name"] for i in up if i in chars], words, up if rule == "LINKAGE" else ())
    if kind:
        fields["poolKind"] = kind
    if candidates:
        ordered = sorted((i for i in candidates if i in chars), key=lambda i: chars[i]["rarity"], reverse=True)
        if ordered:
            fields["candidates"] = list(dict.fromkeys(chars[i]["name"] for i in ordered))
    return fields


def add_schedule_fields(rows, overrides):
    pools = {pool["gachaPoolId"]: pool for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]}
    ids = _char_ids()
    for row in rows:
        key = row["id"]
        pool = LOCAL_POOLS[key].schedule_row() if key in LOCAL_POOLS else pools[key].copy()
        limited = sorted(ids[name] for name in row["limited"] if name in ids)
        row.update(pool_fields(pool, overrides.get(key, ()), limited, pool_up_supplements(key)))


@cache
def _activity_sources():
    originals = {}
    for _, row in const_json_loader[RETRO_TABLE]["retroActList"]:
        linked = row["linkedActId"]
        if linked:
            originals.update((key, linked[0]) for _, key in linked)
    rewards = defaultdict(list)
    for _, mission in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        for _, item in mission["rewards"] or ():
            if item["type"] == "CHAR":
                rewards[mission["missionGroup"]].append(item["id"])
    banners = defaultdict(list)
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if pool["gachaRuleType"] in ("LIMITED", "LINKAGE", "SINGLE", "NORMAL"):
            day = datetime.fromtimestamp(pool["openTime"], CN).date().isoformat()
            banners[day].append(pool.copy())
    return originals, dict(rewards), dict(banners)


def _first_start(record, basic):
    """When the event was first held, also for the record of its rerun."""
    original = _activity_sources()[0].get(record.id)
    if original is None:
        original = (record.restoration and record.restoration.stage_activity_id) or record.id
    dates, rows = const_json_loader[RELEASES]["activityReleases"], const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    if original in dates:
        return int(datetime.fromisoformat(dates[original]).replace(tzinfo=CN).timestamp())
    return (rows[original] if original in rows else basic)["startTime"]


def activity_fields(record, basic):
    _, rewards, banners = _activity_sources()
    activity = const_json_loader[ACTIVITY_TABLE]
    entry = record.reopen
    first = _first_start(record, basic)
    words = [basic["name"], entry.type, *_date_words(basic["startTime"]), *_date_words(first)]
    if record.collection:
        words.extend(record.collection["keywords"].copy())
        words.extend(record.collection["editions"].copy())
        return _fields([], words)
    if entry.type == "UNIQUE_ONLY":
        items = [item["rewardItem"] for _, item in activity["dynActs"][record.id]["itemList"]]
        operators = [item["id"] for item in items if item["type"] == "CHAR"]
        furniture = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
        names = [const_json_loader[CHARACTER_TABLE][key]["name"] for key in operators]
        names.extend(furniture[item["id"]]["name"] for item in items if item["type"] == "FURN")
        words.extend(["签到", "赠送干员", "家具", *_operator_words(operators), *names])
        return {**_fields([], words), "partner": "赠送" + "、".join(names)}
    if entry.kind == "rerun":
        words.append("复刻")
    if entry.type == "MINISTORY":
        words.extend(["故事集·微型", "微型故事集"])
    elif entry.type == "INTERLOCK":
        words.append("联锁竞赛")
    elif entry.type.endswith("SIDE") or entry.type == "TYPE_ACT9D0":
        words.extend(["支线故事", "SideStory"])
    welfare = list(rewards.get(record.id, ()))
    if record.shop:
        welfare.extend(row["id"] for _, group in record.shop["groups"] for _, row in group
                       if row["id"].startswith("char_"))
    if welfare:
        words.extend(["赠送干员", "活动干员", *_operator_words(welfare)])
    words.extend(_operator_words(record.favor_operators or ()))
    # A same-day banner need not be related to a rotating mode such as 引航者试炼.
    if entry.kind != "rerun" and entry.type not in ("TYPE_ACT9D0", "MINISTORY") and not (
        entry.type.startswith("TYPE_") and entry.type.endswith("SIDE")
    ):
        return _fields([], words, record.favor_operators or ())
    day = datetime.fromtimestamp(first, CN).date().isoformat()
    up = []
    for pool in banners.get(day, ()):
        fields = pool_fields(pool)
        if fields["upOperators"]:
            up.extend(fields["upOperators"])
            words.extend([pool["gachaPoolName"], *fields["keywords"]])
    return _fields(up, words, record.favor_operators or ())


def add_activity_fields(rows):
    """Complete the rows of the picker and put them in the order of their first runs, newest first."""
    basic_info = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    for row in rows:
        basic = basic_info[row["id"]]
        record = RECORDS.get(row["id"])
        row["startTime"] = _first_start(record, basic)
        if record.collection:
            row["name"] = record.collection["name"]
        row.update(activity_fields(record, basic))
    rows.sort(key=lambda row: row["startTime"], reverse=True)
