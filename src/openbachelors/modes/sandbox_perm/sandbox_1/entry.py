"""SANDBOX_V2 沙洲遗闻 (sandbox_1): its record in TOPICS."""
from copy import deepcopy

from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ..topics import _fill_missing
from ..archive import initial_collection
from .manager import (
    EMPTY_PARTS, V2_TEMPLATE, OpeningReclamationV2, day_tier, fill_portable, project_v2_for_client,
    recover_v2_starter,
)
from .base import refresh_repair_discount, refresh_trap_limits
from .graduation import graduated
from .guides import finish_reclamation_tip, offer_page_tips
from .layout import refresh_layouts
from .missions import refresh_v2_supply
from .progress import (
    MEDAL_TEMPLATES, _medal_progress, recover_v2_medal_progress, v2_achievement_progress, v2_prosperity_balance,
)
from .racing import refresh_v2_racing
from .recipes import refresh_v2_recipes
from .rift import close_rift, refresh_fixed_order, refresh_v2_rift, settlement_lost, upgrade_rift_animals
from .special import refresh_v2_challenge
from .training import in_training
from ....util.run_random import bind_mode
from ...run_economy import bind_economy
from ..base import Topic
from .routes import router


V2_STANDARD_MODE = 1

# Fixed prices and limits transcribed from PRTS revisions 449274 and 444288.
SHOP = (
    (
        {"id": "char_4023_rfalcn", "type": "CHAR", "count": 1, "price": 3000, "limit": 1},
        {"id": "p_char_4023_rfalcn", "type": "MATERIAL", "count": 1, "price": 500, "limit": 1, "previous": 1},
        {"id": "p_char_4023_rfalcn", "type": "MATERIAL", "count": 1, "price": 600, "limit": 1, "previous": 2},
        {"id": "p_char_4023_rfalcn", "type": "MATERIAL", "count": 1, "price": 700, "limit": 1, "previous": 3},
        {"id": "p_char_4023_rfalcn", "type": "MATERIAL", "count": 1, "price": 800, "limit": 1, "previous": 4},
        {"id": "p_char_4023_rfalcn", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 1, "previous": 5},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30084", "type": "MATERIAL", "count": 1, "price": 950, "limit": 4},
        {"id": "30014", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30073", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "30063", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "avatar_activity_XB1_1", "type": "PLAYER_AVATAR", "count": 1, "price": 3000, "limit": 1},
        {"id": "30125", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30064", "type": "MATERIAL", "count": 1, "price": 1400, "limit": 4},
        {"id": "31034", "type": "MATERIAL", "count": 1, "price": 1100, "limit": 4},
        {"id": "31063", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "30053", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "uni_set_SargonFair_1", "type": "UNI_COLLECTION", "count": 1, "price": 3000, "limit": 1},
        {"id": "30135", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31064", "type": "MATERIAL", "count": 1, "price": 850, "limit": 4},
        {"id": "30024", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30033", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "31023", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
        {"id": "itempack_mod_6", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "30125", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "itempack_mod_7", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_8", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_9", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_10", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_11", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_12", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_13", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "itempack_mod_14", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
    ),
    (
        {"id": "itempack_mod_6", "type": "ITEM_PACK", "count": 1, "price": 3000, "limit": 1},
        {"id": "30125", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31044", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30034", "type": "MATERIAL", "count": 1, "price": 950, "limit": 4},
        {"id": "31033", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "30023", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "uni_set_SargonFair_2", "type": "UNI_COLLECTION", "count": 1, "price": 3000, "limit": 1},
        {"id": "30135", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31054", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30054", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 4},
        {"id": "30083", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "30013", "type": "MATERIAL", "count": 1, "price": 150, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "nc_sandbox_1", "type": "NAME_CARD_SKIN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "31024", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "31014", "type": "MATERIAL", "count": 1, "price": 800, "limit": 4},
        {"id": "30093", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "31073", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "char_136_hsguma@summer#16", "type": "CHAR_SKIN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30125", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30014", "type": "MATERIAL", "count": 1, "price": 750, "limit": 4},
        {"id": "30104", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 4},
        {"id": "31083", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "30103", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "avatar_activity_XB1_2", "type": "PLAYER_AVATAR", "count": 1, "price": 3000, "limit": 1},
        {"id": "30135", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30145", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30044", "type": "MATERIAL", "count": 1, "price": 1100, "limit": 4},
        {"id": "30094", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "31053", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "31013", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "furni_sandbox_station_01", "type": "FURN", "count": 1, "price": 3000, "limit": 1},
        {"id": "30125", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30115", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30074", "type": "MATERIAL", "count": 1, "price": 800, "limit": 4},
        {"id": "31084", "type": "MATERIAL", "count": 1, "price": 1000, "limit": 4},
        {"id": "30043", "type": "MATERIAL", "count": 1, "price": 250, "limit": 10},
        {"id": "31043", "type": "MATERIAL", "count": 1, "price": 300, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
    (
        {"id": "bg_sandboxv2_1", "type": "HOME_BACKGROUND", "count": 1, "price": 3000, "limit": 1},
        {"id": "30135", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30155", "type": "MATERIAL", "count": 1, "price": 1500, "limit": 1},
        {"id": "30084", "type": "MATERIAL", "count": 1, "price": 950, "limit": 4},
        {"id": "31074", "type": "MATERIAL", "count": 1, "price": 900, "limit": 4},
        {"id": "30073", "type": "MATERIAL", "count": 1, "price": 200, "limit": 10},
        {"id": "30063", "type": "MATERIAL", "count": 1, "price": 350, "limit": 10},
        {"id": "2003", "type": "CARD_EXP", "count": 1, "price": 40, "limit": 15},
        {"id": "2004", "type": "CARD_EXP", "count": 1, "price": 80, "limit": 15},
        {"id": "3302", "type": "MATERIAL", "count": 1, "price": 40, "limit": 10},
        {"id": "3303", "type": "MATERIAL", "count": 1, "price": 80, "limit": 10},
        {"id": "4001", "type": "GOLD", "count": 5000, "price": 200, "limit": 20},
    ),
)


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
        "collect": initial_collection(detail),
    }


def _v2_day(theme):
    main = theme["main"] if "main" in theme else {}
    game = main["game"] if main is not None and "game" in main else {}
    return game["day"] if game is not None and "day" in game else 0


def _refresh(player_data, topic_id, timestamp):
    theme = player_data["sandboxPerm"]["template"][V2_TEMPLATE][topic_id]
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][V2_TEMPLATE][topic_id]
    day = _v2_day(theme)
    bind_mode(player_data, topic_id, str(day))
    bind_economy("sandbox_perm", topic_id, lambda: day_tier(player_data))
    _fill_missing(theme, _initial_v2_theme(detail, day))
    if in_training(player_data.extra_save.save_obj):
        return {"day": day, "inChallenge": False}
    if day == 1:
        recover_v2_starter(theme, detail, player_data.extra_save.save_obj)
    if day:
        main = theme["main"]
        fill_portable(main["stage"]["node"], detail["mapData"][main["game"]["mapId"]])
        refresh_layouts(theme)
        crafts = theme["bag"]["craft"].copy()
        if "sandbox_1_craft_16" in crafts and "sandbox_1_craft_12" not in crafts:
            # Older versions gave only one of the two items in this chest.
            theme["bag"]["craft"] = [*crafts, "sandbox_1_craft_12"]
    v2_prosperity_balance(player_data, theme)
    for key, part in EMPTY_PARTS.items():
        if key in theme and theme[key] is None:
            theme[key] = deepcopy(part)
    refresh_v2_challenge(theme, player_data.extra_save.save_obj)
    refresh_repair_discount(theme)
    refresh_trap_limits(theme)
    refresh_v2_racing(theme)
    if day:
        _fill_missing(theme, {"build": {"book": {}, "building": {}, "tactical": {}, "animal": {}}})
        refresh_v2_recipes(theme, detail)
        refresh_v2_supply(theme, detail)
        offer_page_tips(OpeningReclamationV2(player_data, timestamp))
    refresh_v2_rift(theme)
    if day and not theme["status"]["isChallenge"]:
        refresh_fixed_order(theme, player_data.extra_save.save_obj)
    upgrade_rift_animals(theme, player_data.extra_save.save_obj)
    if settlement_lost(theme["riftInfo"]):
        close_rift(OpeningReclamationV2(player_data, timestamp), {})
    return {"day": day, "inChallenge": theme["status"]["isChallenge"]}


def _project(player_data, response_data, deleted):
    extra = player_data.extra_save.save_obj
    project_v2_for_client(
        response_data, profile=None if deleted is None else player_data, deleted=deleted,
        extra=None if in_training(extra) else extra,
    )


def _story_read(player_data, story_id, response, timestamp):
    finish_reclamation_tip(player_data, story_id)


ENTRY = Topic(
    id="sandbox_1",
    template=V2_TEMPLATE,
    router=router,
    refresh=_refresh,
    project=_project,
    achievement_progress=v2_achievement_progress,
    medal_templates=MEDAL_TEMPLATES,
    medal_progress=_medal_progress,
    shop_name="繁荣馈赠",
    shop=SHOP,
    story_read=_story_read,
    before_medals=recover_v2_medal_progress,
    graduated=graduated,
)
