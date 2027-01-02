from collections import Counter

from ...const.filepath import RLV2_DATA, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ..run_economy import economy_values, floor_value
from .bank_rewards import BANK_FRESH, bank_reward_works
from .squad_unlock import refresh_roguelike_bands
from .battle_pay import talent_experience_factor
from .progress import ORDINARY_MODES, season_rules
from .relics import raised_battle_experience
from .seed_mode import typed_seed
from .shop import is_shop_event, shop_content
from . import THEMES, run_catalog, theme_of


RUN_TALENTS = "opening_roguelike_talents"
BANK_WITHDRAWN = "opening_roguelike_bank_withdrawn"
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
    return run_catalog(_topic_table(), theme)[0]


def _talent_config(theme):
    config = _topic_table()["customizeData"][theme]
    return config["commonDevelopment"] if "commonDevelopment" in config else config


def _bank_reward_progress(bank, theme):
    """Unlock the rewards which the investment has reached; returns the new ones."""
    config = _theme_config(theme)
    count = (
        bank["totalPut"]
        if config["gameConst"]["bankRewardCountType"] == "TOTAL_SUM"
        else bank["record"]
    )
    unlocked = []
    for _, reward in config["bankRewards"]:
        reward_id = reward["rewardId"]
        if count >= reward["unlockGoldCnt"] and (
            reward_id not in bank["reward"] or not bank["reward"][reward_id]
        ):
            bank["reward"][reward_id] = 1
            unlocked.append(reward_id)
    return unlocked


def _talent_point_ratio(theme):
    own = theme_of(theme)
    if own.talent_point_ratio is not None:
        return own.talent_point_ratio
    return int(_topic_table()["constant"]["outerBuffTokenRatio"]) if own.talents_from_level else 200


def _talent_point_cap(theme):
    return _theme_config(theme)["detailConst"]["outerBuffTokenSum"]


def _sync_talent_points(theme, progress):
    buff = progress["buff"]
    count = progress["bp"]["point"] if theme_of(theme).talents_from_level else buff["score"]
    points = min(count // _talent_point_ratio(theme), _talent_point_cap(theme))
    points = max(points, buff["pointCost"])
    if points > buff["pointOwned"]:
        buff["pointOwned"] = points


def sync_roguelike_talent_points(player_data, theme):
    _sync_talent_points(theme, player_data["rlv2"]["outer"][theme])


def finished_talents(theme, timestamp):
    """The talent record of an account which holds every released talent."""
    enrolls = _theme_config(theme)["enrolls"]
    released = {
        talent_id: talent for talent_id, talent in _talent_config(theme)["developments"]
        if not ("enrollId" in talent and talent["enrollId"]
                and enrolls[talent["enrollId"]]["enrollTime"] > timestamp)
    }
    cap = _talent_point_cap(theme)
    buff = {
        "unlocked": dict.fromkeys(released, 1), "pointOwned": cap,
        "pointCost": sum(talent["tokenCost"] for talent in released.values()),
    }
    if not theme_of(theme).talents_from_level:
        buff["score"] = cap * _talent_point_ratio(theme)
    return buff


def initialize_roguelike_meta(theme, progress):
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


def _bank_fields(player_data, current, theme, bank, withdrawal, *, shop=None):
    if shop is not None and any(closed(shop) for closed in THEMES.hooks("bank_closed")):
        return {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1}
    withdrawn, shop_key = withdrawal
    game = current["game"]
    config = _theme_config(theme)
    constants = config["gameConst"]
    # Read by season: the bank is also refreshed outside a run's requests.
    limit, costs = constants["bankDrawLimit"], economy_values("rlv2", theme)["bank.withdraw_costs"]
    highest_cost = costs[-1]
    if (terms := theme_of(theme).bank_terms) is not None:
        limit, highest_cost = terms(current)
    cost = min(floor_value(costs, withdrawn + 1), highest_cost) if shop_key is not None else 1
    condition = theme_of(theme).bank_condition
    appeared, broken = condition(player_data) if condition is not None else (True, False)
    open_bank = appeared and bank["show"] and game["mode"] in ORDINARY_MODES and not game["predefined"]
    can_withdraw = any(
        reward["rewardType"] == "UNLOCK_WITHDRAW" and bank_reward_works(player_data, bank, reward["rewardId"])
        for _, reward in config["bankRewards"]
    )
    return {
        "open": open_bank,
        # False shows the page of a breakdown; the client itself stops a deposit without ingots or into a full bank.
        "canPut": open_bank and not broken,
        "canWithdraw": (
            open_bank and can_withdraw and bank["current"] >= cost
            and (not limit or withdrawn < limit)
        ),
        "withdraw": withdrawn,
        "cost": cost,
        **({"withdrawLimit": limit} if terms is not None else {}),
    }


def roguelike_shop_bank(player_data, theme, *, shop=None):
    rogue = player_data["rlv2"]
    progress = rogue["outer"][theme]
    initialize_roguelike_meta(theme, progress)
    current = rogue["current"]
    withdrawal = _bank_withdrawal(player_data, current)
    return _bank_fields(player_data, current, theme, progress["bank"], withdrawal, shop=shop)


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


def refresh_roguelike_shop_bank(player_data):
    rogue = player_data["rlv2"]
    current = rogue["current"]
    shop = _open_shop(current)
    if shop is None:
        return
    theme = current["game"]["theme"]
    bank = rogue["outer"][theme]["bank"]
    withdrawal = _bank_withdrawal(player_data, current, shop)
    fields = _bank_fields(player_data, current, theme, bank, withdrawal, shop=shop)
    existing = shop["bank"] if "bank" in shop else {}
    if any(key not in existing or existing[key] != value for key, value in fields.items()):
        _write_shop_bank(current["player"], fields)


def transfer_roguelike_gold(player_data, deposit, count=1):
    """Move ingots between the run and the bank; count: those of a withdrawal which costs a `bankCostId`."""
    # These modules import this one.
    from .game import RUN_PROGRESS, record_roguelike_fact
    from .side_route import route_item_count, spend_route_item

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
    fields = _bank_fields(player_data, current, theme, bank, withdrawal, shop=shop)
    prop = player["property"]
    if deposit:
        full = bank["current"] >= _theme_config(theme)["gameConst"]["bankMaxGold"]
        if not fields["canPut"] or full or prop["gold"] < 1:
            return {"result": 1, "error": "Integrated Strategies bank cannot accept a deposit"}
        bank["current"] += 1
        bank["totalPut"] += 1
        bank["record"] = max(bank["record"], bank["current"])
        prop["gold"] -= 1
        player["status"]["bankPut"] += 1
        if unlocked := _bank_reward_progress(bank, theme):
            run = player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
            run[BANK_FRESH] = [*run.get(BANK_FRESH, ()), *unlocked]
    else:
        if not fields["canWithdraw"]:
            return {"result": 1, "error": "Integrated Strategies bank cannot make a withdrawal"}
        constants = _theme_config(theme)["gameConst"]
        if cost_id := constants["bankCostId"]:
            if (
                type(count) is not int or not 0 < count <= min(constants["bankDrawCount"], bank["current"])
                or route_item_count(theme, current, cost_id) < 1
            ):
                return {"result": 1, "error": "Integrated Strategies bank cannot make this withdrawal"}
            spend_route_item(theme, current, cost_id, 1)
            record_roguelike_fact(player_data, "item_cost", itemId=cost_id, count=1, source="bank")
            bank["current"] -= count
            prop["gold"] += count
        else:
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
    _write_shop_bank(player, _bank_fields(player_data, current, theme, bank, withdrawal))
    return {}


def unlock_roguelike_talent(player_data, theme, talent_id):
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
    refresh_roguelike_bands(player_data, theme, detail)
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


def _month_team_nodes(theme):
    """The talents of a difficulty which the table gives to month squads."""
    return next(
        (row["buffs"].copy() for _, row in _topic_table()["customizeData"][theme]["difficulties"]
         if row["modeDifficulty"] == "MONTH_TEAM" and row["buffs"]), (),
    )


def _applied_talents(player_data, theme, game):
    """(id, definition, difficulty gate or None) of each unlocked talent in force for this run."""
    month_team = game["mode"] == "MONTH_TEAM"
    if (
        not season_rules(game) or month_team and not theme_of(theme).month_team_talents
        or game["mode"] == "CHALLENGE" and not theme_of(theme).investigation_talents
    ):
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
            if talent_id not in _month_team_nodes(theme) if month_team else game["modeGrade"] < minimum:
                continue
        yield talent_id, talent, minimum


def roguelike_talent_ids(player_data, theme, game):
    return {talent_id for talent_id, _, _ in _applied_talents(player_data, theme, game)}


def _talent_values(player_data, theme, game):
    values = Counter()
    for _, talent, minimum in _applied_talents(player_data, theme, game):
        if minimum is not None:
            _add_difficulty_talent(values, theme, minimum)
        for _, effect in talent["buffDisplayInfo"]:
            values[effect["displayType"]] += effect["displayNum"]
    return dict(values)


def apply_roguelike_talents(player_data, theme, run):
    values = _talent_values(player_data, theme, run["game"])
    extra = player_data.extra_save.save_obj
    extra[RUN_TALENTS] = values
    extra.pop(BANK_WITHDRAWN, None)
    if theme_of(theme).bank_per_shop and run["game"]["mode"] in ORDINARY_MODES and not run["game"]["predefined"]:
        # Only runs that start now count per shop; a saved number stays the count of its whole run.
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


def has_roguelike_talents(player_data):
    return RUN_TALENTS in player_data.extra_save.save_obj


def roguelike_talent_buffs(player_data, theme):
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


def roguelike_experience_gain(player_data, experience):
    values = player_data.extra_save.save_obj.get(RUN_TALENTS, {})
    current = player_data["rlv2"]["current"]
    theme = current["game"]["theme"]
    factor = talent_experience_factor(theme, values.get("display_exp", 0))
    return raised_battle_experience(
        _theme_config(theme), current["inventory"], f"{theme}_exp", experience, factor,
    )


def reward_point_factor(player_data):
    """Settlement: how many points of the reward track one point of score is worth, by the talents of the run."""
    talents = player_data.extra_save.save_obj.get(RUN_TALENTS, {})
    return 1 + talents.get("display_grow_point", 0) / 100


def settle_roguelike_meta(player_data, brief, score):
    theme = brief["theme"]
    progress = player_data["rlv2"]["outer"][theme]
    buff = progress["buff"]
    score_before = buff["score"]
    points_before = buff["pointOwned"]
    extra = player_data.extra_save.save_obj
    had_talent_snapshot = RUN_TALENTS in extra
    extra.pop(RUN_TALENTS, None)
    extra.pop(BANK_WITHDRAWN, None)
    if score > 0:
        cap = _talent_point_cap(theme) * _talent_point_ratio(theme)
        score_after = min(score_before + score, cap)
        if score_after > score_before:
            buff["score"] = score_after
        _sync_talent_points(theme, progress)

    if brief["success"] and brief["mode"] == "NORMAL" and not brief["predefined"]:
        ending_paid = theme_of(theme).ending_paid
        if ending_paid is not None and had_talent_snapshot:
            ending_paid(extra, progress, brief["ending"])
        if typed_seed(brief):
            return buff["pointOwned"] - points_before, [score_before, buff["score"]]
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
