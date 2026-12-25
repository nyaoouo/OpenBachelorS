"""rogue_2 水月与深蓝之树: what a new run holds before anything can give or take it."""
from ..challenge import opening_challenge_variant
from ..game import opening_roguelike_theme
from ..meta import RUN_TALENTS
from .mutation import draw_run_kind
from .san_check import WATER_RULES, initialize_water, start_lamp


def start_water(route, rlv2_obj, progress):
    """Lamp, dice, keys and the kind of 排异反应."""
    game = rlv2_obj["game"]
    preset = opening_challenge_variant(game)
    talents = route.player_data.extra_save.save_obj[RUN_TALENTS]
    progress[WATER_RULES] = {"version": 1, "mutation": draw_run_kind(preset, game, progress["map_seed"])}
    lamp = start_lamp(preset, route.get_difficulty_buff_lst(game["modeGrade"]))
    initialize_water(rlv2_obj, lamp, 1 + talents.get("display_dice_point", 0))
    if keys := talents.get("display_key_point", 0):
        key_item = opening_roguelike_theme(route.theme_id)["gameConst"]["keyItemId"]
        rlv2_obj["inventory"]["consumable"][key_item] = keys
