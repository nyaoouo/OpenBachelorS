"""安眠一隅: an event beside the map which only 小八界 can reach."""
from random import Random

from .opening_roguelike_blackflow_tuning import MASTER_KEY


QUIET_VEHICLE = "rogue_6_scrap_M_07"
# lubiao.wiki saw it in 0.79 % of 4706 uses. Past floor IV the next floor needs a beaten boss.
QUIET_ODDS, QUIET_LAST_FLOOR = 100, 4
_SCENE, _CHOICE = "scene_ro6_surprise_", "choice_ro6_surprise_"
QUIET_ENTRY, QUIET_END = _SCENE + "enter", _SCENE + "8"
KEY_CHOICE, GOLD_CHOICE = _CHOICE + "1", _CHOICE + "12"
QUIET_SCENES = {
    QUIET_ENTRY: (KEY_CHOICE, GOLD_CHOICE),
    **{_SCENE + str(scene): (_CHOICE + str(choice),) for scene, choice in (
        (1, 5), (2, 2), (3, 3), (4, 4), (5, 6), (6, 7), (7, 8), (9, 9), (10, 10), (11, 11),
    )},
    QUIET_END: ("choice_leave",),
}
QUIET_REWARDS = {
    KEY_CHOICE: (MASTER_KEY, 1),
    GOLD_CHOICE: ("rogue_6_gold", 99),
    **dict.fromkeys((_CHOICE + "2", _CHOICE + "10"), ("rogue_6_population", 20)),
    **dict.fromkeys((_CHOICE + "3", _CHOICE + "7"), ("rogue_6_shield", 15)),
}
QUIET_PART_CHOICES = {_CHOICE + "4", _CHOICE + "8"}
# The second place never gives the same kind of reward as the first one.
_PLACES = {_CHOICE + "5": (2, 3, 4), _CHOICE + "6": (6, 7), _CHOICE + "9": (7, 10), _CHOICE + "11": (6, 10)}
_PART_PLACES = {4, 7}


def finds_quiet_corner(seed, zone_index, inst_id):
    return Random(f"{seed}:{zone_index}:{inst_id}:quiet-corner").randrange(QUIET_ODDS) == 0


def next_quiet_scene(choice, seed, zone_index, *, box_full):
    """The place behind a cat picture; None for any other choice."""
    if choice not in _PLACES:
        return None
    places = [place for place in _PLACES[choice] if not (box_full and place in _PART_PLACES)]
    return _SCENE + str(Random(f"{seed}:{zone_index}:{choice}:quiet-corner").choice(places))
