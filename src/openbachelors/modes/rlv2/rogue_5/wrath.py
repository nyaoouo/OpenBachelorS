"""rogue_5 岁的界园志异, module WRATH (modules.rogue_5.wrath)."""
from math import ceil

from ....push_message import message, push
from ....util import run_random
from ...run_economy import economy
from ..base import ThemeModule
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..route import theme_module
from .wrath_buffs import PROFESSIONS_DRAWN, wrath_buffs


THEME = "rogue_5"
MERCHANT = "rogue_5_wrath_3"
STRATEGIST = "rogue_5_wrath_4"
TOWER = "rogue_5_relic_legacy_164"


def plays_wrath(current):
    game = current["game"]
    return game["mode"] == "NORMAL" and not game["predefined"]


def _rows():
    return theme_module(THEME, "wrath")["wrathData"]


def _held(current):
    module = current["module"]
    return module["wrath"]["wraths"].copy() if "wrath" in module else []


def _limit(buffs):
    return next(
        int(field["value"]) for buff in buffs if buff["key"] == "wrath_num_limit"
        for field in buff["blackboard"] if field["key"] == "limit"
    )


def gain_wrath(route, current, item):
    held = _held(current)
    held.append(item)
    record_roguelike_fact(route.player_data, "wrath_gain", wrathId=item, floor=route.floor_number())
    push(route.response, message("rlv2GotWrath", {"id": item}))
    current["module"]["wrath"] = {"wraths": held, "newWrath": len(held) - 1}


def trial_wrath(route):
    """The 亥食 which a 存形失意 of this run may give, None when it gives none; its level follows the 难度."""
    current = route.player_data["rlv2"]["current"]
    group = economy("wrath.trial_group")
    if not group or not plays_wrath(current):
        return None
    held = _held(current)
    buffs = route.get_difficulty_buff_lst(current["game"]["modeGrade"])
    if len(held) >= _limit(buffs) or any(_rows()[item]["group"] == group for item in held):
        return None
    params = {
        field["valueStr"] for buff in buffs if buff["key"] == "set_choice_dynamic_param"
        for field in buff["blackboard"] if field["key"] == "key"
    }
    return next((f"{group}_{level}" for level in "abc" if f"ro5_lokk_wrath_{level}" in params), None)


def _draw(grade, floor, held, buffs, facts):
    limit = _limit(buffs)
    if len(held) >= limit or floor not in economy("wrath.floors")[limit]:
        return None
    rows = _rows()
    level = 3 if grade >= 12 else 2 if grade >= 6 else 1
    weights = economy("wrath.group_weights")
    seen = {*held, *(fact["cost"] for fact in facts if fact["kind"] == "wrath_pacify")}
    groups = {rows[item]["group"] for item in seen if item not in PROFESSIONS_DRAWN}
    pool = {}
    for item, row in rows:
        group = row["group"]
        if group not in weights or group in groups or row["level"] != level or item in seen:
            continue
        if group == "rogue_5_wrath_1" and item not in PROFESSIONS_DRAWN:
            continue
        pool.setdefault(group, []).append(item)
    if not pool:
        return None
    group, = run_random.choices(list(pool), [weights[key] for key in pool])
    return run_random.choice(pool[group])


def can_pacify(current):
    return any(not _rows()[item]["isPacified"] for item in _held(current))


def pacify_wrath(route, current):
    """醒时塔 and 点睛 exchange one unawakened 岁时 in place."""
    rows, held = _rows(), _held(current)
    targets = [index for index, item in enumerate(held) if not rows[item]["isPacified"]]
    if not targets:
        return
    index = run_random.choice(targets)
    cost = held[index]
    gain = next(item for item, row in rows if row["group"] == rows[cost]["group"] and row["isPacified"])
    held[index] = gain
    current["module"]["wrath"] = {"wraths": held, "newWrath": -1}
    record_roguelike_fact(route.player_data, "wrath_pacify", cost=cost, gain=gain)
    push(route.response, message("rlv2PacifyWrath", {"cost": cost, "gain": gain}))


def _level(current, group):
    rows = _rows()
    return next((rows[item]["level"] for item in _held(current) if rows[item]["group"] == group), None)


def merchant_level(current):
    """午商: zero when awake, None when absent."""
    return _level(current, MERCHANT)


def nonbattle_loss(route, current):
    """丑谋 rolls once for both losses, up to the last life and the unspent hope."""
    level = _level(current, STRATEGIST)
    if not level or run_random.random() >= economy("wrath.loss_chance")[level - 1]:
        return
    prop = current["player"]["property"]
    if prop["hp"]["current"] > 1:
        route.pay_node_cost(current, {"type": "HP", "count": 1})
        route.record_item("item_spend", "rogue_5_hp", 1, "wrath")
    if level > 1 and prop["population"]["max"] > prop["population"]["cost"]:
        route.pay_node_cost(current, {"type": "POPULATION", "count": 1})
        route.record_item("item_spend", "rogue_5_population", 1, "wrath")


def mark_up(goods, level):
    """Apply 午商 once to the discounted ingot price."""
    items = roguelike_theme(THEME)["items"]
    rare, rates = economy("wrath.rare_goods"), economy("wrath.markup_percent")[level]
    for good in goods:
        if not good["count"]:
            continue
        percent = rates[1 if items[good["itemId"]]["rarity"] in rare else 0]
        good["priceCount"] = ceil(good["priceCount"] * (100 + percent) / 100)
        good["displayPriceChg"] = good["priceCount"] != good["origCost"]


def free_good(goods):
    """Roll once per new shelf. The saved zero price belongs to this slot even after a sale."""
    available = [good for good in goods if good["count"] and good["itemId"] != TOWER]
    if available and run_random.random() < economy("wrath.free_chance"):
        run_random.choice(available).update(priceCount=0, displayPriceChg=True)


class WrathRoute:
    def enter_map(self, current, progress):
        super().enter_map(current, progress)
        if plays_wrath(current):
            current["module"]["wrath"] = {"wraths": [], "newWrath": -1}

    def floor_entered(self, current):
        super().floor_entered(current)
        if not plays_wrath(current):
            return
        held = _held(current)
        floor = self.floor_number()
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        if any(fact["kind"] == "wrath_gain" and fact["floor"] == floor for fact in facts):
            return
        grade = current["game"]["modeGrade"]
        item = _draw(grade, floor, held, self.get_difficulty_buff_lst(grade), facts)
        if item is not None:
            gain_wrath(self, current, item)
        else:
            current["module"]["wrath"] = {"wraths": held, "newWrath": -1}

    def path_walked(self, current):
        super().path_walked(current)
        module = current["module"]
        if "wrath" in module and module["wrath"]["newWrath"] >= 0:
            module["wrath"]["newWrath"] = -1

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        buffs.extend(wrath_buffs(_held(self.player_data["rlv2"]["current"])))
        return buffs


ENTRY = ThemeModule(id="WRATH")
