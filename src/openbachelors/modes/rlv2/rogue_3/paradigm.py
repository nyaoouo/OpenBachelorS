"""rogue_3 探索者的银凇止境: what the active 坍缩范式 do (modules.rogue_3.chaos.chaosDatas)."""
from math import ceil

from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..items import apply_run_resource


PARADIGM_MARKER = "samiParadigms"
_FOG = "rogue_3_blackfog[random_tile]"
_FOG_ENEMY = "rogue_3_blackfog[enemy].attack_speed"
_TOUGH_ENEMY = "rogue_3_probDoubleEnemyHP"


def _global(**blackboard):
    return "global_buff_normal", blackboard


# The battle buff of a paradigm: its key and blackboard.
_BUFFS = {
    "rogue_3_chaos_2": _global(key=_FOG, cnt=4, attack_speed=-50, **{_FOG_ENEMY: 0}),
    "rogue_3_chaos_2_a": _global(key=_FOG, cnt=8, attack_speed=-75, **{_FOG_ENEMY: 0}),
    "rogue_3_chaos_4": _global(key=_TOUGH_ENEMY, prob=0.05, max_hp=1),
    "rogue_3_chaos_4_a": _global(key=_TOUGH_ENEMY, prob=0.1, max_hp=1),
    "rogue_3_chaos_6": ("level_cost_increase_time_mul", {"scale": 1.25}),
    "rogue_3_chaos_6_a": ("level_cost_increase_time_mul", {"scale": 1.667}),
}
# 诡意行商: the price factor, and that of rarer goods.
_PRICES = {"rogue_3_chaos_5": (1.25, 1.25), "rogue_3_chaos_5_a": (1.5, 2.0)}
# Life maximum lost each time 抗干扰 falls.
_VISION_FALL = {"rogue_3_chaos_8": 1, "rogue_3_chaos_8_a": 2}


def mark_paradigm_run(progress):
    """A run started from now on obeys its paradigms."""
    progress[PARADIGM_MARKER] = True


def _active(run, table):
    """The rows of `table` for the paradigms the run is under."""
    module = run.player_data["rlv2"]["current"]["module"]
    progress = run.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    if not progress.get(PARADIGM_MARKER) or "chaos" not in module:
        return []
    return [table[item] for item in module["chaos"]["chaosList"].copy() if item in table]


def paradigm_buffs(run):
    return [
        {
            "key": key,
            "blackboard": [
                {"key": name, "valueStr": value} if isinstance(value, str) else {"key": name, "value": value}
                for name, value in blackboard.items()
            ],
        }
        for key, blackboard in _active(run, _BUFFS)
    ]


def mark_up_goods(run, goods):
    """Raise the prices of a new shelf, before any discount."""
    for plain, rare in _active(run, _PRICES):
        for good in goods:
            price = ceil(good["origCost"] * (rare if good["origCost"] >= economy("paradigm.rare_price") else plain))
            good["origCost"] = good["priceCount"] = price


def vision_fell(run, current):
    for loss in _active(run, _VISION_FALL):
        apply_run_resource(current["player"]["property"], "HPMAX", -loss)
