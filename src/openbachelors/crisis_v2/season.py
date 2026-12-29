from functools import lru_cache

from . import classic
from ..const.filepath import CRISIS_V2_DATA_DIRPATH, CRISIS_V2_TABLE, VERSION_JSON
from ..modes.season_choice import season_choice
from ..resource.stock_base import log_off
from ..util.const_json_loader import ConstJson, const_json_loader
from ..quest.stage import has_cleared_opening_stage
from ..user.guide import mapping_items


CRISIS_BEST_SNAPSHOTS = "opening_crisis_best_snapshots"
CRISIS_LAST_SETTLEMENT = "opening_crisis_last_settlement"
LOCAL_CATALOG_START = 0
LOCAL_CATALOG_REWARD_END = 2_147_483_647
ROTATION_ROWS = 5


def official_season_id():
    version = const_json_loader[VERSION_JSON]
    return version["crisis_v2_season"] if "crisis_v2_season" in version else None


def crisis_catalog(season_id):
    season_info = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    if not season_id or season_id not in season_info:
        return None
    path = f"{CRISIS_V2_DATA_DIRPATH}{season_id}.json"
    if path in const_json_loader:
        return _playable(const_json_loader[path])[0]
    return None


@lru_cache(maxsize=16)
def _playable(catalog):
    """Early season catalogs announce rotations before their details arrive."""
    stages, details = catalog["mapStageDataMap"], catalog["mapDetailDataMap"]
    missing = [key for key, _ in stages if key not in details or not details[key]]
    if missing:
        data = catalog.copy()
        for key in missing:
            del data["mapStageDataMap"][key]
            data["mapDetailDataMap"].pop(key, None)
        catalog = ConstJson(data)
    return (catalog if len(catalog["mapStageDataMap"]) else None), missing


def map_gaps():
    for season_id, _ in const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]:
        path = f"{CRISIS_V2_DATA_DIRPATH}{season_id}.json"
        if path not in const_json_loader:
            continue
        catalog, missing = _playable(const_json_loader[path])
        if missing:
            yield f"crisis-maps:{season_id}", "危机合约缺少地图详情，暂不开放：" + "、".join(missing)
        if catalog and len(crisis_open_rotations(catalog)) > ROTATION_ROWS:
            yield f"crisis-rows:{season_id}", "轮换行动超过客户端可显示的五行，保留全部已开放地图。"


def classic_fits(catalog):
    return catalog is not None and len(crisis_open_rotations(catalog)) < ROTATION_ROWS


def _season_gaps(season_ids):
    """Why each of these seasons cannot be chosen; a season that can is left out."""
    from .assets import entry_reasons

    missing = {season_id: "缺少赛季数据。" for season_id in season_ids if crisis_catalog(season_id) is None}
    return {**entry_reasons(season_ids), **missing}


def selected_season():
    """Prefer the chosen season, then the official one, then the newest playable season."""
    if chosen := season_choice("crisis_v2"):
        reason = _season_gaps([chosen]).get(chosen)
        if reason is None:
            return chosen
        log_off(f"crisis-choice:{chosen}", f"{reason}改为跟随官方赛季。")
    official = official_season_id()
    if official and official not in _season_gaps([official]):
        return official
    if usable := next((row["id"] for row in season_choices() if row["available"]), None):
        return usable
    # Before the first publication no season has an entry yet.
    return official if crisis_catalog(official) else None


def season_choices():
    """Every season of the client table, newest first, with why one cannot be chosen."""
    table = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"]
    seasons = sorted(table, key=lambda item: item[1]["startTs"], reverse=True)
    gaps = _season_gaps([season_id for season_id, _ in seasons])
    return [
        {"id": season_id, "name": info["name"], "available": season_id not in gaps, "reason": gaps.get(season_id)}
        for season_id, info in seasons
    ]


def crisis_map_progress(player_data, catalog, map_id):
    if classic.is_classic(map_id):
        return classic.map_progress(player_data, player_data.extra_save.save_obj[classic.CLASSIC_MAP])
    season = player_data["crisisV2"]["seasons"][catalog["seasonId"]]
    if catalog["mapStageDataMap"][map_id]["stageType"] == "PERMANENT":
        return season["permanent"]
    return season["temporary"][map_id]


def completed_nodes(progress):
    """The ids of the indicator nodes which an account has won with on a map."""
    return {
        node_id
        for key in ("rune", "exRunes")
        if key in progress
        for node_id, state in mapping_items(progress[key])
        if state == 3
    }


def crisis_open_rotations(catalog):
    return tuple(
        map_id
        for map_id, stage in catalog["mapStageDataMap"]
        if stage["stageType"] == "TEMPORARY"
    )


def completed_keypoints(progress, detail):
    challenges = progress["challenge"]
    return {
        point_id
        for point_id, _ in detail["challengeNodeDataMap"]
        if point_id in challenges and challenges[point_id] in (1, 2)
    }


def completed_rotations(player_data, catalog):
    completed = []
    for map_id in crisis_open_rotations(catalog):
        detail = catalog["mapDetailDataMap"][map_id]
        progress = crisis_map_progress(player_data, catalog, map_id)
        points = detail["challengeNodeDataMap"]
        if len(points) and len(completed_keypoints(progress, detail)) == len(points):
            completed.append(map_id)
    return completed


def unlock_rotation_runes(player_data, catalog, map_id):
    """Expose the main map's extra indicators without overwriting finished ones."""
    main_id = next(key for key, stage in catalog["mapStageDataMap"] if stage["stageType"] == "PERMANENT")
    states = crisis_map_progress(player_data, catalog, main_id)["exRunes"]
    unlocked = []
    for slot, rule in catalog["mapDetailDataMap"][main_id]["dailyRuneUnlcokDataMap"]:
        if rule["mapAttachOn"] == map_id and (slot not in states or states[slot] < 2):
            states[slot] = 2
            unlocked.append(slot)
    return main_id, unlocked


def project_opening_crisis_catalog(catalog, timestamp):
    info = catalog.copy()
    rotations = crisis_open_rotations(catalog)
    # Express the always-open local rotation with a valid wire window.
    reward_end = max(LOCAL_CATALOG_REWARD_END, timestamp + 86400)
    for map_id in rotations:
        stage = info["mapStageDataMap"][map_id]
        stage["startTime"] = LOCAL_CATALOG_START
        stage["rewardEndTime"] = reward_end
    for detail in info["mapDetailDataMap"].values():
        for unlock in detail["dailyRuneUnlcokDataMap"].values():
            if unlock["mapAttachOn"] in rotations:
                unlock["startTs"] = LOCAL_CATALOG_START
    return info


def _fill_missing(data, defaults):
    for key, value in defaults.items():
        if key not in data:
            data[key] = value


def valid_opening_crisis_score(score):
    return isinstance(score, list) and len(score) == 6 and all(type(value) is int for value in score)


def _saved_score(progress, key):
    value = progress[key] if key in progress else None
    return value.copy() if isinstance(value, (ConstJson, list)) else None


def crisis_scores(progress, snapshot):
    # Only a complete run can be the best. Partial records can still prove individual highs.
    saved = _saved_score(progress, "scoreSingle")
    recorded = snapshot.get("scoreCurrent")
    single = saved if valid_opening_crisis_score(saved) else [0] * 6
    if valid_opening_crisis_score(recorded) and sum(recorded) > sum(single):
        single = recorded.copy()
    maxima = [0] * 6
    for scores in (saved, recorded, _saved_score(progress, "scoreTotal"), snapshot.get("scoreRecord")):
        if isinstance(scores, list):
            for index, value in enumerate(scores[:6]):
                if type(value) is int:
                    maxima[index] = max(maxima[index], value)
    return single, maxima


def _recover_comments(snapshot, receipt, season_id, map_id):
    groups = [snapshot.get("oldCommentIdList"), snapshot.get("newCommentIdList")]
    # A later, lower-scoring run can still have unlocked additional comments.
    if isinstance(receipt, dict) and receipt.get("seasonId") == season_id and receipt.get("mapId") == map_id:
        response = receipt.get("response")
        if isinstance(response, dict) and response.get("mapId") == map_id:
            groups.extend((response.get("commentOld"), response.get("commentNew")))
    comments = []
    for entries in groups:
        if isinstance(entries, list):
            comments.extend(entry for entry in entries if isinstance(entry, str))
    return list(dict.fromkeys(comments))


def initialize_opening_crisis_season(player_data, catalog):
    if "crisisV2" not in player_data:
        player_data["crisisV2"] = {}
    crisis = player_data["crisisV2"]
    _fill_missing(crisis, {"seasons": {}, "shop": {}, "newRecordTs": 0, "nst": 0})
    _fill_missing(crisis["shop"], {"coin": 0, "info": [], "progressInfo": {}})

    season_id = catalog["seasonId"]
    if season_id not in crisis["seasons"]:
        crisis["seasons"][season_id] = {}
    season = crisis["seasons"][season_id]
    extra = player_data.extra_save.save_obj
    snapshots = extra.get(CRISIS_BEST_SNAPSHOTS, {}).get(season_id, {})
    _fill_missing(season, {"permanent": {}, "temporary": {}, "social": {}})
    _fill_missing(season["social"], {"assistCnt": 0, "maxPnt": -1, "chars": []})
    _fill_missing(
        season["permanent"],
        {
            "state": 0,
            "rune": {},
            "exRunes": {},
            "runePack": {},
            "challenge": {},
            "reward": {},
        },
    )
    temporary = season["temporary"]
    for map_id, stage in catalog["mapStageDataMap"]:
        permanent = stage["stageType"] == "PERMANENT"
        if permanent:
            progress = season["permanent"]
            if "comment" not in progress:
                progress["comment"] = _recover_comments(
                    snapshots.get(map_id, {}), extra.get(CRISIS_LAST_SETTLEMENT), season_id, map_id,
                )
        else:
            if map_id not in temporary:
                temporary[map_id] = {}
            progress = temporary[map_id]
            _fill_missing(progress, {"state": 0, "rune": {}, "challenge": {}})
        needs_total = not valid_opening_crisis_score(_saved_score(progress, "scoreTotal"))
        needs_single = permanent and not valid_opening_crisis_score(_saved_score(progress, "scoreSingle"))
        if needs_total or needs_single:
            single, maxima = crisis_scores(progress, snapshots.get(map_id, {}))
            if needs_total:
                progress["scoreTotal"] = maxima
            if needs_single:
                progress["scoreSingle"] = single
    for map_id in completed_rotations(player_data, catalog):
        unlock_rotation_runes(player_data, catalog, map_id)


def refresh_opening_crisis(player_data, *, login=False):
    if not player_data.is_opening:
        return None

    table = const_json_loader[CRISIS_V2_TABLE]
    season_id = None
    if has_cleared_opening_stage(player_data, table["constData"]["stageId"]):
        # The season of a session stays until the next login, so an open page never meets another catalogue.
        if not login and "crisisV2" in player_data and "current" in player_data["crisisV2"]:
            season_id = player_data["crisisV2"]["current"]
        if not season_id or season_id in _season_gaps([season_id]):
            season_id = selected_season()
    catalog = crisis_catalog(season_id)
    if catalog is None:
        if "crisisV2" in player_data:
            crisis = player_data["crisisV2"]
            if "current" in crisis and crisis["current"]:
                crisis["current"] = ""
        return None

    initialize_opening_crisis_season(player_data, catalog)
    crisis = player_data["crisisV2"]
    if "current" not in crisis or crisis["current"] != season_id:
        crisis["current"] = season_id
    return classic.session_catalog(player_data, catalog, login)


def switch_crisis_season(player_data):
    """At login, move the account to the season that is open."""
    if player_data.is_opening:
        refresh_opening_crisis(player_data, login=True)
        return
    season_id = selected_season() or ""
    crisis = player_data["crisisV2"]
    if "current" not in crisis or crisis["current"] != season_id:
        crisis["current"] = season_id
