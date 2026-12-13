import json
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zlib import compress

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .helper import decode_battle_log
from .opening_drops import grant_battle_item
from .opening_roguelike_shop_event import is_shop_event
from .opening_mission import grant_mission_reward
from .opening_profile_cosmetics import CosmeticGrantResult, grant_opening_cosmetic
from .opening_roguelike_band_unlock import settle_opening_roguelike_bands
from .opening_roguelike_blackflow_endings import BLACKFLOW_ENDING_FLOOR, blackflow_ending_destination
from .opening_roguelike_blackflow_report import blackflow_sun_observation
from .opening_roguelike_challenge import (
    SAMI_MERCHANT,
    SAMI_TRAVELER,
    describe_opening_challenge,
    opening_challenge_tasks,
    opening_challenge_variant,
    settle_opening_roguelike_challenge,
)
from .opening_roguelike_meta import (
    settle_opening_roguelike_meta,
    sync_opening_roguelike_talent_points,
)
from .opening_roguelike_medals import record_opening_roguelike_medal_run, refresh_opening_roguelike_medals
from .opening_roguelike_mizuki_endings import MIZUKI_ASCENSION
from .opening_roguelike_month_mission import settle_opening_roguelike_month_missions
from .opening_roguelike_month_team import (
    MONTH_TEAM,
    MONTH_TEAM_BP_ELIGIBLE,
    project_opening_month_team_ending,
    refresh_opening_month_teams,
    settle_opening_month_team,
)
from .opening_roguelike_progress import (
    restore_opening_roguelike_band,
    settle_opening_roguelike_progress,
)
from .opening_roguelike_sarkaz_angel import sarkaz_angel_portal_context
from .opening_roguelike_yan_seventh_floor import ENDING as YAN_FIFTH_ENDING, FINALE_ZONE as YAN_FIFTH_ZONE
from .operator_reward import award_opening_operator
from .skin_reward import grant_opening_skin, player_owns_skin


RUN_PROGRESS = "opening_roguelike_run_progress"
LAST_SETTLEMENT = "opening_roguelike_last_settlement"
SAMI_LATE_ENDINGS = "samiLateEndings"
NORMAL_ENDING_TIMES = "opening_roguelike_normal_ending_ts"
SARKAZ_ANGEL = "sarkazAngel"
SARKAZ_LOTUS = "sarkazLotus"
SARKAZ_IMPECCABLE = "sarkazImpeccable"
ROGUELIKE_BP_PER_DIAMOND = 200
# These default endings omit their boss icon in the stock topic table.
DEFAULT_ENDING_BOSSES = {
    ("rogue_1", "boss_csphtm"): "ro_ending_1",
    ("rogue_6", "boss_cadejo"): "ro6_ending_1",
}


def opening_roguelike_theme(theme):
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    return details[theme] if theme in details else None


def opening_roguelike_boss_ending(theme, stage_id, preferred):
    config = opening_roguelike_theme(theme)
    stage = config["stages"][stage_id]
    boss = stage["specialNodeId"]
    if not stage["isBoss"] or boss is None:
        return None
    endings = [
        ending_id for ending_id, ending in config["endings"] if ending["bossIconId"] == boss
    ]
    if preferred in endings:
        return preferred
    return next(iter(endings), DEFAULT_ENDING_BOSSES.get((theme, boss)))


def begin_opening_roguelike_progress(player_data):
    extra = player_data.extra_save.save_obj
    extra.pop(RUN_PROGRESS, None)
    extra.pop(LAST_SETTLEMENT, None)


def record_opening_roguelike_visit(player_data, battle_type=None, kills=0, *, arrived=True):
    progress = player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
    if arrived:
        progress["cntArrivedNode"] = progress.get("cntArrivedNode", 0) + 1
    if battle_type is not None:
        progress[battle_type] = progress.get(battle_type, 0) + 1
        progress["cntKillEnemy"] = progress.get("cntKillEnemy", 0) + kills


def record_opening_roguelike_fact(player_data, kind, **values):
    progress = player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
    facts = progress.setdefault("facts", [])
    if kind == "floor_enter" and any(
        fact["kind"] == kind and fact["floor"] == values["floor"] for fact in facts
    ):
        return
    facts.append({"id": len(facts) + 1, "kind": kind, **values})


def opening_duel_observation(report, expected_seed):
    witness = report.get("journal", {}).get("duelWitness")
    if not isinstance(witness, dict):
        return None
    seed, selection, targets = witness.get("battleSeed"), witness.get("selection"), witness.get("targets")
    if type(seed) is not int or seed != expected_seed or not isinstance(selection, str) or not selection:
        return None
    if not isinstance(targets, list) or any(
        not isinstance(target, dict) or type(target.get("previewCol")) is not int
        or not isinstance(target.get("enemyId"), str) or not isinstance(target.get("outcome"), str)
        for target in targets
    ):
        return None
    return {"selection": selection, "targets": targets}


def opening_blackflow_sun_observation(metadata, expected_seed):
    observation = metadata.get("openingBlackflowSun")
    if not isinstance(observation, dict):
        return None
    seed, actor, alive = observation.get("battleSeed"), observation.get("actorId"), observation.get("alive")
    if (
        type(seed) is not int or seed != expected_seed or not isinstance(actor, str) or type(alive) is not bool
        or "skillId" not in observation or (
            observation["skillId"] is not None and not isinstance(observation["skillId"], str)
        )
    ):
        return None
    return {"actorId": actor, "alive": alive, "skillId": observation["skillId"]}


def opening_shadow_observation(report, expected_seed):
    witness = report["journal"]["shadowWitness"]
    if not isinstance(witness, dict):
        return None
    seed, enemy = witness.get("battleSeed"), witness.get("enemyId")
    outcome, hp = witness.get("outcome"), witness.get("remainingHpBp")
    if type(seed) is not int or seed != expected_seed or type(hp) is not int:
        return None
    return {"enemyId": enemy, "outcome": outcome, "remainingHpBp": hp}


def opening_roguelike_battle_result(
    player_data, payload, stage_id, *, duel_seed=None, sun_seed=None, shadow_seed=None,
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
        if duel_seed is not None:
            if "duelWitness" in report.get("journal", {}):
                if "battleLog" not in payload or metadata.get("stageId") != stage_id:
                    return None
                observation = opening_duel_observation(report, duel_seed)
                if observation is None:
                    return None
        elif sun_seed is not None and "battleLog" in payload and metadata.get("stageId") == stage_id:
            if "data" in payload:
                observation = blackflow_sun_observation(player_data, payload, stage_id, metadata, sun_seed)
            else:
                # Archived runs used an observation absent from native reports.
                progress = player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
                if progress.get("blackflowRules", {}).get("layoutVersion") != 2:
                    observation = opening_blackflow_sun_observation(metadata, sun_seed)
        elif shadow_seed is not None and "battleLog" in payload and "shadowWitness" in report["journal"]:
            if metadata.get("stageId") != stage_id:
                return None
            observation = opening_shadow_observation(report, shadow_seed)
            if observation is None:
                return None
        # Canonical input detects replays across equivalent ZIP encodings.
        canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
        return won, kills, remaining_hp, sha256(canonical).hexdigest(), observation
    except (BadZipFile, IndexError, KeyError, TypeError, ValueError):
        return None


def opening_roguelike_pending(current, kind):
    player = current["player"]
    if player is None:
        return None
    pending = player["pending"]
    if not len(pending):
        return None
    return pending[0] if pending[0]["type"] == kind or (kind == "SHOP" and is_shop_event(pending[0])) else None


def queue_opening_roguelike_settlement(player_data, ending=None):
    current = player_data["rlv2"]["current"]
    if opening_roguelike_pending(current, "GAME_SETTLE") is not None:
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
        theme = opening_roguelike_theme(game["theme"])
        outer = player_data["rlv2"]["outer"][game["theme"]]
        project_opening_month_team_ending(current, theme, outer, progress.get("monthTeamActions", 0))
    end_zone_id = f"zone_{level}"
    portal = sarkaz_angel_portal_context(progress.get(SARKAZ_ANGEL), zone_index=zone)
    if game["theme"] == "rogue_4" and portal is not None:
        level, end_zone_id = portal["floor"], portal["zoneId"]
    elif game["theme"] == "rogue_4" and progress.get("portalTrip", {}).get("zone") == zone:
        level, end_zone_id = progress["portalTrip"]["floor"], current["map"]["zones"][str(zone)]["id"]
    elif game["theme"] == "rogue_4" and (
        level == 6 and progress.get(SARKAZ_LOTUS, {}).get("phase") == "finale"
        or level in (6, 7) and progress.get(SARKAZ_IMPECCABLE, {}).get("phase") == "finale"
    ):
        end_zone_id = current["map"]["zones"][str(zone)]["id"]
    elif (
        game["theme"] == "rogue_5" and game["mode"] == "NORMAL" and game["modeGrade"] == 0
        and game["predefined"] is None and level in (6, 7) and ending in (None, YAN_FIFTH_ENDING)
    ):
        fifth = progress.get("yanRoute", {}).get("fifth")
        zones = current["map"]["zones"]
        if (
            fifth is not None and (fifth["floor"], fifth["zoneIndex"], fifth["zoneId"]) == (level, zone, YAN_FIFTH_ZONE)
            and str(zone) in zones and zones[str(zone)]["id"] == YAN_FIFTH_ZONE
        ):
            end_zone_id = zones[str(zone)]["id"]
    elif game["theme"] == "rogue_6" and level == BLACKFLOW_ENDING_FLOOR:
        if destination := blackflow_ending_destination(progress):
            end_zone_id = destination["zoneId"]
    elif game["theme"] == "rogue_2" and level == 6 and MIZUKI_ASCENSION in progress:
        end_zone_id = current["map"]["zones"][str(player["cursor"]["zone"])]["id"]
    elif game["theme"] == "rogue_3":
        destination = progress.get(SAMI_LATE_ENDINGS, {}).get("destination")
        if destination and destination["floor"] == level:
            end_zone_id = current["map"]["zones"][str(player["cursor"]["zone"])]["id"]
    band = progress.get("band")
    if band is None:
        band = restore_opening_roguelike_band(opening_roguelike_theme(game["theme"]), current)
    brief = {
        "level": level, "over": True, "success": int(success),
        "ending": ending or "",
        "theme": game["theme"], "mode": game["mode"], "modeGrade": game["modeGrade"],
        "predefined": game["predefined"], "band": band, "seed": "",
        "startTs": game["start"], "endTs": int(faketime()), "endZoneId": end_zone_id,
        "innerMission": False, "innerMissionProcess": [0, 1], "innerMissionProcessAddition": {},
        "endProperty": {
            "hp": prop["hp"]["current"], "gold": prop["gold"],
            "populationCost": prop["population"]["cost"], "populationMax": prop["population"]["max"],
            "vision": 0, "chaos": [],
        },
    }
    if preset := opening_challenge_variant(game, progress):
        theme = opening_roguelike_theme(game["theme"])
        tasks = opening_challenge_tasks(theme, preset, progress.get("facts", ()), prop["level"])
        describe_opening_challenge(brief, theme, tasks)
    recruits = [
        {"charId": char["charId"], "type": "CHAR"}
        for _, char in current["troop"]["chars"]
    ]
    relics = [relic["id"] for _, relic in current["inventory"]["relic"]]
    normal_battles = progress.get("cntBattleNormal", 0)
    elite_battles = progress.get("cntBattleElite", 0)
    boss_battles = progress.get("cntBattleBoss", 0)
    record = {
        "cntZone": level, "cntArrivedNode": progress.get("cntArrivedNode", 0),
        "cntBattle": normal_battles + elite_battles + boss_battles,
        "cntBattleNormal": normal_battles, "cntBattleElite": elite_battles, "cntBattleBoss": boss_battles,
        "cntRecruitChar": len(recruits), "cntUpgradeChar": 0, "cntKillEnemy": progress.get("cntKillEnemy", 0),
        "cntPassEnding": int(success), "relicList": relics, "troopChars": recruits, "zones": [],
    }
    detail = {
        "brief": brief, "troopChars": recruits, "zones": [],
        "initial": {
            "mode": game["mode"], "band": brief["band"], "relics": relics, "support": "",
            "supportMulti": [], "recruitSet": "", "recruits": recruits,
        },
    }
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


def score_opening_roguelike(brief, record):
    theme = opening_roguelike_theme(brief["theme"])
    factor = next(
        (entry["scoreFactor"] for _, entry in theme["difficulties"]
         if entry["modeDifficulty"] == brief["mode"] and entry["grade"] == brief["modeGrade"]),
        1,
    )
    if brief["mode"] not in ("NORMAL", "EASY") or brief["predefined"]:
        factor = 0
    layer = record["cntZone"]
    # The tables supply difficulty factors; LocalArknights records the per-floor score.
    layer_scores = (0, 40 if brief["theme"] == "rogue_6" else 30, 80, 150, 270, 400, 550, 650)
    relic_count = max(0, len(record["relicList"]) - 1)
    detail = [
        [layer, layer_scores[min(layer - 1, len(layer_scores) - 1)]],
        [record["cntArrivedNode"], record["cntArrivedNode"]],
        [record["cntBattleNormal"], record["cntBattleNormal"] * 10],
        [record["cntBattleElite"], record["cntBattleElite"] * 20],
        [record["cntBattleBoss"], record["cntBattleBoss"] * 30],
        [record["cntRecruitChar"], record["cntRecruitChar"] * 2],
        [relic_count, relic_count * 5],
    ]
    score = int(sum(points for _, points in detail) * factor + 0.5)
    return detail, factor, score


def settle_opening_roguelike(player_data):
    rogue = player_data["rlv2"]
    extra = player_data.extra_save.save_obj
    current = rogue["current"]
    pending = opening_roguelike_pending(current, "GAME_SETTLE")
    if pending is None:
        return extra.get(LAST_SETTLEMENT, {"result": 1, "error": "No Integrated Strategies run to settle"})

    timestamp = int(faketime())
    run = extra.get(RUN_PROGRESS, {})
    result = pending["content"]["result"].copy()
    brief, record = result["brief"], result["record"]
    theme = opening_roguelike_theme(brief["theme"])
    if not brief["band"]:
        brief["band"] = restore_opening_roguelike_band(theme, current)
    detail, factor, score = score_opening_roguelike(brief, record)
    progress = rogue["outer"][brief["theme"]]
    bp = progress["bp"]
    point_before = bp["point"]
    bp["point"] += score
    talent_points, talent_score_change = settle_opening_roguelike_meta(player_data, brief, score)
    started = bool(len(current["map"]["zones"]))
    settled_ending = settle_opening_roguelike_progress(
        theme,
        progress,
        brief,
        run.get("clearedStages", {}),
        started=started,
    )
    theme_id = brief["theme"]
    settle_opening_roguelike_bands(player_data, theme_id, theme, brief, record, current, started=started)
    if brief["mode"] == "NORMAL" and settled_ending is not None and (
        theme_id == "rogue_4" or (
            theme_id == "rogue_3" and settled_ending in (
                "ro3_ending_1", "ro3_ending_2", "ro3_ending_3", "ro3_ending_4",
            )
        ) or (
            theme_id == "rogue_5" and settled_ending in (
                "ro5_ending_1", "ro5_ending_2", "ro5_ending_3", "ro5_ending_4", "ro5_ending_5",
            )
        ) or (
            theme_id == "rogue_6" and settled_ending in (
                "ro6_ending_1", "ro6_ending_2", "ro6_ending_3", "ro6_ending_4",
            )
        )
    ):
        times = extra.setdefault(NORMAL_ENDING_TIMES, {}).setdefault(theme_id, {})
        times[settled_ending] = max(times.get(settled_ending, 0), brief["endTs"])
    new_points = {"cnt": score, "from": point_before, "to": bp["point"]}
    mission, mission_points, mission_growth = settle_opening_roguelike_month_missions(
        player_data, brief, result, run, timestamp,
    )
    no_points = {"cnt": 0, "from": bp["point"], "to": bp["point"]}
    month_team = settle_opening_month_team(
        player_data, theme, progress, brief, timestamp, started=started,
        actions=run.get("monthTeamActions", 0), bp_eligible=run.get(MONTH_TEAM_BP_ELIGIBLE),
    )
    if month_team is None:
        refresh_opening_month_teams(theme_id, theme, progress, timestamp)
    challenge = None
    if preset := opening_challenge_variant(brief, run):
        tasks = opening_challenge_tasks(
            theme, preset, run.get("facts", ()), current["player"]["property"]["level"],
        )
        describe_opening_challenge(brief, theme, tasks)
        challenge = settle_opening_roguelike_challenge(player_data, theme, progress, brief, tasks)
    elif brief["mode"] == "CHALLENGE" and brief["predefined"] in (SAMI_MERCHANT, SAMI_TRAVELER):
        brief.update(innerMission=False, innerMissionProcess=[0, 1], innerMissionProcessAddition={})
    if started:
        record_opening_roguelike_medal_run(player_data, theme, progress, brief, record, run)
    refresh_opening_roguelike_medals(player_data, timestamp, theme_id)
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
            "missionBp": mission_points, "relicBp": no_points, "totemBp": no_points,
            "fragmentBp": no_points, "copperBp": no_points, "scrapBp": no_points,
            "relicUnlock": [], "totemUnlock": [], "fragmentUnlock": [],
            "copperUnlock": [], "scrapUnlock": [], "gp": mission_growth, "spOperatorInfo": [], "items": [],
        },
    }
    rogue["current"] = {
        "player": None, "map": None, "troop": None, "inventory": None,
        "game": None, "buff": None, "module": None, "record": None,
    }
    extra.pop(RUN_PROGRESS, None)
    extra[LAST_SETTLEMENT] = summary
    return summary.copy()


def grant_opening_roguelike_reward(player_data, milestone, items):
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


def claim_opening_roguelike_rewards(player_data, theme, reward_ids, purchase_cost=None):
    theme_config = opening_roguelike_theme(theme)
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
            sync_opening_roguelike_talent_points(player_data, theme)
        grant_opening_roguelike_reward(player_data, milestone, items)
        bp["reward"][reward_id] = 1
    if bp["point"] > point_before:
        refresh_opening_roguelike_medals(player_data, int(faketime()), theme)
    return {"items": items}
