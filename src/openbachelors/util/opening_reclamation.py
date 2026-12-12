from ..const.filepath import SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader
from .opening_quest import has_cleared_opening_stage
from .opening_reclamation_v2_progress import v2_prosperity_balance
from .opening_reclamation_v2_racing import refresh_v2_racing
from .opening_reclamation_v2_rift import refresh_v2_rift
from .opening_reclamation_v2_special import refresh_v2_challenge


RECLAMATION_UNLOCK_STAGE = "main_03-08"
V2_STANDARD_MODE = 1
OPENING_RECLAMATION_TEMPLATES = {
    "sandbox_1": "SANDBOX_V2",
    "sandbox_2": "SANDBOX_V3",
}


def opening_reclamation_available(player_data):
    return has_cleared_opening_stage(player_data, RECLAMATION_UNLOCK_STAGE)


def opening_reclamation_topics():
    table = const_json_loader[SANDBOX_PERM_TABLE]
    basic = table["basicInfo"]
    details = table["detail"]
    return {
        topic_id: template
        for topic_id, template in OPENING_RECLAMATION_TEMPLATES.items()
        if topic_id in basic and basic[topic_id]["topicTemplate"] == template
        and template in details and topic_id in details[template]
    }


def _fill_missing(target, defaults):
    for key, value in defaults.items():
        if key not in target or (isinstance(value, dict) and target[key] is None):
            target[key] = value
        elif isinstance(value, dict) and value:
            _fill_missing(target[key], value)


def _initial_v2_theme(detail, day):
    basic = detail["basicConst"]
    return {
        "status": {
            "ver": 3, "state": int(day > 0), "isChallenge": False, "mode": V2_STANDARD_MODE,
        },
        "base": {"baseLv": detail["baseUpdate"][0]["baseLevel"]},
        "quest": {"pending": [], "complete": []},
        "bag": {"material": {}, "craft": []},
        "bank": {
            "book": [],
            "coin": {basic["goldItemId"]: 0, basic["dimensioncoinItemId"]: 0},
        },
        "tech": {"token": 0, "cent": 0, "unlock": []},
        "archive": {"save": [], "daily": None},
        "collect": {"pending": {}, "complete": {}},
    }


def _initial_v3_theme(detail):
    game = detail["gameConst"]
    sold = {good["itemId"] for _, good in detail["baseShopGoodData"]}
    cookbooks = [item_id for item_id, _ in detail["cookbookData"] if item_id not in sold]
    return {
        "current": None,
        "game": {"modeId": game["defaultModeId"]},
        "map": {"zone": {}, "node": {}},
        "quest": {"pending": [], "complete": []},
        "base": {"level": detail["basementUpdateDatas"][0]["baseLevel"], "building": {}},
        "inventory": {
            "coin": {game["basementGoldItemId"]: 0, game["basementGoldExItemId"]: 0},
            "trap": {},
            "cookbook": cookbooks,
        },
        "tech": {"token": 0, "unlock": []},
        "collect": {"pending": {}, "complete": {}},
    }


def _v2_day(theme):
    main = theme["main"] if "main" in theme else {}
    game = main["game"] if main is not None and "game" in main else {}
    return game["day"] if game is not None and "day" in game else 0


def refresh_opening_reclamation(player_data, timestamp):
    if "sandboxPerm" not in player_data:
        player_data["sandboxPerm"] = {}
    sandbox = player_data["sandboxPerm"]
    topics = opening_reclamation_topics() if opening_reclamation_available(player_data) else {}
    is_closed = not topics
    if "isClose" not in sandbox or sandbox["isClose"] != is_closed:
        sandbox["isClose"] = is_closed
    if is_closed:
        return

    table = const_json_loader[SANDBOX_PERM_TABLE]
    basic = table["basicInfo"]
    _fill_missing(sandbox, {"template": {}, "summary": {}, "loadTs": timestamp})
    if "topic" not in sandbox or sandbox["topic"] not in topics:
        sandbox["topic"] = max(topics, key=lambda topic_id: basic[topic_id]["sortId"])
    if "pin" not in sandbox or (sandbox["pin"] != "" and sandbox["pin"] not in topics):
        sandbox["pin"] = ""

    for topic_id, template in topics.items():
        detail = table["detail"][template][topic_id]
        _fill_missing(sandbox["template"], {template: {topic_id: {}}})
        theme = sandbox["template"][template][topic_id]
        if template == "SANDBOX_V2":
            day = _v2_day(theme)
            _fill_missing(theme, _initial_v2_theme(detail, day))
            if day == 1:
                from .opening_reclamation_v2 import recover_v2_starter

                recover_v2_starter(theme, detail, player_data.extra_save.save_obj)
            v2_prosperity_balance(player_data, theme)
            refresh_v2_challenge(theme)
            refresh_v2_racing(theme)
            refresh_v2_rift(theme)
            summary = {"day": day, "inChallenge": theme["status"]["isChallenge"]}
        else:
            from .opening_reclamation_v3_settlement import project_world

            defaults = _initial_v3_theme(detail)
            _fill_missing(theme, defaults)
            project_world(theme, detail)
            inventory = theme["inventory"]
            cookbooks = inventory["cookbook"].copy()
            missing = [recipe for recipe in defaults["inventory"]["cookbook"] if recipe not in cookbooks]
            if missing:
                inventory["cookbook"] = [*cookbooks, *missing]
            summary = {
                "baseLv": theme["base"]["level"],
                "inCurrent": theme["current"] is not None,
            }
        _fill_missing(sandbox["summary"], {template: {topic_id: summary}})
