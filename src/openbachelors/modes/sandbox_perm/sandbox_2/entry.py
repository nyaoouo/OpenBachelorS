"""SANDBOX_V3 重启锚点 (sandbox_2): its record in TOPICS."""
from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ..topics import _fill_missing
from ..archive import initial_collection
from .manager import restore_old_expedition
from .achievements import MEDAL_TEMPLATES, _medal_progress, v3_achievement_progress
from .base import (
    CLEARED_KEY,
    CLEARED_VERSION,
    project_base_score,
    project_upgrade_conditions,
    repair_debris,
)
from .dispatch import EXPEDITION_KEY, project_v3_rest_for_client
from .settlement import project_world
from .story import finish_reclamation_story, project_story
from ..base import Topic
from .routes import router


# Fixed prices and limits transcribed from PRTS revisions 449274 and 444288.
SHOP = (
    (
        {"id": "bg_sandboxv3_1", "type": "HOME_BACKGROUND", "count": 1, "price": 3000, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30014", "type": "MATERIAL", "count": 1, "price": 750, "limit": 4},
        {"id": "31024", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "31053", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "30063", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "char_264_f12yin@marthe#13", "type": "CHAR_SKIN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30165", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31034", "type": "MATERIAL", "count": 1, "price": 1100, "limit": 4},
        {"id": "30054", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 4},
        {"id": "30073", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "31083", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "avatar_activity_XB2_1", "type": "PLAYER_AVATAR", "count": 1, "price": 3000, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31064", "type": "MATERIAL", "count": 1, "price": 850, "limit": 4},
        {"id": "31084", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 4},
        {"id": "30083", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "31073", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "nc_sandbox2_1", "type": "NAME_CARD_SKIN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30165", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30044", "type": "MATERIAL", "count": 1, "price": 1100, "limit": 4},
        {"id": "31044", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30043", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "30013", "type": "MATERIAL", "count": 1, "price": 150, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "furni_act73d4_projectionModel_01", "type": "FURN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31104", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "31054", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30093", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "31023", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
)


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
        "collect": initial_collection(detail),
    }


def _refresh(player_data, topic_id, timestamp):
    theme = player_data["sandboxPerm"]["template"]["SANDBOX_V3"][topic_id]
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"]["SANDBOX_V3"][topic_id]
    defaults = _initial_v3_theme(detail)
    _fill_missing(theme, defaults)
    project_world(theme, detail)
    repair_debris(theme, player_data.extra_save.save_obj, topic_id)
    metadata = player_data.extra_save.save_obj.setdefault(EXPEDITION_KEY, {})
    project_story(theme, detail, topic_id, metadata, player_data["status"]["flags"])
    project_base_score(theme, detail, metadata)
    project_upgrade_conditions(theme, detail, topic_id)
    inventory = theme["inventory"]
    cookbooks = inventory["cookbook"].copy()
    missing = [recipe for recipe in defaults["inventory"]["cookbook"] if recipe not in cookbooks]
    if missing:
        inventory["cookbook"] = [*cookbooks, *missing]
    return {
        "baseLv": theme["base"]["level"],
        "inCurrent": theme["current"] is not None,
    }


def _project(player_data, response_data, deleted):
    project_v3_rest_for_client(response_data, profile=player_data)


def _achievement_progress(detail, theme, extra):
    return v3_achievement_progress(extra.get(EXPEDITION_KEY, {}))


def _synced(player_data, timestamp):
    restore_old_expedition(player_data)


def _story_read(player_data, story_id, response, timestamp):
    messages = finish_reclamation_story(player_data, story_id)
    if messages:
        response.setdefault("pushMessage", []).extend(messages)


def _before_medals(player_data, topic_id, theme):
    if "base" in theme:
        repair_debris(theme, player_data.extra_save.save_obj, topic_id)


def _graduated(extra):
    # The base of the graduation template is cleared.
    extra[CLEARED_KEY] = CLEARED_VERSION


ENTRY = Topic(
    id="sandbox_2",
    template="SANDBOX_V3",
    router=router,
    refresh=_refresh,
    project=_project,
    achievement_progress=_achievement_progress,
    medal_templates=MEDAL_TEMPLATES,
    medal_progress=_medal_progress,
    shop_name="罗德岛采购平台",
    shop=SHOP,
    synced=_synced,
    story_read=_story_read,
    before_medals=_before_medals,
    graduated=_graduated,
)
