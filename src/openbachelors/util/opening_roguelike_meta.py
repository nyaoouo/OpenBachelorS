from collections import Counter

from ..const.filepath import RLV2_DATA, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_roguelike_band_unlock import refresh_opening_roguelike_bands
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_phantom_mizuki_squads import squad_buff_fields
from .opening_roguelike_shop_event import is_shop_event, shop_content


RUN_TALENTS = "opening_roguelike_talents"
BLACKFLOW_LIFE_GAME = "blackflowLifeGame"
BLACKFLOW_WINGS = "rogue_6_outbuff_37"
BLACKFLOW_EYE = "rogue_6_outbuff_9"
BLACKFLOW_FOREHEAD = "rogue_6_outbuff_11"
BLACKFLOW_SPINE = "rogue_6_outbuff_10"
BLACKFLOW_TONGUE = "rogue_6_outbuff_60"
BANK_WITHDRAWN = "opening_roguelike_bank_withdrawn"
BLACKFLOW_MAX_WITHDRAW_COST = 7
BATTLE_ATTRIBUTES = {
    "display_bat_attack": "atk",
    "display_bat_def": "def",
    "display_bat_max_hp": "max_hp",
}
DIFFICULTY_REWARDS = {
    "gold": "display_gold",
    "hp": "display_hp",
    "shield": "display_pro",
    "population": "display_population",
}


def _topic_table():
    return const_json_loader[ROGUELIKE_TOPIC_TABLE]


def _theme_config(theme):
    return _topic_table()["details"][theme]


def _talent_config(theme):
    config = _topic_table()["customizeData"][theme]
    return config["commonDevelopment"] if "commonDevelopment" in config else config


def _bank_reward_progress(bank, theme):
    config = _theme_config(theme)
    count = (
        bank["totalPut"]
        if config["gameConst"]["bankRewardCountType"] == "TOTAL_SUM"
        else bank["record"]
    )
    for _, reward in config["bankRewards"]:
        reward_id = reward["rewardId"]
        if count >= reward["unlockGoldCnt"] and (
            reward_id not in bank["reward"] or not bank["reward"][reward_id]
        ):
            bank["reward"][reward_id] = 1


def _talent_point_ratio(theme):
    return int(_topic_table()["constant"]["outerBuffTokenRatio"]) if theme == "rogue_1" else 200


def _talent_point_cap(theme):
    return _theme_config(theme)["detailConst"]["outerBuffTokenSum"]


def _sync_talent_points(theme, progress):
    buff = progress["buff"]
    count = progress["bp"]["point"] if theme == "rogue_1" else buff["score"]
    points = min(count // _talent_point_ratio(theme), _talent_point_cap(theme))
    points = max(points, buff["pointCost"])
    if points > buff["pointOwned"]:
        buff["pointOwned"] = points


def sync_opening_roguelike_talent_points(player_data, theme):
    _sync_talent_points(theme, player_data["rlv2"]["outer"][theme])


def initialize_opening_roguelike_meta(theme, progress):
    if "bank" not in progress:
        progress["bank"] = {}
    bank = progress["bank"]
    for key, value in {"show": True, "current": 0, "reward": {}}.items():
        if key not in bank:
            bank[key] = value
    if "record" not in bank or bank["record"] < bank["current"]:
        bank["record"] = bank["current"]
    if "totalPut" not in bank:
        bank["totalPut"] = bank["record"]
    _bank_reward_progress(bank, theme)

    if "buff" not in progress:
        progress["buff"] = {}
    buff = progress["buff"]
    for key, value in {"pointCost": 0, "score": 0, "unlocked": {}}.items():
        if key not in buff:
            buff[key] = value
    if "pointOwned" not in buff:
        buff["pointOwned"] = 0
        _sync_talent_points(theme, progress)


def _bank_fields(current, theme, bank, withdrawal, *, shop=None):
    if shop is not None and "id" in shop and shop["id"].startswith("blackflow_scrap_"):
        return {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1}
    withdrawn, shop_key = withdrawal
    cost = min(withdrawn + 1, BLACKFLOW_MAX_WITHDRAW_COST) if shop_key is not None else 1
    game = current["game"]
    config = _theme_config(theme)
    constants = config["gameConst"]
    open_bank = bank["show"] and game["mode"] == "NORMAL" and not game["predefined"]
    can_withdraw = any(
        reward["rewardType"] == "UNLOCK_WITHDRAW"
        and reward["rewardId"] in bank["reward"]
        and bank["reward"][reward["rewardId"]]
        for _, reward in config["bankRewards"]
    )
    limit = constants["bankDrawLimit"]
    return {
        "open": open_bank,
        "canPut": (
            open_bank and bank["current"] < constants["bankMaxGold"]
            and current["player"]["property"]["gold"] > 0
        ),
        "canWithdraw": (
            open_bank and can_withdraw and bank["current"] >= cost
            and (not limit or withdrawn < limit)
        ),
        "withdraw": withdrawn,
        "cost": cost,
    }


def opening_roguelike_shop_bank(player_data, theme):
    rogue = player_data["rlv2"]
    progress = rogue["outer"][theme]
    initialize_opening_roguelike_meta(theme, progress)
    current = rogue["current"]
    return _bank_fields(current, theme, progress["bank"], _bank_withdrawal(player_data, current))


def _open_shop(current):
    player = current["player"]
    if current["game"] is None or player is None or player["state"] != "PENDING":
        return None
    pending = player["pending"]
    if not len(pending) or not is_shop_event(pending[0]):
        return None
    shop = shop_content(pending[0])
    return None if "_done" in shop and shop["_done"] else shop


def _bank_withdrawal(player_data, current, shop=None):
    bank = shop["bank"] if shop is not None and "bank" in shop else {}
    fallback = bank["withdraw"] if "withdraw" in bank else 0
    withdrawn = player_data.extra_save.save_obj.get(BANK_WITHDRAWN, fallback)
    if not isinstance(withdrawn, dict):
        return withdrawn, None
    cursor = current["player"]["cursor"]
    position = cursor["position"]
    shop_key = f"{cursor['zone']}:{position['x']}:{position['y']}"
    return withdrawn.get(shop_key, 0), shop_key


def _write_shop_bank(player, fields):
    pending = player["pending"].copy()
    shop_content(pending[0]).setdefault("bank", {}).update(fields)
    player["pending"] = pending


def refresh_opening_roguelike_shop_bank(player_data):
    rogue = player_data["rlv2"]
    current = rogue["current"]
    shop = _open_shop(current)
    if shop is None:
        return
    theme = current["game"]["theme"]
    bank = rogue["outer"][theme]["bank"]
    fields = _bank_fields(current, theme, bank, _bank_withdrawal(player_data, current, shop), shop=shop)
    existing = shop["bank"] if "bank" in shop else {}
    if any(key not in existing or existing[key] != value for key, value in fields.items()):
        _write_shop_bank(current["player"], fields)


def transfer_opening_roguelike_gold(player_data, deposit):
    rogue = player_data["rlv2"]
    current = rogue["current"]
    player = current["player"]
    shop = _open_shop(current)
    if shop is None:
        return {"result": 1, "error": "Integrated Strategies bank requires an open shop"}

    theme = current["game"]["theme"]
    progress = rogue["outer"][theme]
    bank = progress["bank"]
    withdrawal = _bank_withdrawal(player_data, current, shop)
    fields = _bank_fields(current, theme, bank, withdrawal, shop=shop)
    prop = player["property"]
    if deposit:
        if not fields["canPut"]:
            return {"result": 1, "error": "Integrated Strategies bank cannot accept a deposit"}
        bank["current"] += 1
        bank["totalPut"] += 1
        bank["record"] = max(bank["record"], bank["current"])
        prop["gold"] -= 1
        player["status"]["bankPut"] += 1
        _bank_reward_progress(bank, theme)
    else:
        if not fields["canWithdraw"]:
            return {"result": 1, "error": "Integrated Strategies bank cannot make a withdrawal"}
        bank["current"] -= fields["cost"]
        prop["gold"] += 1
        withdrawn, shop_key = withdrawal
        withdrawn += 1
        extra = player_data.extra_save.save_obj
        if shop_key is None:
            extra[BANK_WITHDRAWN] = withdrawn
        else:
            extra[BANK_WITHDRAWN][shop_key] = withdrawn
        withdrawal = (withdrawn, shop_key)
    _write_shop_bank(player, _bank_fields(current, theme, bank, withdrawal))
    return {}


def unlock_opening_roguelike_talent(player_data, theme, talent_id):
    table = _topic_table()
    if theme not in table["details"] or theme not in player_data["rlv2"]["outer"]:
        return {"result": 1, "error": "Unknown Integrated Strategies theme"}
    config = _talent_config(theme)
    if talent_id not in config["developments"]:
        return {"result": 1, "error": "Unknown Integrated Strategies talent"}
    talent = config["developments"][talent_id]
    progress = player_data["rlv2"]["outer"][theme]
    buff = progress["buff"]
    unlocked = buff["unlocked"]
    if talent_id in unlocked and unlocked[talent_id]:
        return {}
    detail = _theme_config(theme)
    enroll = talent["enrollId"] if "enrollId" in talent else None
    if enroll and detail["enrolls"][enroll]["enrollTime"] > faketime():
        return {"result": 1, "error": "Integrated Strategies talent is not yet available"}

    parents = [parent in unlocked and unlocked[parent] for _, parent in talent["frontNodeId"]]
    if parents and not (
        all(parents) if detail["detailConst"]["needAllFrontNode"] else any(parents)
    ):
        return {"result": 1, "error": "Integrated Strategies talent prerequisites are not met"}
    if talent["nodeType"] == "DIFFICULTY":
        minimum = config["developmentsDifficultyNodeInfos"][talent_id]["enableGrade"]
        grades = progress["collect"]["modeGrade"]["NORMAL"]
        if not any(int(grade) >= minimum and row["state"] >= 2 for grade, row in grades):
            return {"result": 1, "error": "Integrated Strategies talent requires a higher difficulty"}
    cost = talent["tokenCost"]
    if buff["pointOwned"] - buff["pointCost"] < cost:
        return {"result": 1, "error": "Not enough Integrated Strategies talent points"}
    unlocked[talent_id] = 1
    if cost:
        buff["pointCost"] += cost
    refresh_opening_roguelike_bands(player_data, theme, detail)
    return {}


def _add_difficulty_talent(values, theme, minimum):
    # The topic table sets the difficulty gate. Numeric effects are in the existing run data.
    config = const_json_loader[RLV2_DATA]["conditional_init_buff_lst"]
    grade = str(minimum)
    if theme not in config or grade not in config[theme]:
        return
    for _, effect in config[theme][grade]:
        kind = effect["key"]
        data = {row["key"]: row for _, row in effect["blackboard"]}
        if kind == "char_attribute_mul":
            for display, attribute in BATTLE_ATTRIBUTES.items():
                if attribute in data:
                    values[display] += round(data[attribute]["value"] * 100)
        elif kind == "immediate_reward":
            reward_id = data["id"]["valueStr"]
            for suffix, display in DIFFICULTY_REWARDS.items():
                if reward_id == f"{theme}_{suffix}":
                    values[display] += data["count"]["value"]
                    break
        elif kind == "up_reward" and data["id"]["valueStr"] == f"{theme}_exp":
            if data["mask"]["valueStr"] == "battle":
                values["display_exp"] += round(data["up"]["value"] * 100)
        elif kind == "bp_reward_increase":
            values["display_grow_point"] += data["value"]["value"]


def _applied_talents(player_data, theme, game):
    """(id, definition, difficulty gate or None) of each unlocked talent in force for this run."""
    if game["mode"] == "MONTH_TEAM":
        if theme == "rogue_1":
            return
    elif game["mode"] not in ("NORMAL", "EASY") or game["predefined"]:
        return
    progress = player_data["rlv2"]["outer"][theme]
    config = _talent_config(theme)
    talents = config["developments"]
    for talent_id, unlocked in progress["buff"]["unlocked"]:
        if not unlocked or talent_id not in talents:
            continue
        talent = talents[talent_id]
        minimum = None
        if talent["nodeType"] == "DIFFICULTY":
            minimum = config["developmentsDifficultyNodeInfos"][talent_id]["enableGrade"]
            if game["modeGrade"] < minimum:
                continue
        yield talent_id, talent, minimum


def opening_roguelike_talent_ids(player_data, theme, game):
    return {talent_id for talent_id, _, _ in _applied_talents(player_data, theme, game)}


def _talent_values(player_data, theme, game):
    values = Counter()
    for _, talent, minimum in _applied_talents(player_data, theme, game):
        if minimum is not None:
            _add_difficulty_talent(values, theme, minimum)
        for _, effect in talent["buffDisplayInfo"]:
            values[effect["displayType"]] += effect["displayNum"]
    return dict(values)


def opening_blackflow_life_game_snapshot(unlocked, grade=0):
    config = _talent_config("rogue_6")
    gates = config["developmentsDifficultyNodeInfos"]
    return [
        node_id for node_id, node in config["developments"]
        if node_id in unlocked and unlocked[node_id] and node["nodeType"] in ("KEY", "DIFFICULTY")
        and (node["nodeType"] != "DIFFICULTY" or grade >= gates[node_id]["enableGrade"])
    ]


def has_opening_blackflow_life_game_node(progress, node_id):
    return node_id in progress.get(BLACKFLOW_LIFE_GAME, ())


def blackflow_extra_shop_slots(run):
    if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2:
        return 0
    return 2 if has_opening_blackflow_life_game_node(run, "rogue_6_difficulty_2") else 0


def blackflow_starting_seeds(run):
    if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2:
        return 0
    return sum(
        has_opening_blackflow_life_game_node(run, node)
        for node in ("rogue_6_outbuff_25", "rogue_6_outbuff_35")
    )


def apply_blackflow_zone_change(current, run, previous_zone, *, via_exit):
    rules = run.get(BLACKFLOW_RULES, {})
    if rules.get("layoutVersion") != 2 or current["game"]["mode"] != "NORMAL":
        return
    player = current["player"]
    destination = player["cursor"]["zone"]
    if destination == previous_zone or destination in rules.get("enteredZones", ()):
        return
    rules.setdefault("enteredZones", []).append(destination)
    prop = player["property"]
    if current["game"]["modeGrade"] >= 9:
        # zone_into_cost_ratio is 0.1. Round the cost down like other local Blackflow ingot adjustments.
        prop["gold"] -= prop["gold"] // 10
    if via_exit and has_opening_blackflow_life_game_node(run, "rogue_6_difficulty_3"):
        from .opening_roguelike_items import apply_run_resource

        apply_run_resource(prop, "HPMAX", 2)


def apply_blackflow_squad_battle_reward(current, run, earn):
    if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2:
        return
    theme = _theme_config("rogue_6")
    prop = current["player"]["property"]
    for fields in squad_buff_fields(theme, current, "battle_extra_reward"):
        if fields["id"]["valueStr"] == "rogue_6_hp":
            hp = prop["hp"]
            healed = min(int(fields["count"]["value"]), max(0, hp["max"] - hp["current"]))
            hp["current"] += healed
            earn["hp"] += healed
    for fields in squad_buff_fields(theme, current, "battle_extra_drop"):
        if fields["id"]["valueStr"] == "rogue_6_shield" and prop["shield"] < fields["has_less"]["value"]:
            gained = int(fields["count"]["value"])
            prop["shield"] += gained
            earn["shield"] += gained


def apply_opening_roguelike_talents(player_data, theme, run):
    values = _talent_values(player_data, theme, run["game"])
    extra = player_data.extra_save.save_obj
    extra[RUN_TALENTS] = values
    extra.pop(BANK_WITHDRAWN, None)
    if theme == "rogue_6" and run["game"]["mode"] == "NORMAL" and not run["game"]["predefined"]:
        # Only new ordinary Blackflow runs use counts keyed by shop.
        extra[BANK_WITHDRAWN] = {}
    prop = run["player"]["property"]
    prop["gold"] += values.get("display_gold", 0)
    prop["hp"]["current"] += values.get("display_hp", 0)
    prop["hp"]["max"] += values.get("display_hp", 0)
    prop["shield"] += values.get("display_pro", 0)
    prop["capacity"] += values.get("display_squad_capacity", 0)
    run["buff"]["tmpHP"] += values.get("display_temp_hp", 0)
    population = values.get("display_population", 0)
    if population:
        prop["population"]["max"] += population


def has_opening_roguelike_talents(player_data):
    return RUN_TALENTS in player_data.extra_save.save_obj


def opening_roguelike_talent_buffs(player_data, theme):
    if player_data["rlv2"]["current"]["game"]["theme"] != theme:
        return []
    values = player_data.extra_save.save_obj.get(RUN_TALENTS, {})
    buffs = [
        {"key": "char_attribute_mul", "blackboard": [{"key": attribute, "value": values[key] / 100}]}
        for key, attribute in BATTLE_ATTRIBUTES.items() if values.get(key)
    ]
    if values.get("display_bat_char_limit"):
        buffs.append({
            "key": "level_char_limit_add",
            "blackboard": [{"key": "value", "value": values["display_bat_char_limit"]}],
        })
    if values.get("display_temp_hp"):
        buffs.append({
            "key": "level_life_point_add",
            "blackboard": [{"key": "value", "value": values["display_temp_hp"]}],
        })
    return buffs


def opening_roguelike_experience_gain(player_data, experience):
    values = player_data.extra_save.save_obj.get(RUN_TALENTS, {})
    bonus = values.get("display_exp", 0) / 100
    current = player_data["rlv2"]["current"]
    game = current["game"]
    theme = game["theme"]
    if theme in ("rogue_1", "rogue_2"):
        bonus += sum(
            fields["up"]["value"]
            for fields in squad_buff_fields(_theme_config(theme), current, "up_reward")
            if fields["id"]["valueStr"] == f"{theme}_exp" and fields["mask"]["valueStr"] == "battle"
        )
    elif (
        theme == "rogue_6" and game["mode"] == "NORMAL"
        and ("predefined" not in game or game["predefined"] is None)
    ):
        badge = "rogue_6_relic_legacy_92"
        if any(item["id"] == badge for _, item in current["inventory"]["relic"]):
            for _, buff in _theme_config(theme)["relics"][badge]["buffs"]:
                if buff["key"] != "up_reward":
                    continue
                fields = {field["key"]: field for _, field in buff["blackboard"]}
                if fields["id"]["valueStr"] == "rogue_6_exp" and fields["mask"]["valueStr"] == "battle":
                    bonus += fields["up"]["value"]
    return int(experience * (1 + bonus) + 0.5)


def _blackflow_ending_deposit(extra, progress, ending):
    from .opening_roguelike import RUN_PROGRESS

    run = extra.get(RUN_PROGRESS, {})
    if run.get(BLACKFLOW_RULES, {}).get("layoutVersion") != 2:
        return
    theme = _theme_config("rogue_6")
    if ending not in theme["endings"]:
        return
    nodes = _talent_config("rogue_6")["developments"]
    count = sum(
        node in nodes and nodes[node]["buffName"] == "瘤胃"
        for node in run.get(BLACKFLOW_LIFE_GAME, ())
    )
    if not count:
        return
    # Each unlocked node credits the balance. Only manual investments count toward TOTAL_SUM.
    bank = progress["bank"]
    limit = theme["gameConst"]["bankMaxGold"]
    if bank["current"] < limit:
        bank["current"] = min(limit, bank["current"] + 5 * count)
        bank["record"] = max(bank["record"], bank["current"])


def settle_opening_roguelike_meta(player_data, brief, score):
    theme = brief["theme"]
    progress = player_data["rlv2"]["outer"][theme]
    buff = progress["buff"]
    score_before = buff["score"]
    points_before = buff["pointOwned"]
    extra = player_data.extra_save.save_obj
    had_talent_snapshot = RUN_TALENTS in extra
    values = extra.pop(RUN_TALENTS, {})
    extra.pop(BANK_WITHDRAWN, None)
    if score > 0:
        growth = int(score * (1 + values.get("display_grow_point", 0) / 100) + 0.5)
        cap = _talent_point_cap(theme) * _talent_point_ratio(theme)
        score_after = min(score_before + growth, cap)
        if score_after > score_before:
            buff["score"] = score_after
        _sync_talent_points(theme, progress)

    if brief["success"] and brief["mode"] == "NORMAL" and not brief["predefined"]:
        if theme == "rogue_6" and had_talent_snapshot:
            _blackflow_ending_deposit(extra, progress, brief["ending"])
        grade = brief["modeGrade"]
        grades = progress["collect"]["modeGrade"]["NORMAL"]
        grade_id = str(grade)
        state = grades[grade_id]["state"] if grade_id in grades else 0
        grades[grade_id] = {"state": max(state, 2), "progress": [1, 1]}
        next_grade = str(grade + 1)
        if any(
            row["modeDifficulty"] == "NORMAL" and row["grade"] == grade + 1
            for _, row in _theme_config(theme)["difficulties"]
        ) and (next_grade not in grades or grades[next_grade]["state"] < 2):
            grades[next_grade] = {"state": 2, "progress": [0, 1]}
    return buff["pointOwned"] - points_before, [score_before, buff["score"]]
