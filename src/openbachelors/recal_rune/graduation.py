"""全息作战矩阵 (recal_rune) at graduation: every batch at its highest score."""
from ..graduation import Graduation, keep_unique
from .battle import _available, _catalog, _score, completed_stages, refresh_opening_recal_rune


def _opened(player_data):
    return _available(player_data, _catalog())


def _best_selection(stage):
    """Every modifier, and of exclusive ones the highest."""
    selection, groups = [], {}
    for rune_id, rune in stage["runes"]:
        group = rune["exclusiveGroupId"]
        if not group:
            selection.append(rune_id)
        elif group not in groups or rune["score"] > groups[group][0]:
            groups[group] = rune["score"], rune_id
    return selection + [rune_id for _, rune_id in groups.values()]


def _graduate(player_data, timestamp):
    # Records of an account the refresh has not seen are reset by it, so it comes first.
    refresh_opening_recal_rune(player_data, timestamp)
    data = _catalog()
    for season_id, season in data["seasons"]:
        if timestamp < season["startTs"]:
            continue
        progress = player_data["recalRune"]["seasons"][season_id]
        stages = progress["stage"]
        needed = {field: data["constData"][f"{field}RewardMedalCount"] for field in ("junior", "senior")}
        earned = {field for field in needed if completed_stages(stages, season, field) >= needed[field]}
        for stage_id, stage in season["stages"]:
            selection = _best_selection(stage)
            score = _score(stage, selection)
            if stages[stage_id]["state"] == 0 or stages[stage_id]["record"] < score:
                stages[stage_id] = {"state": 1, "record": score, "runes": selection}
        for field in needed:
            # A reward earned before stays claimable.
            if field in earned or progress["reward"][field]:
                continue
            if completed_stages(stages, season, field) >= needed[field]:
                keep_unique(player_data, [season[f"{field}Reward"].copy()], timestamp)
                progress["reward"][field] = 1


ENTRY = Graduation(
    id="recal_rune",
    name="全息作战矩阵",
    opened=_opened,
    graduated=_graduate,
)
