"""act1sandbox 沙中之火: 建设之路, research goals and what stays between runs."""
import re
from copy import deepcopy

from ...run_economy import economy
from ..sandbox_1.upgrades import block_upgrades
from . import map
from .goods import PREFIX, gain
from .parts import Part
from .stamina import show
from .table import rules, topic_data
from .world import error, told


STORE = "opening_act1sandbox_tech"
_PENDING = STORE + "_pending"
# The lines of the tree, by the official names of their nodes.
_STOCK = {"行囊扩容-木": "wood", "行囊扩容-石": "stone", "行囊扩容-铁": "iron"}
_DRINKS = "行囊扩容-粮"
_CARRY = "未雨绸缪"
_FARM = "改良土壤"
_LOOK = "观测员"
# Each node of a line adds the rune of its rank in the line.
_LEVEL_RUNES = {
    "坚固驻扎": "sandbox_tech_baselife_lv", "防御工事": "sandbox_tech_basedef_lv", "新型建材": "sandbox_tech_shelter_lv",
    "建筑材料学": "sandbox_tech_buildlife_lv", "建筑结构优化": "sandbox_tech_builddef_lv",
    "机械化": "sandbox_tech_buildcost_lv",
}
# 抽水泵 takes only the fastest of its speeds.
_WATER, _WATER_RUNE = "兴修水利", "sandbox_tech_water_lv"
_SINGLE_RUNES = {"战略视野": "sandbox_tech_deployview", "反追踪": "sandbox_tech_showenemy"}
_V1_BASE = "trap_408_xbbase"
_CAVE = 7
_CAVE_LEADERS = ("enemy_7009_mtmoun", "enemy_7010_bldrgn", "enemy_7011_paki")
_BATTLE_MARK, _SCOUT_MARK = "node_upgrade_battle", "node_upgrade_scout"


def _number(tech_id):
    return int(tech_id.rsplit("_", 1)[1])


def _owned(world):
    table = world.detail["developmentData"]
    return [table[key] for key in world.theme["tech"]["unlock"].copy()]


def _count(world, name):
    return sum(node["techName"] == name for node in _owned(world))


def lit_names(world):
    return {node["techName"] for node in _owned(world)}


def carry_slots(world):
    """What the lit nodes add to the capacity of 跨域通讯."""
    return _count(world, _CARRY)


def farm_chance(world):
    """Percent chance that a planter yields twice."""
    return sum(int(re.search(r"(\d+)%", node["rawDesc"])[1]) for node in _owned(world) if node["techName"] == _FARM)


def adapt(detail):
    """Tell on the page what a node needs, and aim the base runes at the trap of the home level."""
    gates, research = rules()["techLimits"], rules()["research"]
    for key, node in detail["developmentData"].items():
        limit = gates[rules()["techLimitOf"][key]]
        if limit:
            node["rawDesc"] += f"（累计投入{limit}建设点数后开放）"
        if key in research:
            node["rawDesc"] += f"\n研究项目：{research[key]}"
    trap = topic_data()["local"]["homeTrap"]["key"]
    for key, row in detail["runeDatas"].items():
        if not key.startswith("sandbox_tech_"):
            continue
        for rune in list(row["runes"]):
            for entry in rune["blackboard"]:
                if entry["valueStr"] is None:
                    entry["key"] = entry["key"].lower()
            if trap != _V1_BASE and any(entry["valueStr"] == _V1_BASE for entry in rune["blackboard"]):
                copy = deepcopy(rune)
                for entry in copy["blackboard"]:
                    if entry["valueStr"] == _V1_BASE:
                        entry["valueStr"] = trap
                row["runes"].append(copy)


def _runes(world):
    table = world.detail["developmentData"]
    owned = set(world.theme["tech"]["unlock"].copy())
    ranks, runes, water = {}, [], 0
    for key in sorted((key for key, _ in table), key=_number):
        name = table[key]["techName"]
        ranks[name] = ranks.get(name, 0) + 1
        if key not in owned:
            continue
        if name in _LEVEL_RUNES:
            runes.append(f"{_LEVEL_RUNES[name]}{ranks[name]:02}")
        elif name in _SINGLE_RUNES:
            runes.append(_SINGLE_RUNES[name])
        elif name == _WATER:
            water = max(water, ranks[name])
    if water:
        runes.append(f"{_WATER_RUNE}{water:02}")
    return runes


def unlock(world, request):
    """Light a node with 建设点数, between runs or during one."""
    if world.decided():
        return world.refused()
    key, table, tech = request["techId"], world.detail["developmentData"], world.theme["tech"]
    owned = tech["unlock"].copy()
    if key in owned:
        return {}
    if key in pending(world):
        use_point(world, key)
        return {}
    node = table[key]
    if node["frontNodeId"] and node["frontNodeId"] not in owned:
        return error("The node before this one is not lit")
    if sum(table[other]["tokenCost"] for other in owned) < rules()["techLimits"][rules()["techLimitOf"][key]]:
        return told("累计投入的建设点数不足，这一阶段尚未开放。")
    if tech["token"] < node["tokenCost"]:
        return error("Not enough 建设点数")
    tech["token"] -= node["tokenCost"]
    tech["unlock"] = [*owned, key]
    if not world.refused():
        # A recipe lit during a run reaches the workshop at once.
        from .economy import refresh

        refresh(world)
    return {}


def research(world, number):
    """Award the node's 定向点数 once, refunding a node already bought."""
    key = f"{PREFIX}tech_{number}"
    table, tech = world.detail["developmentData"], world.theme["tech"]
    done = world.player_data.extra_save.save_obj.setdefault(STORE, [])
    owned = tech["unlock"].copy()
    if key in done or len(owned) == len(table):
        return
    done.append(key)
    if key in owned:
        tech["token"] += table[key]["tokenCost"]
    else:
        world.player_data.extra_save.save_obj.setdefault(_PENDING, []).append(key)


def pending(world):
    return world.player_data.extra_save.save_obj.get(_PENDING, [])


def use_point(world, key):
    """Light a researched node without the prerequisite or the expense."""
    from .economy import refresh

    pending(world).remove(key)
    tech = world.theme["tech"]
    tech["unlock"] = [*tech["unlock"].copy(), key]
    if world.refused():
        return
    name = world.detail["developmentData"][key]["techName"]
    if name == _LOOK:
        map.scout(world, 1)
    elif name in _SINGLE_RUNES:
        runes = world.theme["buff"]["rune"]
        runes["global"] = [*runes["global"].copy(), _SINGLE_RUNES[name]]
    else:
        refresh(world)


def note_built(world, count):
    world.run["tech"]["built"] += count


def note_block(world, node_id):
    """Remember the blocks that became 营垒 or 岗哨 in this run."""
    main = world.main
    marks = world.run["tech"]["marks"]
    for mark in block_upgrades(world.detail, main["map"]["node"][node_id], main["stage"]["node"][node_id]):
        blocks = marks.setdefault(mark, [])
        if node_id not in blocks:
            blocks.append(node_id)


def _goals(world, result):
    """The research goals that this run met, by node number."""
    notes = world.run["tech"]
    marks = notes["marks"]
    camps, posts = (len(marks.get(mark, ())) for mark in (_BATTLE_MARK, _SCOUT_MARK))
    raids = sum(world.run["beaten"].values()) if "beaten" in world.run else 0
    drinks = world.run["poured"] if "poured" in world.run else 0
    met = {
        49: result == "abort", 50: result == "success", 54: world.day > 6, 55: raids >= 1, 56: camps >= 2,
        57: camps >= 3, 58: notes["caves"] >= 1, 59: notes["built"] >= 3, 60: world.day > 8, 61: raids >= 2,
        62: drinks >= 1200, 63: posts >= 2, 64: posts >= 3,
    }
    return [number for number, done in met.items() if done]


def _created(world):
    world.run["tech"] = {"built": 0, "caves": 0, "marks": {}}
    stock, drinks = {}, 0
    for node in _owned(world):
        if node["techName"] in _STOCK:
            item = PREFIX + _STOCK[node["techName"]]
            stock[item] = stock.get(item, 0) + int(re.search(r"\d+", node["rawDesc"])[0])
        elif node["techName"] == _DRINKS:
            drinks += int(re.search(r"\d+", node["rawDesc"])[0])
    gain(world, stock)
    if drinks:
        world.theme["cook"]["drink"] += drinks
        show(world)
    world.theme["buff"]["rune"]["global"] = world.theme["buff"]["rune"]["global"].copy() + _runes(world)
    if scouts := _count(world, _LOOK):
        map.scout(world, scouts)


def _battle_finished(world, attempt, output, outcome):
    if world.main["map"]["node"][attempt["node"]]["type"] != _CAVE:
        return
    world.run["tech"]["caves"] += sum(
        row["key"]["entityId"] in _CAVE_LEADERS and bool(row["value"].get("isDead")) and not row["value"].get("hpRatio")
        for row in output.get("entityStatus") or ()
    )


def _ended(world, result, _points):
    for number in _goals(world, result):
        research(world, number)
    # 模块演算设施 adds 建设点数 while the tree is unfinished.
    home = world.main["stage"]["node"][topic_data()["local"]["homeNode"]]["building"].copy()
    modules = sum(row["key"] == PREFIX + "building_27" and row["hpRatio"] > 0 for row in home)
    if modules and len(world.theme["tech"]["unlock"].copy()) < len(world.detail["developmentData"]):
        points = modules * economy("tech.module_points")
        world.theme["tech"]["token"] += points
        world.main["report"]["settle"]["techToken"] += points


ENTRY = Part(
    id="tech", created=_created, battle_finished=_battle_finished, ended=_ended, actions={"unlockTech": unlock},
)
