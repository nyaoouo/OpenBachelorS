import json
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zlib import compress

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import decode_battle_log
from ...quest.drops import grant_battle_item
from . import run_catalog, theme_of
from .archive import ending_lists, record_archive
from .course import settlement_page, zone_values
from .player_summary import book_summary
from .shop import is_shop_event
from ...mission.missions import grant_mission_reward
from ...user.profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from .squad_unlock import settle_roguelike_bands
from . import relic_unlock
from .challenge import (
    describe_challenge,
    challenge_tasks,
    challenge_variant,
    settle_roguelike_challenge,
)
from .endbook import settle_endbook
from .meta import (
    settle_roguelike_meta,
    sync_roguelike_talent_points,
)
from .medals import record_roguelike_medal_run, refresh_roguelike_medals
from .month_mission import settle_roguelike_month_missions
from .month_team import (
    MONTH_TEAM,
    MONTH_TEAM_BP_ELIGIBLE,
    project_month_team_ending,
    refresh_month_teams,
    settle_month_team,
)
from .relics import listed_relics
from .progress import (
    record_floors_passed,
    restore_roguelike_band,
    settle_roguelike_progress,
)
from .seed_mode import seed_text, settle_seed, typed_seed
from ...user.operator_reward import award_opening_operator
from ...user.skin_reward import grant_opening_skin, player_owns_skin
from ...special_operator import settlement as special_operator


RUN_PROGRESS = "opening_roguelike_run_progress"
LAST_SETTLEMENT = "opening_roguelike_last_settlement"
EMPTY_RUN = dict.fromkeys(("player", "map", "troop", "inventory", "game", "buff", "module", "record"))
NORMAL_ENDING_TIMES = "opening_roguelike_normal_ending_ts"
ROGUELIKE_BP_PER_DIAMOND = 200


def roguelike_theme(theme):
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    return run_catalog(table, theme)[0] if theme in table["details"] else None


def roguelike_boss_ending(theme, stage_id, preferred):
    config = roguelike_theme(theme)
    stage = config["stages"][stage_id]
    boss = stage["specialNodeId"]
    if not stage["isBoss"] or boss is None:
        return None
    endings = [
        ending_id for ending_id, ending in config["endings"] if ending["bossIconId"] == boss
    ]
    if preferred in endings:
        return preferred
    return next(iter(endings), theme_of(theme).boss_endings.get(boss))


def begin_roguelike_progress(player_data):
    extra = player_data.extra_save.save_obj
    extra.pop(RUN_PROGRESS, None)
    extra.pop(LAST_SETTLEMENT, None)


def record_roguelike_visit(player_data, battle_type=None, kills=0, *, arrived=True):
    progress = player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
    if arrived:
        progress["cntArrivedNode"] = progress.get("cntArrivedNode", 0) + 1
    if battle_type is not None:
        progress[battle_type] = progress.get(battle_type, 0) + 1
        progress["cntKillEnemy"] = progress.get("cntKillEnemy", 0) + kills


def record_roguelike_fact(player_data, kind, **values):
    progress = player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
    facts = progress.setdefault("facts", [])
    if kind == "floor_enter" and any(
        fact["kind"] == kind and fact["floor"] == values["floor"] for fact in facts
    ):
        return
    facts.append({"id": len(facts) + 1, "kind": kind, **values})


def roguelike_battle_result(
    player_data, payload, stage_id, *, supplemental_observation=None,
):
    try:
        if "battleLog" in payload:
            with ZipFile(BytesIO(b64decode(payload["battleLog"]))) as archive:
                report = json.loads(archive.read(archive.infolist()[0]))
            metadata = report["journal"]["metadata"]
            won = metadata["gameResult"] == 1
            kills = metadata.get("killedEnemiesCnt", 0)
            remaining_hp = metadata.get("remainingLifePoint")
        else:
            report = metadata = decode_battle_log(player_data, payload["data"])
            won = metadata["completeState"] in (2, 3)
            kills = metadata.get("killCnt", 0)
            remaining_hp = None
        if metadata.get("stageId") and metadata["stageId"] != stage_id:
            return None
        observation = None
        if supplemental_observation is not None and "battleLog" in payload and metadata.get("stageId") == stage_id:
            if "data" in payload:
                observation = supplemental_observation(player_data, payload, stage_id, metadata)
        # Canonical input detects replays across equivalent ZIP encodings.
        canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
        return won, kills, remaining_hp, sha256(canonical).hexdigest(), observation
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


def roguelike_pending(current, kind):
    player = current["player"]
    if player is None:
        return None
    pending = player["pending"]
    if not len(pending):
        return None
    return pending[0] if pending[0]["type"] == kind or (kind == "SHOP" and is_shop_event(pending[0])) else None


def _task_facts(current, progress):
    """The facts an investigation is judged by; the last one is the state the run ends in, as a floor left has it."""
    state = {"kind": "run_end", **zone_values(current["game"]["theme"], current)}
    return [*progress.get("facts", ()), state]


def queue_roguelike_settlement(player_data, ending=None):
    current = player_data["rlv2"]["current"]
    if roguelike_pending(current, "GAME_SETTLE") is not None:
        return

    player, game = current["player"], current["game"]
    prop = player["property"]
    success = ending is not None
    if success:
        player["toEnding"] = ending
    zone = player["cursor"]["zone"]
    level = max(1, zone - 999)
    progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    if game["mode"] == MONTH_TEAM:
        theme = roguelike_theme(game["theme"])
        outer = player_data["rlv2"]["outer"][game["theme"]]
        project_month_team_ending(current, theme, outer, progress.get("monthTeamActions", 0))
    end_zone_id = f"zone_{level}"
    own = theme_of(game["theme"])
    if own.end_zone is not None and (found := own.end_zone(current, progress, level, zone, ending)) is not None:
        level, end_zone_id = found
    band = progress.get("band")
    if band is None:
        band = restore_roguelike_band(roguelike_theme(game["theme"]), current)
    # A run given up before its map offers no text.
    seed = seed_text(game, progress.get("map_seed")) if len(current["map"]["zones"]) else ""
    brief = {
        "level": level, "over": True, "success": int(success),
        "ending": ending or "",
        "theme": game["theme"], "mode": game["mode"], "modeGrade": game["modeGrade"],
        "predefined": game["predefined"], "band": band, "seed": seed,
        "startTs": game["start"], "endTs": int(faketime()), "endZoneId": end_zone_id,
        "innerMission": False, "innerMissionProcess": [0, 1], "innerMissionProcessAddition": {},
        "endProperty": {
            "hp": prop["hp"]["current"], "hpMax": prop["hp"]["max"], "gold": prop["gold"],
            "populationCost": prop["population"]["cost"], "populationMax": prop["population"]["max"],
            "vision": 0, "chaos": [],
        },
    }
    if typed_seed(game):
        brief["activity"] = game["activity"]
    if preset := challenge_variant(game):
        theme = roguelike_theme(game["theme"])
        tasks = challenge_tasks(theme, preset, _task_facts(current, progress), prop["level"], ending)
        describe_challenge(brief, theme, tasks)
    recruits = [
        {
            "instId": inst_id, "charId": char["charId"], "type": char["type"], "isUpgrade": bool(char["upgradePhase"]),
            "evolvePhase": char["evolvePhase"], "level": char["level"],
        }
        for inst_id, char in current["troop"]["chars"]
    ]
    relics = listed_relics(roguelike_theme(game["theme"]), current["inventory"])
    normal_battles = progress.get("cntBattleNormal", 0)
    elite_battles = progress.get("cntBattleElite", 0)
    boss_battles = progress.get("cntBattleBoss", 0)
    # PRTS: every side floor left behind counts as one more floor passed, up to a limit.
    passed = 0 if own.side_floors_passed is None else own.side_floors_passed(progress)
    record = {
        "cntZone": max(level, min(level + passed, own.most_floors_passed)), "cntArrivedNode": progress.get("cntArrivedNode", 0),
        "cntBattle": normal_battles + elite_battles + boss_battles,
        "cntBattleNormal": normal_battles, "cntBattleElite": elite_battles, "cntBattleBoss": boss_battles,
        "cntRecruitChar": len(recruits), "cntUpgradeChar": 0, "cntKillEnemy": progress.get("cntKillEnemy", 0),
        "cntPassEnding": int(success), "relicList": relics, "troopChars": recruits, "zones": [],
        **ending_lists(game["theme"], current, progress),
    }
    detail = settlement_page(game["theme"], roguelike_theme(game["theme"]), current, progress, brief, recruits)
    player["pending"] = [{
        "index": "e_9",
        "type": "GAME_SETTLE",
        "content": {
            "success": int(success),
            "result": {"brief": brief, "record": record, "buffBankPut": player["status"]["bankPut"]},
            "detailStr": b64encode(compress(json.dumps(detail).encode())).decode(), "popReport": False,
        },
    }]
    player["state"] = "PENDING"


def score_roguelike(brief, record):
    theme = roguelike_theme(brief["theme"])
    factor = next(
        (entry["scoreFactor"] for _, entry in theme["difficulties"]
         if entry["modeDifficulty"] == brief["mode"] and entry["grade"] == brief["modeGrade"]),
        1,
    )
    if brief["mode"] not in ("NORMAL", "EASY") or brief["predefined"]:
        factor = 0
    layer = record["cntZone"]
    own = theme_of(brief["theme"])
    if (rules := own.score_rules) is None:
        # The tables supply difficulty factors; LocalArknights records the per-floor score.
        layer_scores = (0, own.floor_two_score, 80, 150, 270, 400, 550, 650)
        floor_score = layer_scores[min(layer - 1, len(layer_scores) - 1)]
        step, battle, elite, boss, recruit, relic = 1, 10, 20, 30, 2, 5
    else:
        # A lost run has not passed the floor it ends on.
        passed = layer - (0 if brief["success"] else 1)
        floor_score = rules.floors[min(passed, len(rules.floors) - 1)]
        step, battle, elite, boss = rules.step, rules.battle, rules.elite, rules.boss
        recruit, relic = rules.recruit, rules.relic
    relic_count = max(0, len(record["relicList"]) - 1)
    detail = [
        [layer, floor_score],
        [record["cntArrivedNode"], record["cntArrivedNode"] * step],
        [record["cntBattleNormal"], record["cntBattleNormal"] * battle],
        [record["cntBattleElite"], record["cntBattleElite"] * elite],
        [record["cntBattleBoss"], record["cntBattleBoss"] * boss],
        [record["cntRecruitChar"], record["cntRecruitChar"] * recruit],
        [relic_count, relic_count * relic],
    ]
    score = int(sum(points for _, points in detail) * factor + 0.5)
    return detail, factor, score


def settle_roguelike(player_data):
    rogue = player_data["rlv2"]
    extra = player_data.extra_save.save_obj
    current = rogue["current"]
    pending = roguelike_pending(current, "GAME_SETTLE")
    if pending is None:
        return extra.get(LAST_SETTLEMENT, {"result": 1, "error": "No Integrated Strategies run to settle"})

    timestamp = int(faketime())
    run = extra.get(RUN_PROGRESS, {})
    result = pending["content"]["result"].copy()
    brief, record = result["brief"], result["record"]
    theme = roguelike_theme(brief["theme"])
    if not brief["band"]:
        brief["band"] = restore_roguelike_band(theme, current)
    detail, factor, score = score_roguelike(brief, record)
    progress = rogue["outer"][brief["theme"]]
    bp = progress["bp"]
    point_before = bp["point"]
    bp["point"] += score
    talent_points, talent_score_change = settle_roguelike_meta(player_data, brief, score)
    started = bool(len(current["map"]["zones"]))
    settled_ending = settle_roguelike_progress(
        theme,
        progress,
        brief,
        run.get("clearedStages", {}),
        started=started,
    )
    theme_id = brief["theme"]
    record_floors_passed(extra, brief, record, started=started)
    settle_seed(player_data, progress, brief, started=started)
    book_summary(player_data, theme_id, theme, record, run, settled_ending, started=started)
    settle_roguelike_bands(player_data, theme_id, theme, brief, record, current, started=started)
    relic_unlock.run_settled(player_data, theme_id, theme, brief, record, current, run, started=started)
    timed = theme_of(theme_id).timed_endings
    if brief["mode"] == "NORMAL" and settled_ending is not None and (timed is None or settled_ending in timed):
        times = extra.setdefault(NORMAL_ENDING_TIMES, {}).setdefault(theme_id, {})
        times[settled_ending] = max(times.get(settled_ending, 0), brief["endTs"])
    new_points = {"cnt": score, "from": point_before, "to": bp["point"]}
    opened, relic_points = [], None
    if per_relic := theme_of(theme_id).unlock_points:
        opened = relic_unlock.run_opened(player_data, theme_id, theme, brief, run)
        gain = per_relic * len(opened)
        relic_points = {"cnt": gain, "from": bp["point"], "to": bp["point"] + gain}
        bp["point"] = relic_points["to"]
    mission, mission_points, mission_growth = settle_roguelike_month_missions(
        player_data, brief, result, run, timestamp, started=started,
    )
    no_points = {"cnt": 0, "from": bp["point"], "to": bp["point"]}
    month_team = settle_month_team(
        player_data, theme, progress, brief, timestamp, started=started,
        actions=run.get("monthTeamActions", 0), bp_eligible=run.get(MONTH_TEAM_BP_ELIGIBLE),
    )
    if month_team is None:
        refresh_month_teams(theme_id, theme, progress, timestamp)
    challenge = None
    if preset := challenge_variant(brief):
        tasks = challenge_tasks(
            theme, preset, _task_facts(current, run), current["player"]["property"]["level"], brief["ending"] or None,
        )
        describe_challenge(brief, theme, tasks)
        challenge = settle_roguelike_challenge(player_data, theme, progress, brief, tasks)
    if started:
        record_archive(theme_id, theme, progress, run, current)
        if settled_ending is not None:
            settle_endbook(theme_id, theme, progress, settled_ending, current, run)
        record_roguelike_medal_run(player_data, theme, brief, run)
    if not typed_seed(brief):
        refresh_roguelike_medals(player_data, timestamp, theme_id)
    sp_operators = special_operator.run_settled(player_data, brief, record, run, score, started=started)
    summary = {
        "game": {
            "brief": brief, "record": record,
            "score": {
                "detail": detail, "scoreFactor": factor, "score": score, "buff": 1,
                "bp": new_points, "gp": talent_points, "gpChange": talent_score_change,
                "accumulation": [point_before, new_points["to"]],
            },
            "monthTeam": month_team, "challenge": challenge,
        },
        "outer": {
            "mission": mission,
            "missionBp": mission_points, "relicBp": relic_points or no_points, "totemBp": no_points,
            "fragmentBp": no_points, "copperBp": no_points, "scrapBp": no_points,
            "relicUnlock": opened, "totemUnlock": [], "fragmentUnlock": [],
            "copperUnlock": [], "scrapUnlock": [], "gp": mission_growth, "spOperatorInfo": sp_operators, "items": [],
        },
    }
    rogue["current"] = EMPTY_RUN.copy()
    extra.pop(RUN_PROGRESS, None)
    extra[LAST_SETTLEMENT] = summary
    return summary.copy()


def grant_roguelike_reward(player_data, milestone, items):
    kind, item_id = milestone["itemType"], milestone["itemID"]
    item = {"type": kind, "id": item_id, "count": milestone["itemCount"]}
    timestamp = int(faketime())
    if kind == "CHAR_SKIN":
        if not grant_opening_skin(player_data, item_id, timestamp):
            return
    elif kind == "CHAR":
        reward = award_opening_operator(player_data, item_id, timestamp)
        items.extend(reward["itemGet"])
    elif kind in ("PLAYER_AVATAR", "HOME_BACKGROUND", "HOME_THEME"):
        granted = grant_opening_cosmetic(player_data, kind, item_id, timestamp, source="roguelike")
        if granted is CosmeticGrantResult.INVALID:
            return
    elif not grant_battle_item(player_data, item):
        grant_mission_reward(player_data, item, items)
        return
    items.append(item)


def claim_roguelike_rewards(player_data, theme, reward_ids, purchase_cost=None):
    theme_config = roguelike_theme(theme)
    if theme_config is None:
        return {"items": []}

    bp = player_data["rlv2"]["outer"][theme]["bp"]
    point_before = bp["point"]
    purchased = purchase_cost is not None
    items = []
    for _, milestone in theme_config["milestones"]:
        reward_id = milestone["id"]
        if reward_id not in reward_ids or reward_id in bp["reward"]:
            continue
        shortage = milestone["tokenNum"] - bp["point"]
        if shortage > 0:
            if not purchased:
                continue
            if milestone["itemType"] == "CHAR_SKIN" and player_owns_skin(player_data, milestone["itemID"]):
                continue
            cost = (shortage + ROGUELIKE_BP_PER_DIAMOND - 1) // ROGUELIKE_BP_PER_DIAMOND
            status = player_data["status"]
            if purchase_cost != cost or min(status["androidDiamond"], status["iosDiamond"]) < cost:
                return {"result": 1, "error": "Invalid Integrated Strategies milestone purchase"}
            status["androidDiamond"] -= cost
            status["iosDiamond"] -= cost
            bp["point"] += cost * ROGUELIKE_BP_PER_DIAMOND
            sync_roguelike_talent_points(player_data, theme)
        grant_roguelike_reward(player_data, milestone, items)
        bp["reward"][reward_id] = 1
    if bp["point"] > point_before:
        refresh_roguelike_medals(player_data, int(faketime()), theme)
    return {"items": items}
