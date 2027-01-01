from ..const.filepath import (
    CLIMB_TOWER_TABLE,
    RLV2_TMPL_JSON,
    ROGUELIKE_TOPIC_TABLE,
    UNIEQUIP_TABLE,
)
from .auto_chess_perm.squad import refresh_season
from .sandbox_perm import TOPICS
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..campaign_v2.battle import refresh_opening_campaign
from ..crisis_v2.season import refresh_opening_crisis
from ..quest.stage import has_cleared_opening_stage
from .sandbox_perm.topics import refresh_opening_reclamation
from .rlv2.relic_unlock import refresh_relic_page
from .rlv2.squad_unlock import refresh_roguelike_bands
from .rlv2 import THEMES, run_catalog
from .rlv2.meta import (
    initialize_roguelike_meta,
    refresh_roguelike_shop_bank,
    sync_roguelike_talent_points,
)
from .rlv2.month_mission import refresh_roguelike_month_board
from .rlv2.month_team import refresh_month_teams
from .rlv2.progress import refresh_roguelike_mode_progress
from ..tower.records import refresh_opening_tower_records
from ..tower.seasons import refresh_opening_tower_season
from ..tower.sweep import refresh_opening_tower_sweep_flags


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


def roguelike_available(player_data):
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
            detail, _ = run_catalog(table, theme)
            refresh_roguelike_mode_progress(theme, detail, progress)
            refresh_month_teams(theme, detail, progress, timestamp)
            initialize_roguelike_meta(theme, progress)
            refresh_roguelike_bands(player_data, theme, detail)
            refresh_relic_page(player_data, theme, detail)
    refresh_roguelike_shop_bank(player_data)


def refresh_opening_modes(player_data, timestamp):
    from .sandbox_perm.shop import reclamation_shop_topic, reclamation_wallet

    refresh_opening_campaign(player_data, timestamp)
    refresh_opening_crisis(player_data)
    refresh_season(player_data)
    refresh_opening_reclamation(player_data, timestamp)
    for shop_id in filter(reclamation_shop_topic, (topic.id for topic in TOPICS)):
        reclamation_wallet(player_data, shop_id)
    tower = player_data["tower"]["outer"]
    unlocked = int(has_opening_tower_pass(player_data))
    if tower["hasTowerPass"] != unlocked:
        tower["hasTowerPass"] = unlocked
    if unlocked:
        refresh_opening_tower_season(player_data, timestamp)
        refresh_opening_tower_records(player_data)
        refresh_opening_tower_sweep_flags(player_data, timestamp)
    if roguelike_available(player_data):
        initialize_opening_roguelike(player_data)
        for hook in THEMES.hooks("refreshed"):
            hook(player_data)
        for theme, progress in player_data["rlv2"]["outer"]:
            refresh_roguelike_month_board(progress, theme, timestamp, player_data.extra_save.save_obj)
        for theme in THEMES:
            if theme.talents_from_level and theme.id in player_data["rlv2"]["outer"]:
                sync_roguelike_talent_points(player_data, theme.id)
