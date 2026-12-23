from collections import Counter
from decimal import Decimal

from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_reclamation_v3 import DAY_RESULT, ReclamationExpeditionError, _stage


TASK_SCORE = {"EASY": 100, "NORMAL": 200, "HARD": 300}
ENEMY_SCORE = {"NORMAL": 20, "ELITE": 50, "BOSS": 100}
SUBSTAGE_LIMITS = {"NORMAL": 1200, "ELITE": 2800, "BOSS": 3000}
POWER_SCORE = 50
LUCKY_PLANT = "sandbox_2_building_base_decoration_5"
# Local rule: a further lucky drop pays the building components of this much score.
LUCKY_SCORE = 500


def value_of(mapping, key):
    return mapping[key] if key in mapping else 0


def purchase_token_id(topic_id):
    return const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"][topic_id]["priceItemId"]


def _score_items(counts, rates, limits=None):
    if not isinstance(counts, dict):
        return {}
    result = {}
    for kind, rate in rates.items():
        count = counts.get(kind)
        if type(count) is not int or count <= 0:
            continue
        score = count * rate
        if limits and kind in limits:
            score = min(score, limits[kind])
        result[kind] = {"count": count, "score": score}
    return result


def _score(theme, current, config, run, battle, stage, snapshot):
    game = current["game"]
    difficulty_id = game["difficultyId"] or config["gameConst"]["defaultDifficultyId"]
    explore = stage["stageId"] in config["exploreStageData"]
    mode_id = run.get("modeId", theme["game"]["modeId"])
    if explore:
        factor = config["exploreStageDifficultyData"][difficulty_id]["difficultyFactor"]
    else:
        factor = config["modeDatas"][mode_id]["difficultyFactor"]
    statis = battle.get("statis")
    if not isinstance(statis, dict):
        statis = {}
    kills = snapshot.get("enemyDeathCountByLevel", statis.get("enemyKillByType"))
    tasks = statis.get("quest")
    if isinstance(kills, dict):
        # EnemyLevelType is serialized as an integer dictionary key by the client.
        kills = {
            kind: kills.get(str(tier), kills.get(tier, kills.get(kind)))
            for tier, kind in enumerate(ENEMY_SCORE)
        }
    # Validated questComplete IDs survive across days, including cumulative reports.
    if "medalTaskIds" in run:
        tasks = Counter()
        for key in run["medalTaskIds"]:
            if key not in config["taskData"]:
                raise ReclamationExpeditionError(f"Missing completed expedition task: {key}")
            tasks[config["taskData"][key]["difficulty"]] += 1
    enemy = _score_items(
        kills,
        ENEMY_SCORE,
        SUBSTAGE_LIMITS if stage["code"] == "RA-SUB-1" else None,
    )
    quest = _score_items(tasks, TASK_SCORE)
    power = int(game["power"])
    power_score = min(power, stage["targetPowerValue"]) * POWER_SCORE
    total = power_score + sum(row["score"] for row in [*quest.values(), *enemy.values()])
    return {
        "power": power, "powerScore": power_score, "quest": quest, "enemy": enemy,
        "difficultyId": difficulty_id, "scoreFactor": factor,
        "totalScore": int(Decimal(str(factor)) * total),
    }


def node_cleared(theme, node_id):
    nodes = theme["map"]["node"]
    return node_id in nodes and nodes[node_id]["state"] == 2


def project_world(theme, config):
    from .opening_reclamation_v3_progress import node_available

    world = config["mainMapData"]
    nodes = theme["map"]["node"]
    zones = theme["map"]["zone"]
    for zone_id, _ in world["zones"]:
        if zone_id not in zones:
            zones[zone_id] = {"defend": {"main": -1, "sub": []}}
    for node_id, node in world["nodes"]:
        if node_id not in nodes and node_available(theme, config, node):
            nodes[node_id] = {"state": 0}


def _credit_rewards(player, token, theme, config, amounts, remaining):
    item_table = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    constants = config["gameConst"]
    items = []
    for item_id, count in amounts:
        if count <= 0:
            continue
        kind = item_table[item_id]["itemType"]
        if kind == "BASECOIN":
            coins = theme["inventory"]["coin"]
            balance = value_of(coins, item_id)
            count = min(count, max(0, constants["baseCoinMax"] - balance))
            if count:
                coins[item_id] = balance + count
        elif kind == "TECHPOINT":
            tech = theme["tech"]
            spent = sum(
                config["developmentData"][tech_id]["tokenCost"]
                for _, tech_id in tech["unlock"] if tech_id in config["developmentData"]
            )
            count = min(count, max(0, constants["developmentPointsTotal"] - spent - tech["token"]))
            if count:
                tech["token"] += count
        elif kind == "CURRENCY":
            count = min(remaining, count)
            remaining -= count
            if count:
                inventory = player["inventory"]
                inventory[token] = value_of(inventory, token) + count
        if count:
            items.append({"id": item_id, "type": kind, "count": count})
    return items, remaining


def _scaled_rewards(values, score):
    return [(item_id, int(Decimal(str(rate)) * score)) for item_id, rate in values]


def _lucky_rewards(player, token, theme, config, metadata, drops, count, remaining):
    """The plant that only lucky drops give, once; building components of the stage for the other drops."""
    items = []
    if count and not metadata.get("luckyPlant"):
        traps = theme["inventory"]["trap"]
        traps[LUCKY_PLANT] = value_of(traps, LUCKY_PLANT) + 1
        metadata["luckyPlant"] = True
        kind = const_json_loader[SANDBOX_PERM_TABLE]["itemData"][LUCKY_PLANT]["itemType"]
        items.append({"id": LUCKY_PLANT, "type": kind, "count": 1})
        count -= 1
    gold = config["gameConst"]["basementGoldItemId"]
    amount = int(Decimal(str(value_of(drops["rewardNormalItems"], gold))) * LUCKY_SCORE * count)
    paid, _ = _credit_rewards(player, token, theme, config, [(gold, amount)], remaining)
    return items + paid


def _detail(current, stage, battle, run):
    game = current["game"]
    troop = current["troop"]
    bag = current["bag"]
    rooms = current["map"]
    unlock = set(rooms["unlockIndex"].copy())
    sub_stages = rooms["subStage"].copy()
    recorded_weather = run.get("weatherByDay", {})
    weather = [
        recorded_weather[str(day)] for day in range(1, game["day"] + 1) if str(day) in recorded_weather
    ]
    return {
        "nodeId": current["nodeId"], "bandId": current["band"]["id"],
        "settleTs": battle["finishedTs"], "duration": max(0, battle["finishedTs"] - game["openTs"]),
        "gameDay": game["day"], "weatherList": weather or [game["weather"]],
        "allSubStage": all(not part or index in unlock for index, part in enumerate(sub_stages)),
        "slots": troop["slots"].copy(), "chars": troop["chars"].copy(),
        "power": int(game["power"]), "powerTarget": stage["targetPowerValue"],
        "aesth": int(game["aesth"]), "pros": int(game["pros"]),
        "material": bag["material"].copy(), "relic": bag["relic"].copy(), "recipe": bag["recipe"].copy(),
    }


def _settlement_response(reply):
    # ItemBundle uses the global ItemType enum. The settlement view resolves V3 item kinds by ID.
    reward = reply["reward"].copy()
    for group in ("first", "score", "extra"):
        reward[group] = [{**item, "type": "SANDBOX_PERM"} for item in reward[group]]
    return {**reply, "reward": reward}


def settle_game(player, request, theme, summary, config, metadata):
    from .opening_reclamation_medals import record_opening_reclamation_expedition
    from .opening_reclamation_shop import reclamation_shop_issuance_remaining, reclamation_wallet
    from .opening_reclamation_v3_achievements import project_achievements, record_expedition_achievements
    from .opening_reclamation_v3_progress import project_base_progress, record_expedition

    current = theme["current"]
    if current is None and "settlement" in metadata:
        return _settlement_response(metadata["settlement"]["reply"])
    run = metadata.get("run", {})
    battle = run.get("lastBattle")
    if (
        current is None or current["state"] != DAY_RESULT or not battle or not battle["terminal"]
        or battle["day"] != current["game"]["day"] or current["save"] is None
    ):
        raise ReclamationExpeditionError("Expedition does not have a verified final result")

    stage = _stage(config, current)
    stage_id = stage["stageId"]
    if battle.get("stageId", stage_id) != stage_id:
        raise ReclamationExpeditionError("Expedition result belongs to another stage")
    stage_drops = config["stageDropData"]
    if stage_id not in stage_drops:
        raise ReclamationExpeditionError(f"Expedition reward data is missing: {stage_id}")
    drops = stage_drops[stage_id]

    node_id = current["nodeId"]
    snapshot = current["save"].copy()
    score = _score(theme, current, config, run, battle, stage, snapshot)
    detail = _detail(current, stage, battle, run)
    topic_id = request["topicId"]
    token = purchase_token_id(topic_id)
    remaining = reclamation_shop_issuance_remaining(
        player, topic_id, value_of(player["inventory"], token)
    )
    first = []
    earned = []
    extra = []
    if battle["success"] and not node_cleared(theme, node_id):
        first, remaining = _credit_rewards(
            player, token, theme, config, drops["rewardFirstItems"], remaining,
        )
    if not battle.get("giveUp"):
        earned, remaining = _credit_rewards(
            player, token, theme, config,
            _scaled_rewards(drops["rewardNormalItems"], score["totalScore"]), remaining,
        )
        extra, remaining = _credit_rewards(
            player, token, theme, config,
            _scaled_rewards(drops["rewardHardItems"], score["totalScore"]), remaining,
        )
        extra += _lucky_rewards(
            player, token, theme, config, metadata, drops, run.get("luckyDrops", 0), remaining,
        )
    reclamation_wallet(player, topic_id)
    record_opening_reclamation_expedition(player, topic_id, theme, config, stage, run, battle, score, snapshot)
    if battle["success"]:
        theme["map"]["node"][node_id]["state"] = 2
        project_world(theme, config)
    record_expedition(theme, config, metadata, current, battle, stage)
    project_base_progress(theme, config)
    project_achievements(theme, config)
    record_expedition_achievements(theme, config, metadata, current, stage, battle, score)
    reply = {
        "score": score, "reward": {"first": first, "score": earned, "extra": extra, "shopCoinMax": remaining == 0},
        "detail": detail,
    }
    metadata["settlement"] = {"battleId": battle["id"], "reply": reply}
    metadata.pop("run", None)
    theme["current"] = None
    summary["inCurrent"] = False
    return _settlement_response(reply)
