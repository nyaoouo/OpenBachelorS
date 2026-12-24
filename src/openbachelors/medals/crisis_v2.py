"""The medal templates of 危机合约 (crisis_v2), read from the season's save."""
from ..const.filepath import CRISIS_V2_TABLE, MEDAL_TABLE
from ..util.const_json_loader import const_json_loader
from .award import (
    award_opening_medal, has_earned_medal, medal_counter_progress, set_opening_medal_progress,
)
from .base import Counter


ASSIST_WINS = "opening_crisis_assist_wins"
# A season whose medal table names maps of another season says which of its own maps are meant.
MEDAL_MAPS = "data/opening_crisis_medal_maps.json"
TEMPLATE_PREFIX = "CrisisV2"


def _season_save(data, season_id):
    player_data = data.player_data
    if "crisisV2" not in player_data or "seasons" not in player_data["crisisV2"]:
        return None
    seasons = player_data["crisisV2"]["seasons"]
    return seasons[season_id] if season_id in seasons else None


def _map_save(data, season_id, map_id):
    """The catalogue detail and the saved progress of one map of a played season, else (None, None)."""
    from ..crisis_v2.season import opening_crisis_catalog

    season, catalog = _season_save(data, season_id), opening_crisis_catalog(season_id)
    if season is None or catalog is None or map_id not in catalog["mapStageDataMap"]:
        return None, None
    if catalog["mapStageDataMap"][map_id]["stageType"] == "PERMANENT":
        progress = season["permanent"]
    else:
        progress = season["temporary"][map_id] if map_id in season["temporary"] else {}
    return catalog["mapDetailDataMap"][map_id], progress


def _dimensions(progress, key, dimensions):
    scores = progress[key] if key in progress else None
    return [scores[int(index)] for index in dimensions.split(";")] if scores is not None else []


def _score_total(data, params):
    """Best single run on the level, summed over the named dimensions."""
    from ..crisis_v2.season import opening_crisis_catalog

    season_id, stage_id, dimensions, target = params
    catalog = opening_crisis_catalog(season_id)
    if catalog is None:
        return None
    map_id = next((key for key, stage in catalog["mapStageDataMap"] if stage["stageId"] == stage_id), None)
    detail, progress = _map_save(data, season_id, map_id)
    if detail is None:
        return None
    return min(sum(_dimensions(progress, "scoreSingle", dimensions)), int(target)), int(target)


def _score_some(data, params):
    """The highest any named dimension ever reached on the map."""
    season_id, map_id, dimensions, target = params
    detail, progress = _map_save(data, season_id, map_id)
    if detail is None:
        return None
    return min(max(_dimensions(progress, "scoreTotal", dimensions), default=0), int(target)), int(target)


def _node_done(detail, progress, node_id):
    """An indicator set or keypoint is done once reached; a display node only once claimed."""
    for table, bucket in (("bagDataMap", "runePack"), ("challengeNodeDataMap", "challenge")):
        if node_id in detail[table]:
            return bucket in progress and node_id in progress[bucket] and progress[bucket][node_id] > 0
    return "reward" in progress and node_id in progress["reward"] and progress["reward"][node_id]["state"] == 2


def _nodes_done(data, params):
    season_id, targets, target = params
    if _season_save(data, season_id) is None:
        return None
    fixes = const_json_loader[MEDAL_MAPS]
    renamed = fixes[season_id].copy() if season_id in fixes else {}
    done = 0
    for entry in targets.split(";"):
        map_id, node_id = entry.split("^")
        detail, progress = _map_save(data, season_id, renamed.get(map_id, map_id))
        done += detail is not None and _node_done(detail, progress, node_id)
    return min(done, int(target)), int(target)


def _assist_wins(data, params):
    season_id, target = params
    if _season_save(data, season_id) is None:
        return None
    wins = data.player_data.extra_save.save_obj.get(ASSIST_WINS, {})
    return min(wins[season_id] if season_id in wins else 0, int(target)), int(target)


def record_assist_win(player_data, season_id):
    """Count a won contract with a support, once per settlement."""
    wins = player_data.extra_save.save_obj.setdefault(ASSIST_WINS, {})
    wins[season_id] = wins.get(season_id, 0) + 1


def judge_crisis_medals(player_data, timestamp):
    """Judge the medals of the season the account has open; its official end does not stop them."""
    if not player_data.is_opening or "crisisV2" not in player_data:
        return
    crisis = player_data["crisisV2"]
    season_id = crisis["current"] if "current" in crisis else ""
    if not season_id:
        return
    set_medal = const_json_loader[CRISIS_V2_TABLE]["seasonInfoDataMap"][season_id]["medalId"]
    rules = [
        rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]
        if rule["medalId"] == set_medal
        or (rule["template"] or "").startswith(TEMPLATE_PREFIX) and rule["unlockParam"][0] == season_id
    ]
    # Reinforced and set medals need the medals they build on.
    rules.sort(key=lambda rule: (bool(rule["preMedalIdList"]), bool(rule["originMedal"])))
    medals = player_data["medal"]["medals"]
    for rule in rules:
        template, medal_id = rule["template"], rule["medalId"]
        if has_earned_medal(medals, medal_id):
            continue
        if template is not None:
            progress = medal_counter_progress(player_data, template, rule["unlockParam"].copy(), None, timestamp)
            if progress is None:
                continue
            if progress[0] < progress[1]:
                set_opening_medal_progress(player_data, medal_id, *progress)
                continue
        award_opening_medal(player_data, rule, timestamp, allow_outside_window=True)


ENTRIES = (
    Counter(id="CrisisV2DimScoreTotal", value=_score_total),
    Counter(id="CrisisV2DimScoreSome", value=_score_some),
    Counter(id="CrisisV2NodeSome", value=_nodes_done),
    Counter(id="CrisisV2UseAssist", value=_assist_wins),
)
