from collections.abc import Mapping
import copy

from ...resource import table_data
from ...resource.patch import Patch
from ...resource.patch_tables import model_edits, read_model
from ...resource.state import record_warning
from ...resource.stock_base import StockError
from ...side_story.records import RECORDS
from ...side_story.reopen import side_story_basic
from ...util.faketime import faketime
from ..base import BuildInputs, FeatureBuild
from .display import permanent_text, shown_medals
from .phases import EXTRA_TIER_MEDALS, REWARD_ID_PREFIX, PhaseSelection, SuitePhases

SETTING_KEY = "permanentSideStoryMedals"
STATE_KEY, NEXT_CHANGE_KEY, DIGEST_KEY, EXPOSURE_KEY = (
    SETTING_KEY + name for name in ("PhaseState", "NextChange", "PhaseDigest", "Exposure")
)
PHASE_TABLES_PATCH = "permanent-side-story-medals:phase-tables"
PHASE_TABLES_WARNING = "permanent-side-story-medals:phase-tables"
TABLES = ("retro", "medal", "item")
TIER_LABELS = {"I": "本篇", "II": "进阶", "III": "挑战"}
ITEM_RARITY = {"T1": "TIER_4", "T2": "TIER_5", "T2D5": "TIER_5", "T3": "TIER_6"}
ITEM_PRECEDENT = "medal_activity_15side_01"
OBTAIN_APPROACH = "记录修复"


class PhaseTableError(ValueError):
    def __init__(self, table, message):
        super().__init__(f"{table}: {message}")
        self.table = table


def _selected_suites(catalog, selection):
    return [catalog[retro_id] for retro_id in selection.selected if retro_id in catalog and catalog[retro_id].rows]


def _group(medal_model, group_id):
    for type_data in medal_model["medalTypeData"].values():
        for group in type_data["groupData"]:
            if group["groupId"] == group_id:
                return group
    raise PhaseTableError("medal", f"group {group_id} is absent")


def _medal_row(medal_model, medal_id):
    for row in medal_model["medalList"]:
        if row["medalId"] == medal_id:
            return row
    raise PhaseTableError("medal", f"medal {medal_id} is absent")


def _medal_reward(row):
    return {"trailRewardId": row.reward_id, "starCount": row.star_count,
            "rewardItem": {"id": row.medal_id, "count": 1, "type": "MEDAL"}}


def _edit_retro(model, medals, suites, early):
    for trail in model["retroTrailList"].values():
        if any(str(reward["trailRewardId"]).startswith(REWARD_ID_PREFIX) for reward in trail["trailRewardList"] or ()):
            raise PhaseTableError("retro", f"a stock reward already uses the {REWARD_ID_PREFIX} prefix")
    for suite in suites:
        retro_id = suite.retro_id
        act = model["retroActList"].get(retro_id)
        if act is None:
            raise PhaseTableError("retro", f"retro {retro_id} is absent")
        rewards = [_medal_reward(row) for row in suite.rows]
        shape = {
            "retroId": retro_id, "trailStartTime": act["startTime"], "trailRewardList": rewards,
            "stageList": list(suite.star_stage_ids), "relatedChar": None, "relatedFullPotentialItemId": None,
            "themeColor": _group(medals, suite.group_id)["groupBackColor"], "fullPotentialItemId": None,
        }
        stock = model["retroTrailList"].get(retro_id)
        if suite.source == "generated":
            if stock is not None:
                raise PhaseTableError("retro", f"{retro_id} has a stock trail but the catalog says it has none")
            model["retroTrailList"][retro_id] = shape
            act["haveTrail"] = True
            act["trailStartTime"] = act["startTime"]
        elif stock is None:
            raise PhaseTableError("retro", f"{retro_id} has no stock trail but the catalog says it has one")
        elif retro_id in early:
            model["retroTrailList"][retro_id] = shape
            act["trailStartTime"] = act["startTime"]
        else:
            stock_rewards = stock["trailRewardList"]
            stars = [reward["starCount"] for reward in stock_rewards]
            if stars != sorted(stars):
                raise PhaseTableError("retro", f"stock trail {retro_id} is not sorted by star count")
            for reward in rewards:
                stock_rewards.insert(sum(item["starCount"] <= reward["starCount"] for item in stock_rewards), reward)


def _close_perm(spans, *, now=None, reward_end=None):
    for span in spans or ():
        # A reopened event also lifts TEMP, the wait for a rerun.
        if span["type"] != "PERM" and reward_end is None:
            continue
        start, end = span["start"], span["end"]
        if reward_end is None:
            span["end"] = start
        elif start <= reward_end and (end < 0 or now < end):
            # The reward deadline is inclusive. Let the client hide the medal again without a new publication.
            if reward_end == (1 << 63) - 1:
                span["end"] = max(0, start)
            else:
                span["start"] = min(end, reward_end + 1) if end >= 0 else reward_end + 1


def _close_medals(model, ids, **window):
    """Lift the exclusions of these medals and of their trimmed forms."""
    for medal in model["medalList"]:
        if medal["medalId"] in ids or medal["originMedal"] in ids:
            _close_perm(medal["expireTimes"], **window)


def edit_reopened_medals(model, activity_id, reward_end, *, now=None):
    """Lift the exclusions of the selected event through its reward window."""
    activity = side_story_basic(activity_id)
    if activity is None:
        return
    if now is None:
        now = int(faketime())
    if now > reward_end:
        return
    ids = {key for _, key in activity["ungroupedMedalIds"] or ()}
    record = RECORDS.get(activity_id)
    if record and record.shop:
        ids.update(
            row["purchaseMedalId"] for _, group in record.shop["groups"]
            for _, row in group if "purchaseMedalId" in row
        )
    for group in model["medalTypeData"]["activityMedal"]["groupData"]:
        if group["groupId"] == activity["medalGroupId"] or activity_id in (group["linkedActIds"] or ()):
            _close_perm(group["sharedExpireTimes"], now=now, reward_end=reward_end)
            ids.update(group["medalId"])
    _close_medals(model, ids, now=now, reward_end=reward_end)


def reopened_medal_edits(name, raw, window, *, now=None):
    model = read_model(raw, "medal")
    edited = copy.deepcopy(model)
    edit_reopened_medals(edited, window.activity_id, window.reward_end, now=now)
    return model_edits(name, "medal", model, edited)


def obtainable_medal_edits(name, raw, ids):
    model = read_model(raw, "medal")
    edited = copy.deepcopy(model)
    _close_medals(edited, ids)
    return model_edits(name, "medal", model, edited)


def _edit_medal(model, retro, suites):
    for suite in suites:
        _close_perm(_group(model, suite.group_id)["sharedExpireTimes"])
        retro_name = retro["retroActList"][suite.retro_id]["name"]
        for medal_id in shown_medals(suite):
            medal = _medal_row(model, medal_id)
            _close_perm(medal["expireTimes"])
            medal["getMethod"] = permanent_text(medal["getMethod"], retro_name)
        for row in suite.rows:
            stars = f"获得{row.star_count}星，并" if row.medal_id in EXTRA_TIER_MEDALS else ""
            method = f"在『{retro_name}』常驻版{stars}领取{TIER_LABELS[row.tier]}阶段奖励"
            for medal_id in row.granted_ids:
                medal = _medal_row(model, medal_id)
                _close_perm(medal["expireTimes"])
                medal["getMethod"] = method


def _edit_item(model, medals, suites):
    items = model["items"]
    if ITEM_PRECEDENT not in items:
        raise PhaseTableError("item", f"precedent row {ITEM_PRECEDENT} is absent")
    for suite in suites:
        group_name = _group(medals, suite.group_id)["groupName"]
        for row in suite.rows:
            if row.medal_id in items:
                continue
            medal = _medal_row(medals, row.medal_id)
            if medal["rarity"] not in ITEM_RARITY:
                raise PhaseTableError("item", f"medal {row.medal_id} has rarity {medal['rarity']!r}")
            value = copy.deepcopy(items[ITEM_PRECEDENT])
            value.update(itemId=row.medal_id, iconId=row.medal_id, name=medal["medalName"],
                         rarity=ITEM_RARITY[medal["rarity"]], usage=f"在{group_name}中解锁对应蚀刻章。",
                         obtainApproach=OBTAIN_APPROACH)
            items[row.medal_id] = value


def _edit_tables(catalog, models, selection):
    """The edited copy of each table model for one selection; the models passed in are not modified."""
    edited = {table: copy.deepcopy(models[table]) for table in TABLES}
    suites = _selected_suites(catalog, selection)
    _edit_retro(edited["retro"], models["medal"], suites, set(selection.early))
    _edit_medal(edited["medal"], models["retro"], suites)
    _edit_item(edited["item"], models["medal"], suites)
    return edited


def phase_exposure_rows(catalog: Mapping[str, SuitePhases], selection: PhaseSelection) -> dict[str, list[str]]:
    return {suite.retro_id: [row.reward_id for row in suite.rows] for suite in _selected_suites(catalog, selection)}


def phase_member_names(inputs: BuildInputs) -> dict[str, str]:
    """Member name to table name of the phase tables."""
    return {inputs.stock.index.locate(table): table for table in TABLES}


def _degraded(code, detail, selection):
    state = f"degraded:{code}"
    record_warning(PHASE_TABLES_WARNING, f"{state}：{detail}")
    return FeatureBuild(None, {}, {STATE_KEY: state, NEXT_CHANGE_KEY: selection.next_change}, None)


def build_for_selection(
    inputs: BuildInputs, read_member, selection: PhaseSelection, catalog: Mapping[str, SuitePhases], digest: str,
) -> FeatureBuild:
    suites = _selected_suites(catalog, selection)
    if not suites:
        return FeatureBuild(None, {}, {STATE_KEY: "idle", NEXT_CHANGE_KEY: selection.next_change}, None)
    owned = phase_member_names(inputs)
    models = {}
    for name, table in owned.items():
        try:
            models[table] = read_model(read_member(name), table)
        except (table_data.TableDataError, KeyError, StockError) as error:
            return _degraded(f"incompatible:{table}", str(error), selection)
    try:
        edited = _edit_tables(catalog, models, selection)
    except PhaseTableError as error:
        return _degraded(f"incompatible:{error.table}", str(error), selection)
    edits = [edit for name, table in owned.items() for edit in model_edits(name, table, models[table], edited[table])]
    if not edits:
        return FeatureBuild(None, {}, {STATE_KEY: "idle", NEXT_CHANGE_KEY: selection.next_change}, None)
    patch = Patch(PHASE_TABLES_PATCH, tuple(edits))
    exposure = {"snapshot": selection.now, "selected": list(selection.selected), "early": list(selection.early),
                "rows": phase_exposure_rows(catalog, selection)}
    effective = {
        STATE_KEY: "exposed", NEXT_CHANGE_KEY: selection.next_change, DIGEST_KEY: digest, EXPOSURE_KEY: exposure,
    }
    return FeatureBuild(patch, {}, effective, None)


def build_phase_tables(inputs: BuildInputs, read_member, *, now: int | None = None) -> FeatureBuild:
    from ...util.faketime import faketime
    from ...side_story.reopen import build_reopen_window
    from . import phases

    snapshot = int(faketime()) if now is None else now
    reopen = inputs.settings.get("sideStoryReopen")
    window = None if reopen is None else build_reopen_window(reopen["battleEndTime"], reopen["activityId"])
    selection = phases.phase_selection(snapshot, window)
    return build_for_selection(
        inputs, read_member, selection, phases.phase_catalog(), phases.phase_catalog_digest(),
    )
