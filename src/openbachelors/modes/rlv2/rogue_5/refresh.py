from .copper import DIVINATION_KIT


YAN_REFRESH = "yanRefresh"
YAN_REFRESH_RULE = {"base": 1, "step": 1, "limit": 3}
YAN_REFRESH_TALENT = "rogue_5_outbuff_5"
YAN_REFRESH_MODES = ("NORMAL", "EASY")
YAN_REFRESH_SURCHARGE = 1
YAN_REFRESH_SURCHARGE_GRADE = 12


def yan_refresh_surcharge(grade):
    return YAN_REFRESH_SURCHARGE if grade >= YAN_REFRESH_SURCHARGE_GRADE else 0


def yan_refresh_enabled(game, owned):
    """Whether the 《绸缎篇》 talent was owned when a run began: ordinary runs, and monthly squads, which always carry a preset."""
    mode = game["mode"]
    return owned and (mode == "MONTH_TEAM" or (mode in YAN_REFRESH_MODES and not game["predefined"]))


def yan_kit_count(consumable):
    if DIVINATION_KIT not in consumable:
        return 0
    held = consumable[DIVINATION_KIT]
    return held if isinstance(held, int) else held["count"]


def spend_yan_kit(consumable, count):
    held = consumable[DIVINATION_KIT]
    if isinstance(held, int):
        consumable[DIVINATION_KIT] = held - count
    else:
        held["count"] -= count
