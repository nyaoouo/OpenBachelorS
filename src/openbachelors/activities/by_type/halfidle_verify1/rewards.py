"""Outpost records, training goals and activity rewards."""

from ....char_build.equipment import battle_member_definition, battle_stats, element_damage_count
from ....const.filepath import ACTIVITY_TABLE, ITEM_TABLE, MEDAL_TABLE
from ....medals.activity import award_opening_side_story_medal
from ....medals.award import set_opening_medal_progress
from ....mission.missions import refresh_opening_missions
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ...base import MilestonePlay, MissionPlay
from ...milestones import MILESTONES, REWARD_MEDAL
from .state import ACTIVITY_TYPE, config, credit, record


UPGRADE = "Act1HalfidleUpgradeChar"


def _best(history, field, key, value):
    values = history.setdefault(field, {})
    values[key] = max(values.get(key, 0), value)


def _training(history, params):
    _, target, kind, level = params
    ranks = history.get("skill" if kind == "1" else "evolve", {})
    return int(target), sum(value >= int(level) for value in ranks.values())


def _medals(player_data, activity_id, template, *, attempt=None):
    now = int(faketime())
    table = const_json_loader[ACTIVITY_TABLE]
    ids = table["basicInfo"][activity_id]["ungroupedMedalIds"].copy()
    rules = [rule for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]
             if rule["template"] == template and (rule["medalId"] in ids or rule["originMedal"] in ids)]
    for rule in sorted(rules, key=lambda row: bool(row["originMedal"])):
        params = rule["unlockParam"].copy()
        if template == UPGRADE:
            target, value = _training(record(player_data, activity_id), params)
        else:
            stages = player_data["activity"][ACTIVITY_TYPE][activity_id]["stage"]
            target = int(params[2])
            value = sum(key in stages and stages[key]["bossState"] == 2 for key in params[1].split(";"))
        if value < target:
            set_opening_medal_progress(player_data, rule["medalId"], value, target)
        else:
            award_opening_side_story_medal(player_data, rule, now, activity_id=activity_id, attempt=attempt)


def trained(player_data, activity_id, member):
    # Removing a borrowed operator resets training, but never loses an achieved rank.
    history = record(player_data, activity_id)
    _best(history, "skill", member["charId"], member["skillLvl"])
    _best(history, "evolve", member["charId"], member["evolvePhase"])
    _medals(player_data, activity_id, UPGRADE)
    refresh_opening_missions(player_data)


def _actions(history, stats):
    chars = stats.get("charList") or {}
    extra = stats.get("extraBattleInfo") or {}
    actors = set(chars) | {key.split(",", 1)[1] for key in extra if key.startswith("OUTPUT_DAMAGE_TOTAL,")}
    damage = history.setdefault("damage", {})
    for actor in actors:
        if definition := battle_member_definition(actor):
            job = definition["profession"]
            amount = element_damage_count(stats, actor, "0", chars.get(actor))
            damage[job] = damage.get(job, 0) + amount
    triggers = history.setdefault("triggers", {})
    for row in stats.get("skillTrigStats") or ():
        if definition := battle_member_definition(row["Key"]["charId"]):
            job = definition["profession"]
            triggers[job] = triggers.get(job, 0) + row["Value"]


def fought(player_data, activity_id, attempt, summary, production, rate):
    history = record(player_data, activity_id)
    stage = attempt["stageId"]
    report = attempt["halfidleData"]
    _best(history, "progress", stage, report["battleProcess"])
    if report["bossState"] == 2:
        _best(history, "clear", stage, report["battleProcess"])
        _medals(player_data, activity_id, "PassStageSome", attempt=attempt)
    capped = sum(value == production[item]["efficiencyMax"] for item, value in rate.items())
    _best(history, "maxRate", stage, capped)
    _actions(history, battle_stats(summary))
    if report["bossState"] != 2:
        # The shared battle mission refresh runs on clears only.
        refresh_opening_missions(player_data)


def _progress(player_data, rule, activity_id, stages):
    history = record(player_data, activity_id)
    template = rule["template"]
    params = rule["param"].copy()
    if template == "Act1HalfidleFinishStageWithConditions":
        field = "clear" if len(params) > 3 else "progress"
        return int(params[2]), history.get(field, {}).get(params[1], 0)
    if template == "Act1halfidleAchieveMaxRate":
        return int(params[2]), history.get("maxRate", {}).get(params[1], 0)
    if template == "Act1HalfidleGainItems":
        return int(params[1]), history.get("gain", {}).get(params[2], 0)
    if template == UPGRADE:
        return _training(history, params)
    if template == "Act1halfidleFinishStageWithCharAction":
        totals = history.get("triggers" if params[3] == "1" else "damage", {})
        return int(params[2]), sum(totals.get(job, 0) for job in params[1].split(","))


def _item_allowed(activity_id, reward):
    return reward["id"].startswith(activity_id + "_")


def _pay(player_data, activity_id, reward, multiplier=1):
    if reward["type"] == "ITEM_PACK":
        pack = const_json_loader[ITEM_TABLE]["itemPackInfos"][reward["id"]]
        for _, item in pack["content"]:
            _pay(player_data, activity_id, item, reward["count"] * multiplier)
        return
    state = player_data["activity"][ACTIVITY_TYPE][activity_id]
    count = reward["count"] * multiplier
    if reward["id"] == config(activity_id)["constData"]["milestoneId"]:
        state["milestone"]["point"] += count
    else:
        credit(player_data, activity_id, state, reward["id"].removeprefix(activity_id + "_"), count)


def _claimed(player_data, activity_id):
    refresh_opening_missions(player_data)


def _tiers(activity_id):
    now = int(faketime())
    return {
        row["milestoneId"]: (row["tokenNum"], [row["reward"].copy()])
        for _, row in config(activity_id)["milestoneList"] if row["availTime"] <= now
    }


MISSIONS = MissionPlay(
    progress=_progress, extra_item_types=frozenset({"ITEM_PACK"}), item_allowed=_item_allowed,
    grant_item=_pay, claimed=_claimed,
)
TRACK = MilestonePlay(rows=_tiers, claimed=MILESTONES.claimed)
MEDALS = frozenset({REWARD_MEDAL, UPGRADE})
