"""rogue_3 探索者的银凇止境: 调查模式 (rogue_3_feature_explore), what holds in every investigation of the season."""
import re
from copy import deepcopy
from random import Random

from ....const.filepath import ENEMY_HANDBOOK_TABLE
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ...run_economy import economy, floor_value
from ..battle_report import report_events
from ..game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from ..items import available_run_relics
from ..map import stage_choices
from ..relic_draw import draw_relics
from ..nodes import NODE_KINDS, normal_run, register_host
from ..route import end_column, put_route_finale, put_scene
from .challenge import SAMI_MERCHANT, SAMI_TRAVELER
from .rules import REST_SCENE, WISH_SCENE, add_sigil, totem_definitions
from .totem_buff import supported_pool


FEATURE = "rogue_3_feature_explore"
TOOL_PAGE = "GAME_INIT_EXPLORE_TOOL"
# run progress: the highest level whose 调查嘉奖 was given
LEVEL_PAID = "exploreLevelPaid"
# The client counts 调查熟练度 only under this buff, and reports the sum under this key.
_COUNT_EXPERIENCE = {"key": "global_buff_normal", "blackboard": [{"key": "key", "valueStr": "rogue_3_enemy_exp"}]}
_REPORTED = "ROGUELIKE_EXP,SUM"
_ENEMY_LEVELS = ("NORMAL", "ELITE", "BOSS")
_NODES = {"cntBattleElite": "BATTLE_ELITE", "cntBattleBoss": "BATTLE_BOSS"}
_TOOLS_OFFERED = 3
_LAST_FLOOR = 5


def exploring(current):
    return current["game"]["mode"] == "CHALLENGE"


def _feature(theme, key):
    for _, buff in theme["relics"][FEATURE]["buffs"]:
        if buff["key"] == key:
            yield {field["key"]: field for _, field in buff["blackboard"]}


def may_retreat(run):
    """Whether a lost battle on this node only makes the squad fall back."""
    [rule] = _feature(roguelike_theme(run.theme_id), "resume_on_battle_fail")
    return run.node_type_name(run.get_current_node()) not in rule["node"]["valueStr"].split(",")


def add_tool_page(current):
    """Let the player choose the first 调查装备 after the squad."""
    tools = roguelike_theme(current["game"]["theme"])["exploreTools"]
    pages = current["player"]["pending"].copy()
    pages.insert(1, {"index": "e_3", "type": TOOL_PAGE, "content": {"initExploreTool": {
        "step": [], "items": {str(number): {"id": tool, "count": 1} for number, (tool, _) in enumerate(tools)},
    }}})
    for number, page in enumerate(pages, 1):
        [content] = page["content"].values()
        content["step"] = [number, len(pages)]
    current["player"]["pending"] = pages


def add_tool(current, item_id):
    tools = current["inventory"]["exploreTool"]
    number = 1 + sum(1 for _ in tools)
    tools[f"explore_{number}"] = {"id": item_id, "ts": int(faketime())}


def add_start_totems(run, current, *, hosted):
    pool = supported_pool(roguelike_theme(run.theme_id), totem_definitions(), hosted)
    rng = Random(f"{run.procedural_seed()}:start-totem")
    for item_id in rng.sample(pool, economy("explore.start_totems")):
        add_sigil(current, item_id, int(faketime()))


def battle_buffs(theme, current):
    """What an investigation adds to the buffs of a battle; the client looks for those of 调查装备 nowhere else."""
    return [deepcopy(_COUNT_EXPERIENCE), *(
        buff.copy() for _, tool in current["inventory"]["exploreTool"]
        for _, buff in theme["relics"][tool["id"]]["buffs"]
    )]


def _kill_experience(theme, fact):
    """The experience of the kills which a report without the client's own sum names; an unnamed one is ordinary."""
    worth = dict(zip(_ENEMY_LEVELS, map(int, theme["gameConst"]["exploreExpOnKill"].split(","))))
    handbook = const_json_loader[ENEMY_HANDBOOK_TABLE]["enemyData"]
    kills = fact.get("enemyKills", {})
    total = worth["NORMAL"] * max(0, fact["kills"] - sum(kills.values()))
    for enemy_id, count in kills.items():
        # A level can hold a variant under the id of an enemy and a number.
        known = next((name for name in (enemy_id, re.sub(r"_\d+$", "", enemy_id)) if name in handbook), None)
        total += count * worth["NORMAL" if known is None else handbook[known]["enemyLevel"]]
    return total


def battle_experience(run, battle_type):
    """The 调查熟练度 of the battle just reported; a lost one keeps what its kills gave."""
    theme = roguelike_theme(run.theme_id)
    facts = run.player_data.extra_save.save_obj[RUN_PROGRESS]["facts"]
    fact = next(fact for fact in reversed(facts) if fact["kind"] == "battle_finish")
    events = report_events(run.player_data, run.request_json, fact["stageId"], fact["won"])
    experience = events[_REPORTED] if _REPORTED in events else _kill_experience(theme, fact)
    more = sum(
        rule["ratio"]["value"] for rule in _feature(theme, "node_extra_exp")
        if fact["won"] and rule["node"]["valueStr"] == _NODES.get(battle_type)
    )
    used = sum(fact["kind"] == "totem_use" for fact in facts)
    bonus = economy("explore.experience_bonus") + used * economy("explore.totem_bonus")
    return int(experience * (1 + more) * (1 + bonus) + 1e-4)


def pay_terms():
    """A battle pays experience alone; only an investigation can add a ticket. As keywords of battle_rewards."""
    return {
        "relic_rule": (0, {}, 0),
        "ticket_weights": (economy("battle.ticket_weights"),) * economy("explore.battle_tickets"),
    }


def _level_relics(run, current, shown, seed):
    """One 调查嘉奖 for each level which has not had its own."""
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    level = current["player"]["property"]["level"]
    owed = level - progress.get(LEVEL_PAID, 1)
    progress[LEVEL_PAID] = level
    pool = available_run_relics(
        roguelike_theme(run.theme_id), current["inventory"], troop=current["troop"],
        grade=current["game"]["modeGrade"],
    )
    pool = [relic for relic in pool if relic[0] not in shown]
    drawn = draw_relics(Random(f"{seed}:level-relics:{level}"), pool, owed, economy("free.relic_rarity"))
    return [item_id for item_id, _ in drawn]


def _new_tools(theme, current, seed):
    held = {tool["id"] for _, tool in current["inventory"]["exploreTool"]}
    tools = [tool for tool, _ in theme["exploreTools"] if tool not in held]
    return Random(f"{seed}:explore-tools").sample(tools, min(_TOOLS_OFFERED, len(tools)))


def finish_reward(run, current, won, reward):
    """Turn the common reward page of a battle into that of an investigation."""
    theme = roguelike_theme(run.theme_id)
    seed = f"{run.procedural_seed()}:{current['player']['cursor']['zone']}:{run.get_current_node()['index']}"
    # A won battle puts its ingots first.
    groups = reward["rewards"][1:] if won else reward["rewards"]
    boss = run.node_type_name(run.get_current_node()) == "BATTLE_BOSS"
    if won and boss and (tools := _new_tools(theme, current, seed)):
        groups.append({"done": False, "items": _options(tools)})
    shown = {item["id"] for group in groups for item in group["items"]}
    groups += [
        {"done": False, "exDrop": False, "exDropSrc": "LEVEL_UP_EXTRA", "items": _options([item_id])}
        for item_id in _level_relics(run, current, shown, seed)
    ]
    reward["rewards"] = [{**group, "index": index} for index, group in enumerate(groups)]


def shop_relic_slots(run, current):
    """The places which 收藏品, 支援道具 and 密文板 share on a shelf of fixed size, beside tickets and 设备维护装置."""
    tickets = floor_value(economy("shop.ticket_slots"), run.logical_floor(current["player"]["cursor"]["zone"]))
    return economy("explore.shop_goods") - tickets - 1


def _options(item_ids):
    return [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(item_ids)]


def shape_floor(run, zone, floor, seed, types):
    """Close the last floor with the 险路恶敌 of the investigation and mix in the battles of other floors."""
    nodes = zone["nodes"]
    if floor == _LAST_FLOOR:
        # The 命运所指 of the ordinary floor stands before its boss.
        boss = end_column(nodes, types["boss"])
        for index, node in list(nodes.items()):
            if node["pos"]["x"] == boss:
                del nodes[index]
        stage = Random(f"{seed}:explore-boss").choice(economy("explore.final_bosses"))
        put_route_finale(zone, run.get_node_idx, types["boss"], None, stage, boss - 1)
    if chance := economy("explore.foreign_battle_chance"):
        _mix_battles(run, nodes, floor, chance, Random(f"{seed}:foreign-battles:{floor}"), types)


def _waits_on(current, progress, zone_key, node):
    """Whether the player stands on this node, has not finished it and has no page."""
    player = current["player"]
    cursor, node_id = player["cursor"], node["index"]
    return (
        not len(player["pending"]) and str(cursor["zone"]) == zone_key and cursor["position"] is not None
        and cursor["position"].copy() == node["pos"].copy()
        and not any(
            fact["kind"] == "node_complete" and str(fact["zoneIndex"]) == zone_key and fact["nodeId"] == node_id
            for fact in progress.get("facts", ())
        )
    )


def repair_own_floors(run):
    """A saved run of 03 or 07 from the time of their own floors: 得偿所愿 and 安全的角落 open as on the ordinary map."""
    current = run.player_data["rlv2"]["current"]
    progress = run.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
    if current["game"]["predefined"] not in (SAMI_MERCHANT, SAMI_TRAVELER) or not normal_run(run):
        return
    wish = NODE_KINDS["WISH"]
    for zone_key, zone in current["map"]["zones"]:
        for node_id, node in zone["nodes"]:
            if node["type"] == wish and "realContent" not in node:
                put_scene(node, wish, WISH_SCENE)
                register_host(progress, zone_key, node_id, "WISH")
                if _waits_on(current, progress, zone_key, node):
                    run.show_story_scene(WISH_SCENE)
    page = roguelike_pending(current, "SCENE")
    if page is not None and page["content"]["scene"]["id"] == REST_SCENE:
        if list(page["content"]["scene"]["choices"].copy()) == ["choice_leave"]:
            run.show_story_scene(REST_SCENE)
    if progress.pop("samiMerchantWish", None) is not None and roguelike_pending(current, "BATTLE_REWARD") is not None:
        run.show_story_scene(WISH_SCENE)


def _mix_battles(run, nodes, floor, chance, rng, types):
    battles, _, _ = stage_choices(run.theme_id)
    for name, kind in (("battle", "n"), ("elite", "e")):
        cells = [node for node in nodes.values() if node["type"] == types[name]]
        pool = [
            stage for other in range(1, _LAST_FLOOR + 1) if other != floor for stage in battles[other, kind]
        ]
        moved = [node for node in cells if rng.random() < chance]
        for node, stage in zip(moved, rng.sample(pool, len(moved))):
            node["stage"] = stage
