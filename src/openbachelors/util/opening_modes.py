from ..const.filepath import (
    CLIMB_TOWER_TABLE,
    RLV2_TMPL_JSON,
    ROGUELIKE_TOPIC_TABLE,
    UNIEQUIP_TABLE,
)
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_campaign import refresh_opening_campaign
from .opening_crisis import refresh_opening_crisis
from .opening_quest import has_cleared_opening_stage
from .opening_reclamation import refresh_opening_reclamation
from .opening_roguelike_band_unlock import refresh_opening_roguelike_bands
from .opening_roguelike_blackflow_hunt import repair_blackflow_hunt
from .opening_roguelike_meta import (
    initialize_opening_roguelike_meta,
    refresh_opening_roguelike_shop_bank,
    sync_opening_roguelike_talent_points,
)
from .opening_roguelike_month_mission import refresh_opening_roguelike_month_board
from .opening_roguelike_month_team import refresh_opening_month_teams
from .opening_roguelike_progress import refresh_opening_roguelike_mode_progress
from .opening_tower_records import refresh_opening_tower_records
from .opening_tower_seasons import refresh_opening_tower_season
from .opening_tower_sweep import refresh_opening_tower_sweep_flags


def operator_module_nodes(char):
    if "tmpl" in char and len(char["tmpl"]):
        return char["tmpl"]
    return [(char["charId"], char)]


def has_opening_tower_pass(player_data):
    table = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    if not has_cleared_opening_stage(player_data, table["unlockLevelId"]):
        return False
    definitions = const_json_loader[UNIEQUIP_TABLE]["equipDict"]
    unlocked = {
        equip_id
        for _, char in player_data["troop"]["chars"]
        for _, node in operator_module_nodes(char)
        for equip_id, equip in node["equip"]
        if not equip["locked"] and definitions[equip_id]["type"] == "ADVANCED"
        and not definitions[equip_id]["isSpecialEquip"]
    }
    return len(unlocked) >= table["unlockModuleNumRequirement"]


def opening_roguelike_available(player_data):
    stage_id = const_json_loader[ROGUELIKE_TOPIC_TABLE]["constant"]["rogueSystemUnlockStage"]
    return has_cleared_opening_stage(player_data, stage_id)


def initialize_opening_roguelike(player_data):
    rogue = player_data["rlv2"]
    if "current" not in rogue:
        template = const_json_loader[RLV2_TMPL_JSON]
        rogue["current"] = template["current"].copy()
        rogue["pinned"] = template["pinned"]
    if "outer" not in rogue:
        rogue["outer"] = {}
    outer = rogue["outer"]
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    timestamp = int(faketime())
    for theme, _ in table["topics"]:
        if theme not in outer:
            outer[theme] = {}
        progress = outer[theme]
        if "bp" not in progress:
            progress["bp"] = {"point": 0, "reward": {}}
        if theme in table["details"]:
            detail = table["details"][theme]
            refresh_opening_roguelike_mode_progress(detail, progress)
            refresh_opening_month_teams(theme, detail, progress, timestamp)
            initialize_opening_roguelike_meta(theme, progress)
            refresh_opening_roguelike_bands(player_data, theme, detail)
    refresh_opening_roguelike_shop_bank(player_data)


def refresh_opening_modes(player_data, timestamp):
    from .opening_reclamation_shop import SHOP_CATALOG, reclamation_shop_topic, reclamation_wallet

    refresh_opening_campaign(player_data, timestamp)
    refresh_opening_crisis(player_data)
    refresh_opening_reclamation(player_data, timestamp)
    for shop_id in filter(reclamation_shop_topic, SHOP_CATALOG):
        reclamation_wallet(player_data, shop_id)
    tower = player_data["tower"]["outer"]
    unlocked = int(has_opening_tower_pass(player_data))
    if tower["hasTowerPass"] != unlocked:
        tower["hasTowerPass"] = unlocked
    if unlocked:
        refresh_opening_tower_season(player_data, timestamp)
        refresh_opening_tower_records(player_data)
        refresh_opening_tower_sweep_flags(player_data, timestamp)
    if opening_roguelike_available(player_data):
        initialize_opening_roguelike(player_data)
        repair_blackflow_hunt(player_data)
        for theme, progress in player_data["rlv2"]["outer"]:
            refresh_opening_roguelike_month_board(progress, theme, timestamp, player_data.extra_save.save_obj)
        if "rogue_1" in player_data["rlv2"]["outer"]:
            sync_opening_roguelike_talent_points(player_data, "rogue_1")
