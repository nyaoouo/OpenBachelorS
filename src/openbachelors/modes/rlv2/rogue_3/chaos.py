from ....util import run_random as random
from ..base import ThemeModule
from ..route import theme_module


THEME = "rogue_3"
MODEL_MARKER = "samiChaosModel"
MODEL = 2
AUTO_MODES = ("NORMAL", "EASY", "MONTH_TEAM")
INTERLAYER_ZONES = frozenset(f"zone_{index}" for index in range(2, 7))
BASES = tuple(f"rogue_3_chaos_{index}" for index in range(1, 9))


def _chaos_module():
    return theme_module(THEME, "chaos")


def rule_name(game):
    return "rule_2" if game["mode"] in ("NORMAL", "EASY") and game["modeGrade"] >= 1 else "rule_1"


def accumulates(game):
    return game["mode"] in AUTO_MODES


def level_range(rule, level):
    band = _chaos_module()["levelInfoDict"][rule][str(level)]
    return band["chaosLevelBeginNum"], band["chaosLevelEndNum"]


def max_level():
    return _chaos_module()["moduleConsts"]["maxChaosLevel"]


def max_slots():
    return _chaos_module()["moduleConsts"]["maxChaosSlot"]


def locate(rule, value):
    level = 0
    while level < max_level() and value >= level_range(rule, level)[1]:
        level += 1
    return level, level_range(rule, level)[1]


def initial_chaos():
    return {
        "value": 0, "level": 0, "curMaxValue": level_range("rule_1", 0)[1],
        "chaosList": [], "predict": None, "deltaChaos": None, "lastBattleGain": 0,
    }


def _base(paradigm):
    return paradigm[:-2] if paradigm.endswith("_a") else paradigm


def _gain_options(active):
    present = {_base(item): item for item in active}
    options = []
    for base in BASES:
        if base not in present:
            if len(active) < max_slots():
                options.append(base)
        elif present[base] == base:
            options.append(f"{base}_a")
    return options


def predict_next(active, rng=None):
    """Draw the paradigm the next level-up would add or deepen, deepening as the `_a` id."""
    options = _gain_options(active)
    return (random if rng is None else rng).choice(options) if options else None


def _gain(active, predict, rng):
    options = _gain_options(active)
    wanted = next((option for option in options if predict and _base(option) == _base(predict)), None)
    chosen = wanted or (rng.choice(options) if options else None)
    if chosen is None:
        return active, None
    base = _base(chosen)
    result = [chosen if _base(item) == base else item for item in active]
    if base not in {_base(item) for item in active}:
        result.append(chosen)
    return result, chosen


def _lose(active, rng):
    if not active:
        return active, None
    index = rng.randrange(len(active))
    item = active[index]
    result = active.copy()
    if item.endswith("_a"):
        result[index] = _base(item)
    else:
        del result[index]
    return result, item


def read_chaos(chaos):
    """Plain copy of the fields a change reads; the overlay cannot be copied after a rewrite."""
    return {
        "value": chaos["value"], "level": chaos["level"],
        "chaosList": chaos["chaosList"].copy(), "predict": chaos["predict"],
    }


def change_collapse(chaos, delta, *, rule, rng=None):
    """Apply a collapse change to a plain chaos dict and return the new fields plus step counts."""
    rng = random if rng is None else rng
    pre_value, pre_level = chaos["value"], chaos["level"]
    value = max(0, pre_value + delta)
    level, cap = locate(rule, value)
    active, predict = list(chaos["chaosList"]), chaos["predict"]
    listed, gained, lost = [], 0, 0
    for _ in range(max(0, level - pre_level)):
        active, chosen = _gain(active, predict, rng)
        predict = None
        if chosen is not None:
            listed.append(chosen)
            gained += 1
    for _ in range(max(0, pre_level - level)):
        active, removed = _lose(active, rng)
        if removed is not None:
            listed.append(removed)
            lost += 1
    return {
        "value": value, "level": level, "curMaxValue": cap, "chaosList": active, "predict": predict,
        "deltaChaos": {
            "dValue": value - pre_value, "preLevel": pre_level, "afterLevel": level, "dChaos": listed,
        },
        "gained": gained, "lost": lost,
    }


def store_collapse(chaos, result):
    for key in ("value", "level", "curMaxValue", "chaosList", "predict", "deltaChaos"):
        chaos[key] = result[key]


def migrate_collapse(chaos, progress, rule):
    """Convert a pre-cumulative save, whose `value` was progress inside the level, once."""
    if progress.get(MODEL_MARKER) == MODEL:
        return False
    level = chaos["level"]
    if level >= 1:
        begin, end = level_range("rule_1", level)
        if chaos["curMaxValue"] == end - begin:
            lower, upper = level_range(rule, level)
            chaos["value"] = min(lower + chaos["value"], upper - 1)
            chaos["curMaxValue"] = upper
    progress[MODEL_MARKER] = MODEL
    return True


ENTRY = ThemeModule(id="CHAOS")
