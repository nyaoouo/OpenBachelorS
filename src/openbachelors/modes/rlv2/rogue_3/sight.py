"""rogue_3 探索者的银凇止境: 抗干扰指数 as the sight of the squad (modules.rogue_3.vision.visionDatas).

https://prts.wiki/w/探索者的银凇止境#抗干扰指数与节点勘察
"""
from random import Random

from ....mission.missions import copy_mission_state
from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..progress import season_rules
from ..relic_draw import draw_relics
from ..route import STORY, theme_module
from ..side_route import side_steps
from ..wish import WISH_NODES
from .change import survey_changes
from .rules import THEME, max_vision
from .totem_buff import origin_node


# Torappu.PlayerNodeForesightType
NORMAL, HIDE_INVISIBLE, HIDE_BATTLE, PRESAGE = range(4)
# Torappu.RoguelikeEventType
BATTLE, ELITE, BOSS, WISH, SHOP, STORY_HIDDEN = 1, 2, 4, 512, 4096, 65536
ALWAYS_CLEAR = (BOSS, STORY, STORY_HIDDEN)
# The badge of 密文板 巡视.
SURVEY_BADGE = "node_effect_B_E1_a"
# Run progress: node ids by zone which a 密文板 changed, and the relics a surveyed 诡意行商 has yet to put out.
RAISED, GOODS = "samiRaised", "samiSurveyGoods"
SURVEY_KEYS = ("battle", "wish", "battleShop")


def refresh_sight(run):
    """Set how every node of the floor shows from the index and the place of the squad."""
    current = run.player_data["rlv2"]["current"]
    if run.procedural_seed() is None or "vision" not in current["module"]:
        return
    cursor, zones = current["player"]["cursor"], current["map"]["zones"]
    zone_key = str(cursor["zone"])
    if zone_key not in zones:
        return
    sight = theme_module(THEME, "vision")["visionDatas"][str(min(current["module"]["vision"]["value"], max_vision()))]
    nodes = zones[zone_key]["nodes"]
    plain = copy_mission_state(nodes)
    position = cursor["position"].copy() if cursor["position"] is not None else None
    origin = origin_node(plain, position)
    ahead = {(step["x"], step["y"]) for step in origin["next"]}
    ahead.update(side_steps(plain).get((origin["pos"]["x"], origin["pos"]["y"]), ()))
    passed = {
        (step["position"]["x"], step["position"]["y"]) for step in current["player"]["trace"].copy()
        if step["zone"] == cursor["zone"]
    }
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    raised = progress[RAISED][zone_key] if RAISED in progress and zone_key in progress[RAISED] else ()
    surveyed = []
    for node_id, node in plain.items():
        place = (node["pos"]["x"], node["pos"]["y"])
        if place in passed or node["type"] in ALWAYS_CLEAR:
            shown = NORMAL
        elif place in ahead and (sight["canForesee"] or SURVEY_BADGE in node.get("attach", ())):
            shown = PRESAGE
        elif place[0] - origin["pos"]["x"] < sight["dividedDis"] or node_id in raised:
            shown = NORMAL
        else:
            shown = HIDE_BATTLE if node["type"] in (BATTLE, ELITE) else HIDE_INVISIBLE
        if shown != node.get("visibility", NORMAL):
            nodes[node_id]["visibility"] = shown
        _set_survey(nodes[node_id], node, _survey(run, current, node) if shown == PRESAGE else None)
        if shown == PRESAGE:
            surveyed.append(node_id)
    survey_changes(run, current, surveyed)


def first_entry(run, current, position):
    """Whether the squad is about to enter this node for the first time."""
    cursor, zones = current["player"]["cursor"], current["map"]["zones"]
    zone_key = str(cursor["zone"])
    return zone_key in zones and run.get_node_idx(position["x"], position["y"]) in zones[zone_key]["nodes"] and not any(
        step["zone"] == cursor["zone"] and step["position"] == position for step in current["player"]["trace"].copy()
    )


def raise_sight(run, zone_index, node_ids):
    """Nodes which a 密文板 changed show at least as usual from then on."""
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    raised = progress.setdefault(RAISED, {}).setdefault(str(zone_index), [])
    raised.extend(node_id for node_id in node_ids if node_id not in raised)


def _set_survey(node, plain, survey):
    """Write the previews of a node, or take them away; the scene of a node stays as it is."""
    content = plain.get("realContent", {})
    stale = [key for key in SURVEY_KEYS if key in content and key not in (survey or ())]
    if survey is None and "realContent" in plain and len(stale) == len(content):
        del node["realContent"]
        return
    for key in stale:
        del node["realContent"][key]
    if survey is None:
        return
    if "realContent" not in plain:
        node["realContent"] = survey
        return
    for key, value in survey.items():
        if content.get(key) != value:
            node["realContent"][key] = value


def _survey(run, current, node):
    # The client reads both lists of every surveyed node.
    return {"battle": [], "wish": [], **SURVEYS.get(node["type"], lambda *_: {})(run, current, node)}


def _battle(run, current, node):
    if "stage" not in node or not season_rules(current["game"]):
        return {}
    return {"battle": [item for offered in run.totem_offers(current, node, node["stage"]) for item in offered]}


def _wish(run, current, node):
    if WISH_NODES.content(run) is None:
        return {}
    key = run.node_record_key(node["index"])
    records = run.player_data.extra_save.save_obj[RUN_PROGRESS].get(WISH_NODES.bucket, {})
    picks = records[key]["picks"] if key in records and "picks" in records[key] else WISH_NODES.draw_picks(run, key)
    return {"wish": [picks[choice] for choice in WISH_NODES.offer(run, picks)]}


def _shop(run, current, node):
    """Promise some relics of the shelf, which the merchant puts out on the first visit; a robbed one has none."""
    if run.merchant_robbed():
        return {"battleShop": {"goods": [], "hasShopBoss": False}}
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    key = run.node_record_key(node["index"])
    floor = run.logical_floor(current["player"]["cursor"]["zone"])
    pool = run.shop_relic_pool(current, floor)
    open_ids = {item_id for item_id, _ in pool}
    promised = progress[GOODS][key] if GOODS in progress and key in progress[GOODS] else []
    goods = [item_id for item_id in promised if item_id in open_ids]
    rest = [pair for pair in pool if pair[0] not in goods]
    if missing := min(economy("sight.shop_relics") - len(goods), len(rest)):
        rng = Random(f"{run.procedural_seed()}:survey-shop:{key}")
        goods += [item_id for item_id, _ in draw_relics(rng, rest, missing, run.shelf_rarity(current))]
    if goods != promised:
        progress.setdefault(GOODS, {})[key] = goods
    return {"battleShop": {"goods": goods, "hasShopBoss": run.may_rob_merchant(current)}}


def stock_surveyed(run, current, relics, shelf):
    """The shelf of the first visit with the promised relics in front, in place of drawn ones as far as there are some."""
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    if GOODS not in progress or (promised := progress[GOODS].pop(run.node_record_key(), None)) is None:
        return shelf
    front = [pair for pair in relics if pair[0] in promised]
    return (front + [pair for pair in shelf if pair not in front])[:max(len(shelf), len(front))]


SURVEYS = {BATTLE: _battle, ELITE: _battle, WISH: _wish, SHOP: _shop}
