"""rlv2 集成战略 at graduation: what the account holds of each released theme; a run under way stays as it is."""
from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...graduation import Graduation, keep_unique, raise_rows
from ...user.guide import mapping_items
from ...util.const_json_loader import const_json_loader
from ..refresh import initialize_opening_roguelike, roguelike_available
from . import run_catalog, theme_of
from .archive import finished_archive
from .challenge import COMPLETE, challenge_progress
from .endbook import finished_endbook
from .game import NORMAL_ENDING_TIMES
from .meta import finished_talents
from .month_team import _month_team_target, refresh_month_teams
from .progress import ORDINARY_MODES, refresh_roguelike_mode_progress
from .relic_unlock import complete_unlock_counters
from .seed_mode import UNLOCKED, seed_modes
from .squad_unlock import unlock_roguelike_bands


# archiveType of the pictures and music which the client reads from `collect` -> its table there
MEDIA = {"PIC": "pic", "MUSIC": "bgm"}


def _reward_levels(player_data, detail, bp, timestamp):
    """Levels not reached yet count as taken; reached ones stay claimable."""
    cap = max(row["maxBpCount"] for _, row in detail["milestoneUpdates"] if row["updateTime"] <= timestamp)
    milestones = [row for _, row in detail["milestones"] if row["tokenNum"] <= cap]
    skipped = [row for row in milestones if row["tokenNum"] > bp["point"] and row["id"] not in bp["reward"]]
    keep_unique(
        player_data,
        [{"type": row["itemType"], "id": row["itemID"], "count": row["itemCount"]} for row in skipped],
        timestamp,
    )
    return {"point": max(row["tokenNum"] for row in milestones), "reward": {row["id"]: 1 for row in skipped}}


def _investigations(player_data, detail, progress, timestamp):
    rows = {challenge_id: row for challenge_id, row in detail["challenges"]}
    claimed = challenge_progress(progress)["reward"]
    for challenge_id, row in rows.items():
        if challenge_id not in claimed:
            keep_unique(player_data, [reward for _, reward in row["rewards"]], timestamp)
    return {
        "reward": dict.fromkeys(rows, 1), "grade": dict.fromkeys(rows, COMPLETE), "highScore": dict.fromkeys(rows, 0),
    }


def _month_teams(player_data, detail, progress, timestamp):
    """(monthTeam, chat, chatV2) of the squads whose month has begun."""
    teams = {team_id: team for team_id, team in detail["monthSquad"] if team["startTime"] <= timestamp}
    for team_id, team in teams.items():
        if team_id not in progress["monthTeam"]["reward"]:
            keep_unique(player_data, [item for _, item in team["items"]], timestamp)
    chats = {
        team["chatId"]: [row for _, row in detail["archiveComp"]["chat"]["chat"][team["chatId"]]["chatItemList"]]
        for team in teams.values()
    }
    goals = {team_id: _month_team_target(team) for team_id, team in teams.items()}
    return (
        {"reward": dict.fromkeys(teams, 1), "mission": {key: [goal, goal] for key, goal in goals.items()}},
        {chat_id: max(row["floor"] for row in rows) for chat_id, rows in chats.items()},
        {chat_id: [row["chatZoneId"] for row in rows] for chat_id, rows in chats.items()},
    )


def _fill(progress):
    """A [value, goal] of something now finished, which raise_rows keeps as it is."""
    if progress and progress[0] < progress[1]:
        return [progress[1], progress[1]]


def _ending_times(player_data, theme_id, detail, timestamp):
    """Later endings open by the time of an ending: one counts which is not older than the newest content."""
    theme = theme_of(theme_id)
    since = max((row["enrollTime"] for _, row in detail["enrolls"] if row["enrollTime"] <= timestamp), default=0)
    endings = theme.timed_endings
    if endings is None:
        endings = [ending for ending, _ in detail["endings"]]
    if not since or not endings:
        return
    times = player_data.extra_save.save_obj.setdefault(NORMAL_ENDING_TIMES, {}).setdefault(theme_id, {})
    for ending in endings:
        times[ending] = max(times.get(ending, 0), since)


def _theme(player_data, theme_id, detail, modules, timestamp):
    progress = player_data["rlv2"]["outer"][theme_id]
    unlock_roguelike_bands(player_data, theme_id, detail)
    complete_unlock_counters(player_data, theme_id)
    _ending_times(player_data, theme_id, detail, timestamp)

    endings = [ending for ending, _ in detail["endings"]]
    needed, chapters = finished_endbook(detail)
    modes = sorted({row["modeId"] for _, row in detail["init"]})
    top = max(row["modeGrade"] for _, row in detail["init"] if row["modeId"] == "NORMAL")
    grades = {mode: {"0": {"state": 2, "progress": None}} for mode in modes}
    for _, row in detail["init"]:
        if row["modeId"] in ORDINARY_MODES and not row["predefinedId"] and row["modeGrade"]:
            grades[row["modeId"]][str(row["modeGrade"])] = {"state": 2, "progress": [1, 1]}
    bands = [band_id for band_id, _ in mapping_items(progress["collect"]["band"])]
    most_gold = detail["gameConst"]["bankMaxGold"]
    bank_rewards = [row for _, row in detail["bankRewards"]]
    put = max([most_gold, *(row["unlockGoldCnt"] for row in bank_rewards)])

    finished = finished_archive(theme_id, detail)
    collect = finished["collect"]
    collect["mode"] = {mode: {"state": 1, "progress": None} for mode in modes}
    collect["modeGrade"] = grades
    collect["endBook"] = chapters
    collect["recruitSet"] = {group_id: {"state": 1, "progress": None} for group_id, _ in detail["recruitGrps"]}
    for item_id, row in detail["archiveUnlockCond"]["unlockCondDesc"]:
        if row["archiveType"] in MEDIA:
            collect.setdefault(MEDIA[row["archiveType"]], {})[item_id] = 1
    # Permanent upgrades of a module are listed by its table only.
    if "nodeUpgrade" in modules and modules["nodeUpgrade"] is not None:
        collect["nodeUpgrade"] = {
            node_type: {"unlockList": [item["upgradeId"] for _, item in row["permItemList"]]}
            for node_type, row in modules["nodeUpgrade"]["nodeUpgradeDataMap"]
        }
    month_team, collect["chat"], collect["chatV2"] = _month_teams(player_data, detail, progress, timestamp)

    finished.update(
        bp=_reward_levels(player_data, detail, progress["bp"], timestamp),
        buff=finished_talents(theme_id, timestamp),
        bank={
            "current": most_gold, "record": put, "totalPut": put,
            "reward": {row["rewardId"]: 1 for row in bank_rewards},
        },
        # Run counts and history stay; these records open content.
        record={
            "endingCnt": {
                mode: {ending: needed[ending] if mode == "NORMAL" else 1 for ending in endings} for mode in modes
            },
            "stageCnt": {stage_id: 1 for stage_id, _ in detail["stages"]},
            "bandCnt": {band_id: dict.fromkeys(endings, 1) for band_id in bands},
            "bandGrade": {band_id: dict.fromkeys(endings, top) for band_id in bands},
        },
        monthTeam=month_team,
    )
    if len(detail["challenges"]):
        finished.setdefault("challenge", {}).update(_investigations(player_data, detail, progress, timestamp))
    if seeds := seed_modes(detail):
        finished["activity"] = {"SEED_MODE": {
            key: {"unlockState": {"state": UNLOCKED, "progress": None}, "seed": ""} for key in seeds
        }}
    raise_rows(progress, finished, timestamp)

    for grade, row in progress["collect"]["modeGrade"]["NORMAL"]:
        if grade in grades["NORMAL"] and (full := _fill(row["progress"])):
            row["progress"] = full
    for team_id, value in mapping_items(progress["monthTeam"]["mission"]):
        if team_id in month_team["mission"] and (full := _fill(value)):
            progress["monthTeam"]["mission"][team_id] = full
    # Derived rows, so that the next login finds nothing to add.
    refresh_roguelike_mode_progress(theme_id, detail, progress)
    refresh_month_teams(theme_id, detail, progress, timestamp)


def _graduated(player_data, timestamp):
    initialize_opening_roguelike(player_data)
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    for theme_id, topic in table["topics"]:
        if theme_id in table["details"] and topic["startTime"] <= timestamp:
            modules = table["modules"][theme_id] if theme_id in table["modules"] else {}
            _theme(player_data, theme_id, run_catalog(table, theme_id)[0], modules, timestamp)


ENTRY = Graduation(
    id="rlv2",
    name="集成战略",
    note="进行中的探索不变。",
    opened=roguelike_available,
    graduated=_graduated,
)
