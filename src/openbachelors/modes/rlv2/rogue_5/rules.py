import logging
from math import inf
from random import Random

from ...run_economy import economy
from ..game import (
    NORMAL_ENDING_TIMES,
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    queue_roguelike_settlement,
    record_roguelike_visit,
)
from ....util.faketime import faketime
from ..battle_pay import ELITE, default_relic_rule
from ..expedition import (
    EXPEDITION_NODES,
    EXPEDITION_RUN,
    HOSTED_EXPEDITION,
    merged_return_report,
    return_report_chars,
    sendable_operators,
)
from ..relic_gifts import FLOOR_ENTERED, zone_rows
from ..relics import discount_goods
from ..items import DIRECT_RESOURCES, apply_run_resource
from ..map import available_stages, random_columns, stage_choices
from ..nodes import NODE_HOSTS, register_host
from ..progress import ordinary_map
from ..recruit import candle_recruit_delta
from ..route import STORY, add_route_exit, column_cells, end_column, foot_cell, insert_cell, put_scene
from ..scene import INCIDENT, client_reward_preview
from ..shop import shop_content
from ..event_battle import node_battle, offer_node_battle
from ..side_route import add_side_route
from .ending_2 import (
    body_after_battle,
    body_choice,
    body_hidden_group,
    offer_body_route,
    body_sky_ready,
)
from .candle import (
    YAN_CANDLE_BUFF,
    YAN_CANDLE_TICKET,
    YAN_SCOUT_CHOICE,
    candle_available,
    candle_candidates,
    candle_depart,
    candle_mark,
    candle_return,
    candle_ticket,
)
from .ending_3 import (
    clarity_choice,
    clarity_claim,
    clarity_finish,
    clarity_reward,
    offer_clarity_route,
    clarity_sky,
    clarity_squad,
)
from .memory import (
    YAN_MOJI,
    YAN_RECORDING,
    YAN_SCOPE,
    prepare_memory_battle_earn,
    memory_choice,
    memory_claim,
    memory_draw,
    memory_recording_reward,
    offer_memory_route,
    recording_bound,
)
from .ending_5 import (
    fifth_choice,
    fifth_destination,
    fifth_finish,
    fifth_restore,
    fifth_squad,
)
from .copper import (
    active_coins,
    DIVINATION_KIT,
    FREEZE_TALENT,
    KEPT_COINS,
    enable_redraw_freeze,
    grant_divination_kit,
    initialize_squad_copper,
    next_coin_key,
    sync_redraw_cost,
    change_target,
    divination_kit_gain,
    first_layer,
    throw_record,
    coin_ticket_changes,
    drawn_keys,
    drawn_levels,
    freeze_price,
    gild_target,
    redraw_price,
)
from .nodes import HOSTED_DRAW, NodeHooks
from .sky import SCENES as SKY_HOST, has_sky, in_sky
from .sky_gate import GATE_NODE
from .sky_map import ZONE_INDEXES
from .trial import CAMP_TRIALS
from .refresh import spend_kit, kit_count
from .wrath import free_good, mark_up, merchant_level
from .squads import (
    SQUAD_RELIC_POOLS,
    apply_merchant_discount,
    squad_fields,
    squad_relic,
)
from .stash import (
    REMIX_BAND,
    STASH_FLOOR,
    STASH_HEAL,
    STASH_KEY,
    STASH_LIMIT_KEY,
    STASH_LEAVE_CHOICE,
    STASH_NODE,
    STASH_NODE_POSITION,
    STASH_SCENE,
    STASH_STATE,
    STASH_TALENTS,
    STASH_USE_CHOICE,
    floor_stash_grants,
    stash_entry,
    stash_limit,
    stash_node_hope,
    stash_use_event,
)


logger = logging.getLogger(__name__)

THEME = "rogue_5"
ROUTE = "yanRoute"
PORTAL = "scene_ro5_portal1_enter"
PORTAL_READY = "scene_ro5_portal1_1"
MOTH = "scene_ro5_heaven3_enter"
MOTH_PAID = "scene_ro5_heaven3_1"
SHRINE = "scene_ro5_end1_enter"
SHRINE_RITUAL = "scene_ro5_end1_1"
SHRINE_DEFAULT = "scene_ro5_end1_2"
INK = "rogue_5_relic_final_3"
TABLET = "rogue_5_relic_final_4"
MOTH_PAY = "choice_ro5_heaven3_1"
SHRINE_OFFER = "choice_ro5_end1_1"
SHRINE_CONTINUE = "choice_ro5_end1_2"
INK_PRICE = 30
BODY_BOSS = "ro5_b_5"
ALTERED_BODY_BOSS = "ro5_b_5_b"  # 往昔难忆, the 奉碑行仪 of a boss which 无墨长卷 altered
ALTERED_SHRINE = ("choice_ro5_end1_3", "choice_ro5_end1_4")
BODY_ENDING = "ro5_ending_2"
SCOUT = "scene_ro5_scout_enter"
SCOUT_SENT = "scene_ro5_scout_3"
SMOKE = "rogue_5_relic_legacy_151"
CANDLE_CAMP = "scene_ro5_camp1_enter"
CANDLE_CAMP_DONE = "scene_ro5_camp1_1"
GILD_HOST = "scene_ro5_gild1_enter"
GILD_DONE = "scene_ro5_gild1_5"
GILD_LEFT = "scene_ro5_gild1_1"
YAN_COPPER_SCREENS = ("DRAW_COPPER", "CHANGE_COPPER", "GILD_COPPER")
SNAPSHOT_TALENTS = STASH_TALENTS | {FREEZE_TALENT}
CANDLE_BORROW = "choice_ro5_camp1_3"
CANDLE_BORROWS = (CANDLE_BORROW, "choice_ro5_camp2_3")
# Run progress of `yanStash`: the operators a 引烛 took along from a 先行一步.
CANDLE_SCOUTS = "candleScouts"
BOARD = "scene_ro5_bosslokk_enter"
BOARD_OPEN = "scene_ro5_bosslokk_1"
BOARD_TAKEN = "scene_ro5_bosslokk_2"
BOARD_FLIP = "choice_ro5_bosslokk_1"
BOARD_TAKE = "choice_ro5_bosslokk_2"
CLARITY_CAMP = "scene_ro5_camp2_enter"
CLARITY_CAMP_DONE = "scene_ro5_camp2_1"
CAMP_DONE = {CANDLE_CAMP: CANDLE_CAMP_DONE, CLARITY_CAMP: CLARITY_CAMP_DONE}
CLARITY_START = "choice_ro5_camp2_5"
CLARITY_STAGE = "ro5_dv_5"
CLOUD = "rogue_5_relic_final_1"
# 拆解岁护 of both 烛堂: 不息 with its 票券, and the scenes it leads through.
UNCEASING = "rogue_5_relic_final_10"
UNCEASING_KITS = 9
UNCEASING_ASK = ("choice_ro5_camp1_6", "choice_ro5_camp2_6")
UNCEASING_TAKE = ("choice_ro5_camp1_7", "choice_ro5_camp2_7")
UNCEASING_LEAVE = ("choice_ro5_camp1_8", "choice_ro5_camp2_8")
UNCEASING_SHOWN = ("scene_ro5_camp1_2", "scene_ro5_camp2_2")
UNCEASING_TAKEN = ("scene_ro5_camp1_3", "scene_ro5_camp2_3")
BRUSH = "scene_ro5_end2_enter"
BRUSH_DONE = "scene_ro5_end2_1"
BRUSH_CLOSE = "choice_ro5_end2_1"
CLARITY_BOSS = "ro5_b_6"
CLARITY_ACTIONS = (BOARD_FLIP, BOARD_TAKE, CLARITY_START, BRUSH_CLOSE)
CLARITY_SCENE_ORIGINS = {
    SCOUT_SENT: SCOUT, CANDLE_CAMP: CANDLE_CAMP, CANDLE_CAMP_DONE: CANDLE_CAMP,
    BOARD: BOARD, BOARD_OPEN: BOARD, BOARD_TAKEN: BOARD, CLARITY_CAMP: CLARITY_CAMP, CLARITY_CAMP_DONE: CLARITY_CAMP,
    BRUSH: BRUSH, BRUSH_DONE: BRUSH,
    **dict(zip(UNCEASING_SHOWN, (CANDLE_CAMP, CLARITY_CAMP))), **dict(zip(UNCEASING_TAKEN, (CANDLE_CAMP, CLARITY_CAMP))),
}
MEMORY_MARKET = "scene_ro5_market_enter"
MEMORY_PROMPT = "scene_ro5_market_19"
MEMORY_PAID = "scene_ro5_market_20"
MEMORY_GAZE = "scene_ro5_portal5_enter"
MEMORY_FACE = "scene_ro5_portal5_4"
PAST_GATE = "scene_ro5_portalboss_enter"
FIFTH_PLAN = "scene_ro5_end4_enter"
FIFTH_SHADE = "scene_ro5_end4_1"
FIFTH_DEFAULT = "scene_ro5_end4_2"
FIFTH_VARIANT = "scene_ro5_end4_3"
MEMORY_ACTIONS = ("choice_ro5_market_31", "choice_ro5_market_32", "choice_ro5_portal5_7", "choice_ro5_portal5_8")
FIFTH_ACTIONS = tuple(f"choice_ro5_end4_{number}" for number in range(1, 11))
FIFTH_STAGES = ("ro5_b_10", "ro5_b_10_b", *(f"ro5_b_9_{suffix}" for suffix in "abcde"))
MEMORY_SCENES = {
    MEMORY_MARKET: MEMORY_MARKET, MEMORY_PROMPT: MEMORY_MARKET, MEMORY_PAID: MEMORY_MARKET,
    MEMORY_GAZE: MEMORY_GAZE, MEMORY_FACE: MEMORY_GAZE,
}
FIFTH_SCENES = (FIFTH_PLAN, FIFTH_SHADE, FIFTH_DEFAULT, FIFTH_VARIANT)
GATE_PASSAGES = (MEMORY_GAZE, PAST_GATE)  # gates which stand among the nodes of a floor, not at its end
SCROLL = "scene_ro5_scout_4"
SCROLL_READY = "scene_ro5_scout_5"
SCROLL_AGAIN = "scene_ro5_scout_6"
ENROL_FIRST, ENROL_MORE = "choice_ro5_scout_4", "choice_ro5_scout_5"
HUNT = "scene_ro5_end3_enter"
HUNT_READY = "scene_ro5_end3_1"
SKY_ZONE = "zone_sky_1"
SKY_SHOP = "zone_sky_1_shop"
EMBERS = "rogue_5_sky_ap"
BOX = "rogue_5_relic_final_5"
BOARD_RELIC = "rogue_5_relic_final_2"
SCROLL_RELIC = "rogue_5_relic_final_6"
BOX_HP_COST = 5
SKY_EMBER_COST = 1
DEFAULT_BOSS = "ro5_b_4"
ALTERED_BOSS = "ro5_b_4_b"
HUNT_BOSS = "ro5_b_7"
HUNT_ENDING = "ro5_ending_4"
SCENE_CHOICES = {
    PORTAL: ("choice_ro5_portal1_1", "choice_leave"),
    PORTAL_READY: ("choice_ro5_portal1_2", "choice_leave"),
    MEMORY_MARKET: (MEMORY_ACTIONS[0], "choice_leave"),
    MEMORY_PROMPT: (MEMORY_ACTIONS[1], "choice_ro5_market_34", "choice_leave"),
    MEMORY_PAID: ("choice_ro5_market_33", "choice_leave"),
    MEMORY_GAZE: (MEMORY_ACTIONS[2], "choice_leave"),
    MEMORY_FACE: (MEMORY_ACTIONS[3], "choice_leave"),
    FIFTH_PLAN: ("choice_ro5_end4_1", "choice_ro5_end4_2"),
    FIFTH_SHADE: tuple(f"choice_ro5_end4_{number}" for number in (4, 5, 7, 6, 10, 8)),
    FIFTH_DEFAULT: ("choice_ro5_end4_3",),
    FIFTH_VARIANT: ("choice_ro5_end4_9",),
    MOTH: (MOTH_PAY, "choice_leave"),
    MOTH_PAID: ("choice_leave",),
    SHRINE: (SHRINE_OFFER, SHRINE_CONTINUE),  # ALTERED_SHRINE once the boss is altered
    SHRINE_RITUAL: ("choice_leave",),
    SHRINE_DEFAULT: ("choice_leave",),
    SCOUT: (ENROL_FIRST, ENROL_MORE, YAN_SCOUT_CHOICE, "choice_leave"),
    SCOUT_SENT: ("choice_leave",),
    CANDLE_CAMP: (CAMP_TRIALS[0], CANDLE_BORROW, UNCEASING_ASK[0], "choice_leave"),
    CANDLE_CAMP_DONE: ("choice_leave",),
    GILD_HOST: ("choice_leave",),
    GILD_DONE: ("choice_leave",),
    GILD_LEFT: ("choice_leave",),
    BOARD: (BOARD_FLIP, "choice_leave"),
    BOARD_OPEN: (BOARD_TAKE, "choice_leave"),
    BOARD_TAKEN: ("choice_leave",),
    CLARITY_CAMP: (CLARITY_START, CAMP_TRIALS[1], CANDLE_BORROWS[1], UNCEASING_ASK[1], "choice_leave"),
    CLARITY_CAMP_DONE: ("choice_leave",),
    **{scene: ways for scene, *ways in zip(UNCEASING_SHOWN, UNCEASING_TAKE, UNCEASING_LEAVE)},
    **dict.fromkeys(UNCEASING_TAKEN, ("choice_leave",)),
    BRUSH: (BRUSH_CLOSE,),
    BRUSH_DONE: ("choice_leave",),
    SCROLL: ("choice_ro5_scout_6",),
    SCROLL_READY: ("choice_leave",),
    SCROLL_AGAIN: ("choice_leave",),
    HUNT: ("choice_ro5_end3_1",),
    HUNT_READY: ("choice_leave",),
}


def add_node(nodes, node_index, x, y, kind, **content):
    position = {"x": x, "y": y}
    key = node_index(x, y)
    nodes[key] = {"index": key, "pos": position, "type": kind, "next": [], **content}
    return nodes[key]


# `end` is the number of the column which ends the floor before the route adds to it.
def add_sky_detour(nodes, node_index, end, shop_type, *, offer_moth=False):
    if offer_moth:
        ordinary_exit = next(node for node in nodes.values() if node.get("zone_end"))
    portal = add_node(nodes, node_index, end, 2, INCIDENT, realContent={"scene": PORTAL})
    merchant = add_node(nodes, node_index, end + 1, 2, shop_type, realContent={"shop": SKY_SHOP})
    scout = add_node(nodes, node_index, end + 2, 2, INCIDENT, realContent={"scene": SCOUT})
    exit_node = add_node(nodes, node_index, end + 3, 2, shop_type, zone_end=True)
    portal["next"] = [merchant["pos"], exit_node["pos"]]
    merchant["next"] = [scout["pos"]]
    scout["next"] = [exit_node["pos"]]
    if offer_moth:
        moth = add_node(nodes, node_index, end + 1, 1, INCIDENT, realContent={"scene": MOTH})
        portal["next"].append(moth["pos"])
        add_route_exit({"nodes": nodes}, node_index, moth, merchant["pos"])
        moth["next"].append(ordinary_exit["pos"])
    for node in column_cells(nodes, end - 1):
        node["next"].append(portal["pos"])


def add_foot_scene(nodes, node_index, column, scene):
    """A scene of the candle route at the foot of a random column."""
    put_scene(foot_cell(nodes, node_index, column), INCIDENT, scene)


def add_passage(nodes, node_index, end, scenes):
    """The nodes of a floor with these scenes in columns of their own before column `end`, one after the other."""
    if not scenes:
        return nodes

    def moved(pos):
        return {**pos, "x": pos["x"] + len(scenes)} if pos["x"] >= end else pos

    onward = []
    for node in nodes.values():
        if node["pos"]["x"] == end - 1:
            onward += [pos for pos in node["next"] if pos["x"] == end and pos not in onward]
            node["next"] = [*(pos for pos in node["next"] if pos["x"] != end), {"x": end, "y": 0}]
        else:
            node["next"] = [moved(pos) for pos in node["next"]]
    placed = {}
    for node in nodes.values():
        node["pos"] = moved(node["pos"])
        node["index"] = node_index(node["pos"]["x"], node["pos"]["y"])
        placed[node["index"]] = node
    for column, scene in enumerate(scenes, end):
        kind = GATE_NODE if scene in GATE_PASSAGES else INCIDENT
        node = add_node(placed, node_index, column, 0, kind, realContent={"scene": scene})
        node["next"] = [{"x": column + 1, "y": 0}]
    node["next"] = [moved(pos) for pos in onward]
    return placed


def add_clarity_detour(nodes, node_index, end, state):
    portal = nodes[node_index(end, 2)]
    exit_pos = nodes[node_index(end + 3, 2)]["pos"]
    board = add_node(nodes, node_index, end + 1, 3, INCIDENT, realContent={"scene": BOARD})
    clarity = add_node(nodes, node_index, end + 2, 3, INCIDENT, realContent={"scene": CLARITY_CAMP})
    portal["next"].append(board["pos"])
    board["next"] = [clarity["pos"]]
    clarity["next"] = [exit_pos]
    state.update({name: [4, node["index"]] for name, node in (("portal", portal), ("board", board), ("camp", clarity))})


def alter_boss(nodes):
    """无墨长卷: the boss of 见字祠 is 天数将易, and 明灭顶 lies behind it."""
    for node in nodes:
        if "stage" in node and node["stage"] == DEFAULT_BOSS:
            node["stage"], node["zone_end"] = ALTERED_BOSS, True


def hold_two_battles(nodes, node_index, types, seed):
    """Add an ordinary and an emergency battle to a floor V on which no way has two: 隐蝶墨 needs them."""
    ahead = {}
    for node in sorted(nodes.values(), key=lambda node: -node["pos"]["x"]):
        near = [node_index(pos["x"], pos["y"]) for pos in node["next"]]
        ahead[node["index"]] = {*near, *(key for step in near for key in ahead[step])}
    fights = (types["battle"], types["elite"])
    battles = {node["index"] for node in nodes.values() if node["type"] in fights}
    if any(ahead[index] & battles for index in battles):
        return
    drawn, _, _ = stage_choices(THEME)
    used = {node["stage"] for node in nodes.values() if "stage" in node}
    rng = Random(f"{seed}:body-battles")
    for column, fight, kind in zip(random_columns(5), fights, "ne"):
        stages = available_stages(drawn, 5, kind)
        stage = rng.choice([one for one in stages if one not in used] or stages)
        foot_cell(nodes, node_index, column).update(type=fight, stage=stage)


def set_finale(nodes, node_index, boss_type, floor, end, scrolled, *, clarity=False, shrine=False):
    kept = {key: node for key, node in nodes.items() if node["pos"]["x"] < end}
    if floor == 5 and shrine:
        target = add_node(kept, node_index, end, 0, STORY, realContent={"scene": SHRINE})
        boss = add_node(kept, node_index, end + 1, 0, boss_type, stage=DEFAULT_BOSS)
        target["next"] = [boss["pos"]]
        if scrolled:
            alter_boss(kept.values())
    elif floor == 5:
        target = add_node(kept, node_index, end, 0, boss_type,
                              stage=ALTERED_BOSS if scrolled else DEFAULT_BOSS)
        if scrolled:
            target["zone_end"] = True
    else:
        target = add_node(
            kept, node_index, end, 0, STORY, realContent={"scene": BRUSH if clarity else HUNT},
        )
        boss = add_node(kept, node_index, end + 1, 0, boss_type, stage=CLARITY_BOSS if clarity else HUNT_BOSS)
        target["next"] = [boss["pos"]]
    for node in column_cells(kept, end - 1):
        node["next"] = [target["pos"]]
    return kept


def add_memory_market(nodes, node_index, end, state):
    boss = nodes[node_index(end, 0)]
    portal = add_node(nodes, node_index, end, 2, INCIDENT, realContent={"scene": PORTAL})
    market = add_node(nodes, node_index, end + 1, 2, INCIDENT, realContent={"scene": MEMORY_MARKET})
    for node in column_cells(nodes, end - 1):
        node["next"].append(portal["pos"])
    portal["next"] = [market["pos"]]
    add_route_exit({"nodes": nodes}, node_index, portal, boss["pos"], row=3)
    market["next"] = [boss["pos"]]
    state.update(portalNodeId=portal["index"], marketNodeId=market["index"])


def add_recording_gate(nodes, node_index, end, state):
    gate = add_node(nodes, node_index, end, 1, INCIDENT, realContent={"scene": MEMORY_GAZE})
    for node in column_cells(nodes, end - 1):
        node["next"].append(gate["pos"])
    add_route_exit({"nodes": nodes}, node_index, gate, nodes[node_index(end, 0)]["pos"])
    state["gazeNodeId"] = gate["index"]


def add_stash_node(nodes, node_index):
    """指点迷津 of a short floor; one of drawn kinds begins with its cells."""
    x, y = STASH_NODE_POSITION
    if node_index(x, y) in nodes or node_index(0, 0) not in nodes:
        return
    stash = add_node(nodes, node_index, x, y, STASH_NODE, realContent={"scene": STASH_SCENE})
    nodes[node_index(0, 0)]["next"].append(stash["pos"].copy())
    stash["next"] = [node["pos"].copy() for node in nodes.values() if node["pos"]["x"] == x + 1]


def build_fifth_zone(zone, node_index, boss_type, state):
    nodes = {}
    prophecy = add_node(nodes, node_index, 0, 0, STORY, realContent={"scene": FIFTH_PLAN})
    boss = add_node(nodes, node_index, 1, 0, boss_type, stage=state["stageId"])
    prophecy["next"] = [boss["pos"]]
    state.update(prophecyNodeId=prophecy["index"], bossNodeId=boss["index"])
    zone.update(id=state["zoneId"], nodes=nodes)
    return zone


class RulesRoute(NodeHooks):
    theme_reward_types = frozenset({"STASH_RECRUIT_LIMIT"})

    def grant_theme_reward(self, current, reward):
        # Runs from before the procedural maps keep no stash.
        if self.procedural_seed() is not None:
            state = self.stash_state()
            state["limitBonus"] = state.get("limitBonus", 0) + reward["count"]
            self.ensure_stash()

    def place_side_routes(self, zone, floor):
        """Give each merchant of the floor a same-column key edge when the squad promises one."""
        super().place_side_routes(zone, floor)
        current = self.player_data["rlv2"]["current"]
        if not any(
            fields["node_type"]["valueStr"] == "BATTLE_SHOP"
            for fields in squad_fields(current, "must_vert_path_node_type")
        ):
            return
        shop = self.get_node_type_int(THEME, self.NodeType.SHOP)
        nodes = zone["nodes"]
        for node in list(nodes.values()):
            x, y = node["pos"]["x"], node["pos"]["y"]
            if node["type"] != shop or not x or "zone_end" in node or "realContent" in node:
                continue
            rows = [other["pos"]["y"] for other in nodes.values() if other["pos"]["x"] == x and other is not node]
            if rows:
                nearest = min(rows, key=lambda row: (abs(row - y), row))
                add_side_route(zone, self.get_node_idx, x, y, nearest, key=True)

    def grant_squad_relics(self, current, kind, place, *, zone_id=None):
        """The relics the squad draws for a new floor or a Sky entry; returns what was granted."""
        granted = []
        for number, fields in enumerate([*squad_fields(current, kind)]):
            pool_id = fields["id"]["valueStr"]
            if pool_id not in SQUAD_RELIC_POOLS or (zone_id is not None and fields["zone"]["valueStr"] != zone_id):
                continue
            for draw in range(int(fields["count"]["value"])):
                key = f"{self.procedural_seed()}:{place}:{number}:{draw}:yan-squad"
                if item_id := squad_relic(current, pool_id, key):
                    self.add_run_relic(item_id)
                    granted.append(self.item_entry(item_id, 1))
                    self.record_item("item_gain", item_id, 1, "yan_squad")
        return granted

    def pay_squad_node_cost(self, current):
        """Take the life the squad pays for the node being left, never below 1."""
        kind = "BAT" if self.node_requires_battle(self.get_current_node()) else "NOBAT"
        cost = sum(
            int(fields["count"]["value"]) for fields in squad_fields(current, "node_finish_cost")
            if fields["node"]["valueStr"] == kind
        )
        prop = current["player"]["property"]
        if (paid := min(cost, prop["hp"]["current"] - 1)) > 0:
            apply_run_resource(prop, "HP", -paid)
            self.count_life_loss(current)
            self.record_item("item_spend", "rogue_5_hp", paid, "yan_squad")

    def sky_run(self):
        """Whether the endings of this run take their steps in 岁兽残识; a run from before it keeps the detours."""
        return has_sky(self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}))

    def behind_last_gate(self):
        """Whether the run is in 是非境 from floor V on, where the first step to an ending comes too late to go on."""
        zone = self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        return zone == ZONE_INDEXES["zone_sky_1"] and self.floor_number() >= 5

    def ending_open(self, name):
        """Whether a run with a Sky may still take up the ending of "body", "clarity" or "box" there."""
        route = self.route_state()
        if route is None:
            return False
        committed = {
            "body": self.body_committed(route), "clarity": self.clarity_committed(route),
            "box": self.e4_committed(route),
        }
        if self.behind_last_gate() and not committed[name]:
            return False
        unlocked = route["unlocked"] if name == "box" else route.get(name) is not None
        # PRTS: 墨化残碑 and 无墨长卷 go together, 云与漆 not with 无墨长卷; its bar against 墨化残碑 is local.
        barred = ("body", "box") if name == "clarity" else ("clarity",)
        return unlocked and not any(committed[other] for other in barred)

    def take_ending_step(self, item_id):
        """The relic an ending hands out in the Sky, or on the way there, moves its route on."""
        route = self.route_state()
        if route is None or not self.sky_run():
            return
        if item_id == INK:
            route["body"].update(phase="ink", remaining=100)
        elif item_id == BOARD_RELIC:
            route["clarity"]["phase"] = "board_taken"
        elif item_id == SCROLL_RELIC and self.floor_number() == 5:
            current = self.player_data["rlv2"]["current"]
            nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
            alter_boss(node for _, node in nodes)

    def route_state(self):
        if self.procedural_seed() is not None:
            return self.player_data.extra_save.save_obj[RUN_PROGRESS].get(ROUTE)

    def rlv2_createGame(self):
        super().rlv2_createGame()
        if self.procedural_seed() is not None:
            current = self.player_data["rlv2"]["current"]
            self.stash_state()["talents"] = sorted(self.live_talents(current) & SNAPSHOT_TALENTS)
        self.ensure_stash()

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        self.ensure_stash()
        self.take_ending_step(item_id)
        theme = roguelike_theme(THEME)
        if self.procedural_seed() is not None and item_id in theme["relics"]:
            for count in divination_kit_gain(theme, item_id):
                grant_divination_kit(self.player_data["rlv2"]["current"], count)
        return slot

    def open_run_ticket(self, ticket_id):
        self.ensure_stash()
        return super().open_run_ticket(ticket_id)

    def node_type_name(self, node):
        return "STASHED_RECRUIT" if node["type"] == STASH_NODE else super().node_type_name(node)

    def rlv2_chooseInitialRelic(self):
        current = self.player_data["rlv2"]["current"]
        selecting_squad = (
            self.procedural_seed() is not None and ordinary_map(current["game"])
            and roguelike_pending(current, "GAME_INIT_RELIC") is not None
        )
        if selecting_squad:
            offered = roguelike_pending(current, "GAME_INIT_RELIC")["content"]["initRelic"]["items"]
            select = str(self.request_json["select"])
            if select in offered and self.band_is_locked(offered[select]["id"]):
                self.response.update(result=1, error="Integrated Strategies squad is locked")
                return
        self.resolve_remix_band(current)
        super().rlv2_chooseInitialRelic()
        if selecting_squad and roguelike_pending(current, "GAME_INIT_RELIC") is None:
            initialize_squad_copper(current)
            self.raise_level_cap(current)
            if FREEZE_TALENT in self.unlocked_talents(current):
                enable_redraw_freeze(current)

    def rlv2_finishEvent(self):
        current = self.player_data["rlv2"]["current"]
        if self.procedural_seed() is not None and roguelike_pending(current, "USE_STASHED_TICKET"):
            player = current["player"]
            player["pending"] = player["pending"].copy()[1:]
            return False
        if (
            self.procedural_seed() is not None and not len(current["map"]["zones"])
            and ordinary_map(current["game"])
        ):
            record = self.player_data["rlv2"]["outer"][THEME]["record"].copy()
            history = record.get("endingCnt", {}).get("NORMAL", {})
            endings = roguelike_theme(THEME)["endings"]
            route = {
                "unlocked": any(history.get(ending, 0) > 0 for ending, _ in endings),
                "embers": 0, "skyEntered": False, "enrolled": [], "released": False,
            }
            game = {**current["game"].copy(), "theme": THEME}
            if body := offer_body_route(game, record):
                route["body"] = body
            if clarity := offer_clarity_route(game, record):
                route["clarity"] = clarity
                route["candle"] = {}
            extra = self.player_data.extra_save.save_obj
            times = extra.get(NORMAL_ENDING_TIMES, {}).get(THEME, {})
            if memory := offer_memory_route(game, times):
                route["memory"] = memory
            extra[RUN_PROGRESS][ROUTE] = route
        return super().rlv2_finishEvent()

    def hosted_kinds(self, floor):
        kinds = super().hosted_kinds(floor)
        return kinds if kinds is None else {**kinds, "stash": (STASH_NODE, inf)}

    def prepare_procedural_floor(self, zone, floor, types):
        if self.draws_kinds(floor):
            for node in zone["nodes"].values():
                if node["type"] == STASH_NODE:
                    put_scene(node, STASH_NODE, STASH_SCENE)
        elif floor == STASH_FLOOR:
            add_stash_node(zone["nodes"], self.get_node_idx)
        route = self.route_state()
        if route is None:
            return zone
        fifth = route.get("fifth")
        if fifth is not None and fifth["phase"] == "prophecy" and fifth["floor"] == floor:
            return build_fifth_zone(zone, self.get_node_idx, types["boss"], fifth)
        memory = route.get("memory")
        scrolled = self.scroll_ready(route)
        body = route.get("body")
        clarity = route.get("clarity")
        clarity_finale = floor == 6 and clarity is not None and clarity["phase"] == "finale"
        # The gates of a run with a Sky take the place of the three detours.
        sky = self.sky_run()
        end = end_column(zone["nodes"], types["boss"])
        foot = len(self.column_weights(floor)) if self.draws_kinds(floor) else None
        if floor in (1, 2, 3) and clarity is not None:
            add_foot_scene(zone["nodes"], self.get_node_idx, foot, SCOUT)
        elif floor == 4 and sky and clarity is not None:
            add_foot_scene(zone["nodes"], self.get_node_idx, foot, CANDLE_CAMP)
        elif floor == 4 and route["unlocked"] and not sky:
            add_sky_detour(zone["nodes"], self.get_node_idx, end, types["shop"], offer_moth=body is not None)
            if clarity is not None:
                add_clarity_detour(zone["nodes"], self.get_node_idx, end, clarity)
                add_foot_scene(zone["nodes"], self.get_node_idx, foot, CANDLE_CAMP)
        elif floor == 5 or (floor == 6 and scrolled) or clarity_finale:
            needs_battles = (floor == 5 and body is not None) if sky else self.body_finale(route, floor) is not None
            if needs_battles:
                hold_two_battles(zone["nodes"], self.get_node_idx, types, self.procedural_seed())
            zone["nodes"] = set_finale(
                zone["nodes"], self.get_node_idx, types["boss"], floor, end, scrolled,
                clarity=clarity_finale, shrine=sky or needs_battles,
            )
            if floor == 6 and scrolled and not clarity_finale:
                zone["id"] = "zone_7"
        if memory is not None:
            if floor == 3 and memory["phase"] == "offered" and not sky:
                add_memory_market(zone["nodes"], self.get_node_idx, end, memory)
            elif floor == 5 and memory["phase"] == "scope_owned" and self.has_relic(YAN_SCOPE) and not sky:
                add_recording_gate(zone["nodes"], self.get_node_idx, end, memory)
        if sky:
            scenes = list(self.passage_scenes(route, floor, zone["id"]))
            zone["nodes"] = add_passage(zone["nodes"], self.get_node_idx, end, scenes)
            for column, scene in enumerate(scenes, end):
                node_id = self.get_node_idx(column, 0)
                if scene in GATE_PASSAGES:
                    register_host(self.player_data.extra_save.save_obj[RUN_PROGRESS], zone["index"], node_id, SKY_HOST)
                elif scene == CLARITY_CAMP:
                    clarity["camp"] = [floor, node_id]
        return zone

    def lay_last_floor(self, zone, floor, types):
        """The last floors keep their end: 命运所指, and in 明灭顶 古今交汇 between the battle and the merchant."""
        if self.last_floor(zone) is None:
            return super().lay_last_floor(zone, floor, types)
        scenes = {
            node["realContent"]["scene"]: key for key, node in zone["nodes"].items() if "realContent" in node
        }
        prophecy = next((scene for scene in (BRUSH, HUNT) if scene in scenes), None)
        if prophecy is not None:
            # The shared layout replaces what stands before the end of a floor; 命运所指 belongs to it.
            zone["nodes"][scenes[prophecy]]["zone_end"] = True
        super().lay_last_floor(zone, floor, types)
        nodes = zone["nodes"]
        for node in nodes.values():
            if node["type"] == STASH_NODE and "realContent" not in node:
                put_scene(node, STASH_NODE, STASH_SCENE)
        if prophecy is None:
            return
        end = next(
            node for node in nodes.values() if "realContent" in node and node["realContent"]["scene"] == prophecy
        )
        del end["zone_end"]
        if PAST_GATE not in scenes:
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        del progress[NODE_HOSTS][str(zone["index"])][scenes[PAST_GATE]]
        gate = insert_cell(nodes, self.get_node_idx, end["pos"]["x"] - 1)
        put_scene(gate, GATE_NODE, PAST_GATE)
        register_host(progress, zone["index"], gate["index"], SKY_HOST)

    def passage_scenes(self, route, floor, zone_id):
        """The scenes every way of a new floor passes, for the ending steps still ahead [LOCAL; at random in PRTS]."""
        clarity, memory = route.get("clarity"), route.get("memory")
        if zone_id == "zone_7":
            yield PAST_GATE
        if not 1 < floor < 6:
            return
        if clarity is not None and clarity["phase"] == "board_taken" and not self.other_clarity_ending(route):
            yield CLARITY_CAMP
        # Where a candle scout stands, it opens the box as well.
        if self.has_relic(BOX) and (clarity is None or floor > 3):
            yield SCOUT
        if floor == 5 and memory is not None and memory["phase"] == "scope_owned":
            yield MEMORY_GAZE

    def body_finale(self, route, floor):
        if (
            floor == 5 and self.body_committed(route)
            and self.has_relic(INK) and not self.e4_committed(route)
        ):
            return route["body"]

    def has_relic(self, item_id):
        current = self.player_data["rlv2"]["current"]
        return any(item["id"] == item_id for _, item in current["inventory"]["relic"])

    def scroll_ready(self, route):
        return bool(route["enrolled"]) and self.has_relic(SCROLL_RELIC)

    def e4_committed(self, route):
        return bool(route["enrolled"]) or self.has_relic(BOX) or self.has_relic(SCROLL_RELIC)

    def body_committed(self, route):
        return (route.get("body") or {}).get("phase") in ("ink", "tablet", "ritual")

    def clarity_committed(self, route):
        return (route.get("clarity") or {}).get("phase") in ("claimed", "finale", "ritual")

    def floor_number(self):
        return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])

    def can_move(self, position, stage_id=None):
        if not super().can_move(position, stage_id):
            return False
        route = self.route_state()
        if route is None:
            return True
        current = self.player_data["rlv2"]["current"]
        node_id = self.get_node_idx(position["x"], position["y"])
        target = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"][node_id]
        if stage_id is not None:
            verdict = self.battle_verdict(current, route, target, stage_id)
            if verdict is not None:
                return verdict or self.movement_error()
        body = route.get("body")
        content = target["realContent"] if "realContent" in target else {}
        if "scene" in content and content["scene"] == MEMORY_MARKET:
            state = route.get("memory")
            return (
                state is not None and state["phase"] == "sky_ready" and self.floor_number() == 3
                and state["marketNodeId"] == node_id and route["skyEntered"]
            ) or self.movement_error()
        if "shop" in content:
            return (
                route["skyEntered"] and not self.body_committed(route) and not self.clarity_committed(route)
            ) or self.movement_error()
        if "scene" in content and content["scene"] == BOARD:
            clarity = route.get("clarity")
            return (
                clarity is not None and clarity["phase"] == "sky_ready" and route["skyEntered"]
                and not self.other_clarity_ending(route)
            ) or self.movement_error()
        if "scene" in content and content["scene"] == MOTH:
            return (
                body is not None and body["phase"] == "sky_ready"
                and self.floor_number() == 4 and route["skyEntered"] and not self.e4_committed(route)
            ) or self.movement_error()
        return True

    def battle_verdict(self, current, route, target, stage_id):
        """Whether the endings under way let the squad fight here, None when they have no say."""
        verdict = self.fifth_battle_permission(current, route, target)
        if verdict is not None:
            return verdict
        if stage_id in FIFTH_STAGES or (
            stage_id == YAN_RECORDING and not self.recording_is_ready(current, route, target)
        ):
            return False
        if stage_id == HUNT_BOSS and self.has_earned_moji(route):
            actors = set(self.squad_ids() or ())
            if actors.intersection(current["troop"]["expedition"].copy()):
                return False
        body = route.get("body")
        if stage_id in (BODY_BOSS, ALTERED_BODY_BOSS) and body is not None and (
            body["phase"] != "ritual" or not self.has_relic(TABLET)
        ):
            return False
        if route.get("clarity") is not None and not self.candle_squad_can_battle(route, stage_id):
            return False
        return self.squad_can_battle(route, stage_id) if route["enrolled"] else None

    def squad_may_fight(self, current, stage_id):
        route = self.route_state()
        if route is None:
            return True
        verdict = self.battle_verdict(current, route, self.get_current_node(), stage_id)
        return verdict is None or verdict

    def rlv2_moveTo(self):
        self.ensure_stash()
        super().rlv2_moveTo()
        route = self.route_state()
        if self.replay_delta is not None or self.response.get("result") == 1:
            return
        if self.procedural_seed() is not None and self.get_current_node()["type"] == STASH_NODE:
            current = self.player_data["rlv2"]["current"]
            self.enter_stash_node(current)
            return self.show_stash_scene(current)
        if route is None:
            return
        node = self.get_current_node()
        self.put_back_memory_coins_if_left(route, node)
        if self.hosted_kind(node) or "realContent" not in node or "scene" not in node["realContent"]:
            return
        scene_id = node["realContent"]["scene"]
        if scene_id not in SCENE_CHOICES:
            return
        self.show_node_scene(scene_id)

    def show_node_scene(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [self.node_scene_event(scene_id)]

    def node_scene_event(self, scene_id):
        current = self.player_data["rlv2"]["current"]
        choices = {}
        additional = {}
        route = self.route_state()
        listed = SCENE_CHOICES[scene_id]
        if scene_id == SHRINE and self.scroll_ready(route):
            listed = ALTERED_SHRINE
        for choice in listed:
            if choice == "choice_ro5_portal1_2" and route is not None and route["skyEntered"]:
                continue
            if choice in CAMP_TRIALS and not self.trial_offered():
                continue
            if choice in UNCEASING_ASK and not self.unceasing_offered(route):
                continue
            if scene_id == SCOUT:
                early_scout, sky = self.early_candle_scout(route), self.sky_run()
                boxed = self.has_relic(BOX) and not self.clarity_committed(route)
                offered = {
                    YAN_SCOUT_CHOICE: early_scout,
                    ENROL_FIRST: boxed and not (route["enrolled"] if sky else early_scout),
                    ENROL_MORE: boxed and sky and route["enrolled"], "choice_leave": True,
                }
                if not offered[choice]:
                    continue
            choices[choice] = int(choice not in (ENROL_FIRST, ENROL_MORE) or bool(self.enrollable(current)))
            costs, rewards = [], []
            if choice == "choice_ro5_portal1_2":
                costs = [self.item_entry(EMBERS, SKY_EMBER_COST)]
            elif choice == "choice_ro5_scout_6":
                rewards = [self.item_entry(SCROLL_RELIC, 1)]
            elif choice in UNCEASING_TAKE:
                rewards = self.unceasing_items()
            elif choice == MOTH_PAY:
                costs = [self.item_entry("rogue_5_gold", INK_PRICE)]
                rewards = [self.item_entry(INK, 1)]
            if choice in (MOTH_PAY, SHRINE_OFFER, ALTERED_SHRINE[0]):
                choices[choice] = int(self.body_action(current, route, scene_id, choice) is not None)
            elif choice == YAN_SCOUT_CHOICE:
                choices[choice] = int(
                    current["player"]["property"]["hp"]["current"] >= 2
                    and str(self.floor_number()) not in route["candle"].get("departures", {})
                    and bool(candle_candidates(route["candle"], **self.candle_roster(current)))
                )
                costs = [self.item_entry("rogue_5_hp", 1)]
            elif choice in CANDLE_BORROWS:
                choices[choice] = int(self.candle_offer(current, route, "camp") is not None)
                rewards = [self.item_entry(YAN_CANDLE_TICKET, 1)]
            elif choice in CLARITY_ACTIONS:
                choices[choice] = int(self.clarity_action(current, route, scene_id, choice) is not None)
            elif choice in MEMORY_ACTIONS:
                action = self.memory_action(current, route, scene_id, choice)
                choices[choice] = int(action is not None)
                if action is not None and action["relicId"] is not None:
                    rewards = [self.item_entry(action["relicId"], 1)]
                    costs = self.memory_payment_preview(current, action["resources"])
            elif choice in FIFTH_ACTIONS:
                choices[choice] = int(self.fifth_action(current, route, scene_id, choice) is not None)
            additional[choice] = {"costs": costs, "rewards": rewards}
        return client_reward_preview({
            "index": "e_7", "type": "SCENE",
            "content": {"scene": {"id": scene_id, "choices": choices, "choiceAdditional": additional}},
        })

    def item_entry(self, item_id, count):
        kind = roguelike_theme(THEME)["items"][item_id]["type"]
        return {"id": item_id, "count": count, "type": kind}

    def record_item(self, kind, item_id, count, source):
        self.record_node_fact(kind, itemId=item_id, count=count, source=source)

    def rlv2_selectChoice(self):
        route = self.route_state()
        current = self.player_data["rlv2"]["current"]
        self.ensure_stash()
        self.dismiss_stash_use(current)
        if (stash_scene := self.stash_scene(current)) is not None:
            return self.select_stash(current, stash_scene)
        if self.leave_gild_scene(current) or self.replay_sky_entry(current):
            return None if self.replay_delta is None else self.movement_response()
        if route is None:
            return super().rlv2_selectChoice()
        pending = roguelike_pending(current, "SCENE")
        if pending is None:
            return self.denied_choice()
        scene = pending["content"]["scene"]
        scene_id = scene["id"]
        if scene_id not in SCENE_CHOICES:
            return super().rlv2_selectChoice()
        choice = self.request_json.get("choice")
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.denied_choice()

        if scene_id in (MOTH, MOTH_PAID, SHRINE, SHRINE_RITUAL, SHRINE_DEFAULT):
            body = route.get("body")
            node = self.get_current_node()
            original = MOTH if scene_id in (MOTH, MOTH_PAID) else SHRINE
            if (
                (body is None and not self.sky_run()) or "realContent" not in node
                or node["realContent"]["scene"] != original
                or self.floor_number() != (4 if original == MOTH else 5)
            ):
                return self.denied_choice()
            if scene_id == MOTH and (body["phase"] != "sky_ready" or not route["skyEntered"]):
                return self.denied_choice()

        if scene_id in MEMORY_SCENES:
            return self.select_memory(current, route, scene_id, choice)
        if scene_id in FIFTH_SCENES:
            return self.select_fifth(current, route, scene_id, choice)
        if scene_id in CLARITY_SCENE_ORIGINS and not self.valid_clarity_scene(route, scene_id):
            return self.denied_choice()
        if choice == YAN_SCOUT_CHOICE:
            if not self.early_candle_scout(route):
                return self.denied_choice()
            return self.start_candle_expedition(current, scene_id)
        if choice in CAMP_TRIALS:
            return self.start_trial(current, scene_id, choice)
        if choice in CANDLE_BORROWS:
            return self.borrow_candle(current, route, scene_id, choice, CAMP_DONE[scene_id])
        if choice in CLARITY_ACTIONS:
            outcome = self.clarity_action(current, route, scene_id, choice)
            if outcome is None:
                return self.denied_choice()
            return self.apply_clarity_choice(current, route, scene_id, choice, outcome)

        if choice in (MOTH_PAY, SHRINE_OFFER, SHRINE_CONTINUE, *ALTERED_SHRINE):
            if not self.apply_body_choice(current, route, scene_id, choice):
                return self.denied_choice()
        elif choice == "choice_ro5_portal1_1":
            # The local detour represents one movement in the published Sky route.
            route["embers"] += SKY_EMBER_COST
            self.response["items"] = [self.item_entry(EMBERS, SKY_EMBER_COST)]
            self.record_item("item_gain", EMBERS, SKY_EMBER_COST, "yan_sky")
        elif choice == "choice_ro5_portal1_2":
            if route["skyEntered"] or route["embers"] < SKY_EMBER_COST:
                return self.denied_choice()
            route["embers"] -= SKY_EMBER_COST
            route["skyEntered"] = True
            self.record_item("item_spend", EMBERS, SKY_EMBER_COST, "yan_sky")
        elif choice in (ENROL_FIRST, ENROL_MORE):
            if self.clarity_committed(route):
                return self.denied_choice()
            player = current["player"]
            player["pending"] = [self.enrol_event(choice), *player["pending"].copy()]
        elif choice == "choice_ro5_scout_6":
            if self.clarity_committed(route) or not route["enrolled"] or self.has_relic(SCROLL_RELIC):
                return self.denied_choice()
            self.add_run_relic(SCROLL_RELIC)
            self.response["items"] = [self.item_entry(SCROLL_RELIC, 1)]
            self.record_item("item_gain", SCROLL_RELIC, 1, "yan_expedition")
            current["player"]["toEnding"] = HUNT_ENDING
            current["player"]["chgEnding"] = True
        elif choice in UNCEASING_TAKE:
            self.take_unceasing(current)
        elif choice == "choice_ro5_end3_1":
            if not self.scroll_ready(route) or route["released"]:
                return self.denied_choice()
            route["released"] = True
            for inst_id in route["enrolled"]:
                self.promote_returned(current, inst_id)
            if self.has_earned_moji(route):
                self.apply_fifth_altar(current, route, route["enrolled"], from_scroll=True)
            else:
                current["troop"]["expedition"] = [
                    char_id for char_id, _ in current["troop"]["chars"] if char_id not in route["enrolled"]
                ]
        if choice in ("choice_ro5_portal1_1", "choice_ro5_portal1_2"):
            for state in (route.get("body"), route.get("clarity")):
                self.record_portal_choice(state, choice)
            self.record_portal_choice(route.get("memory"), choice, floor=3)
        elif scene_id == MOTH and choice == "choice_leave":
            route["body"]["phase"] = "offered"
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if choice == "choice_ro5_portal1_2":
            return self.enter_sky(current, route)
        if choice in (ENROL_FIRST, ENROL_MORE):
            return
        next_scene = roguelike_theme(THEME)["choices"][choice]["nextSceneId"]
        if next_scene is not None:
            self.show_node_scene(next_scene)
        else:
            self.finish_node(current)

    def unceasing_offered(self, route):
        """Whether 烛堂 offers 拆解岁护: once a run, after an ending won since 内容拓展·二, as 不息 itself says."""
        return route is not None and route.get("memory") is not None and not self.has_relic(UNCEASING)

    def unceasing_items(self):
        return [self.item_entry(UNCEASING, 1), self.item_entry(DIVINATION_KIT, UNCEASING_KITS)]

    def take_unceasing(self, current):
        self.add_run_relic(UNCEASING)
        grant_divination_kit(current, UNCEASING_KITS)
        self.response["items"] = self.unceasing_items()
        for item in self.response["items"]:
            self.record_item("item_gain", item["id"], item["count"], "yan_memory")

    def record_portal_choice(self, state, choice, *, floor=4):
        if state is None or state["phase"] != "offered" or self.floor_number() != floor:
            return
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != PORTAL:
            return
        entry = [node["index"], "choice_ro5_portal1_1"]
        if choice == "choice_ro5_portal1_1" or state.get("portalEntry") == entry:
            state["portalEntry"] = [node["index"], choice]

    def body_action(self, current, route, scene_id, choice):
        return body_choice(
            route.get("body"), scene_id=scene_id, choice_id=choice,
            gold=current["player"]["property"]["gold"], has_tablet=self.has_relic(TABLET),
            other_committed=self.clarity_committed(route),
        )

    def apply_body_choice(self, current, route, scene_id, choice):
        body = route.get("body")
        action = self.body_action(current, route, scene_id, choice)
        if action is None:
            return choice in (SHRINE_CONTINUE, ALTERED_SHRINE[1]) and (
                self.sky_run() or body is not None and body["phase"] in ("ink", "tablet")
            )

        node = self.get_current_node()
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        children = [nodes[self.get_node_idx(pos["x"], pos["y"])] for _, pos in node["next"]]
        if choice == MOTH_PAY:
            if not route["skyEntered"] or self.has_relic(INK) or self.has_relic(TABLET):
                return False
            exit_node = next((child for child in children if "zone_end" in child), None)
            if exit_node is None:
                return False
            apply_run_resource(current["player"]["property"], "GOLD", -action["goldCost"])
            self.add_run_relic(action["relicId"])
            self.response["items"] = [self.item_entry(action["relicId"], 1)]
            node["next"] = [exit_node["pos"].copy()]
            body["remaining"] = 100
            self.record_item("item_spend", "rogue_5_gold", action["goldCost"], "yan_body")
            self.record_item("item_gain", action["relicId"], 1, "yan_body")
        elif action["bossStage"] is not None:
            bosses = (DEFAULT_BOSS, ALTERED_BOSS)
            boss = next((child for child in children if "stage" in child and child["stage"] in bosses), None)
            if boss is None:
                return False
            # An altered boss leads on to 明灭顶, whose ending the run keeps heading for.
            if boss["stage"] == DEFAULT_BOSS:
                current["player"]["toEnding"] = BODY_ENDING
                current["player"]["chgEnding"] = True
            boss["stage"] = action["bossStage"]
        body["phase"] = action["phase"]
        return True

    def denied_choice(self):
        self.response.update(result=1, error="Unavailable Yan route choice")

    def finish_node(self, current):
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        record_roguelike_visit(self.player_data)
        self.leave_node()

    def enrol_event(self, choice):
        """入卷: the page which picks the operator to send into the scroll."""
        return {
            "index": "e_8", "type": "EXPEDITION",
            "content": {"expedition": {"type": "GUIDED", "cost": 0, "priceId": None, "_choiceId": choice}},
        }

    def enrollable(self, current):
        away = current["troop"]["expedition"].copy()
        return [inst for inst, _ in current["troop"]["chars"] if inst not in away]

    def may_enrol(self):
        """Whether 今昔境 offers 入卷."""
        route = self.route_state()
        return (
            route is not None and self.has_relic(BOX) and self.ending_open("box")
            and bool(self.enrollable(self.player_data["rlv2"]["current"]))
        )

    def rlv2_expeditionChoice(self):
        route = self.route_state()
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "EXPEDITION")
        source = ENROL_FIRST
        if pending is not None:
            expedition = pending["content"]["expedition"]
            source = expedition["_choiceId"] if "_choiceId" in expedition else ENROL_FIRST
            if source == YAN_SCOUT_CHOICE:
                return self.depart_candle(current, route)
        if (
            route is None or pending is None or not self.has_relic(BOX)
            or (route["enrolled"] and source == ENROL_FIRST)
            or self.clarity_committed(route)
        ):
            return self.denied_choice()
        show = self.show_story_scene if in_sky(current) else self.show_node_scene
        if self.request_json.get("leave"):
            show(next(event["content"]["scene"]["id"] for _, event in current["player"]["pending"]
                      if event["type"] == "SCENE"))
            return
        choice = str(self.request_json.get("choice"))
        if choice not in self.enrollable(current):
            return self.denied_choice()
        route["enrolled"] = [*route["enrolled"], choice]
        current["troop"]["expedition"] = [*current["troop"]["expedition"].copy(), choice]
        self.record_node_fact("yan_enroll", charInstId=choice)
        show(roguelike_theme(THEME)["choices"][source]["nextSceneId"])

    def move_to_shop(self):
        route = self.route_state()
        node = self.get_current_node()
        if route is None or "realContent" not in node or "shop" not in node["realContent"]:
            return super().move_to_shop()
        current = self.player_data["rlv2"]["current"]
        current["player"]["state"] = "PENDING"
        theme = roguelike_theme(THEME)
        good = {
            "index": "0", "itemId": BOX, "count": 1, "priceId": theme["gameConst"]["hpItemId"],
            "priceCount": BOX_HP_COST, "origCost": BOX_HP_COST, "displayPriceChg": False, "_retainDiscount": 1,
        }
        discount_goods(theme, current["inventory"], [good])
        current["player"]["pending"] = [{
            "index": "e_3", "type": "SHOP",
            "content": {"shop": {
                "bank": {"open": False, "canPut": False, "canWithdraw": False, "withdraw": 0, "cost": 1},
                "id": SKY_SHOP, "_done": False, "goods": [good],
            }},
        }]
        self.record_node_fact("yan_sky_enter", zoneId=SKY_ZONE)

    def rlv2_confirmYanSkyDraw(self):
        if self.confirm_hosted_draw():
            return
        route = self.route_state()
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "DRAW_COPPER")
        if route is None or not route["skyEntered"] or pending is None:
            return self.denied_choice()
        self.settle_sky_draw(current, route, pending)
        self.show_node_scene(PORTAL_READY)

    def enter_sky(self, current, route):
        """地镇 「睁开双眼」: draw the sky coins on the server, as no draw screen can show them in a scene."""
        self.settle_sky_draw(current, route, self.sky_throw(current, f"{self.procedural_seed()}:yan-sky"))
        place = f"sky:{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        if relics := self.grant_squad_relics(current, "secret_into_reward", place):
            self.response["items"] = [*self.response["items"], *relics]
        self.finish_node(current)
        position = current["player"]["cursor"]["position"]
        self.stash_state()["skySettled"] = [current["player"]["cursor"]["zone"], position.copy()]

    def replay_sky_entry(self, current):
        """A retried 「睁开双眼」 after the draw settled; False when the request is not one."""
        player = current["player"]
        cursor = player["cursor"]
        if (
            self.request_json.get("choice") != "choice_ro5_portal1_2" or self.procedural_seed() is None
            or player["pending"] or player["state"] != "WAIT_MOVE" or cursor["position"] is None
            or self.stash_state().get("skySettled") != [cursor["zone"], cursor["position"].copy()]
        ):
            return False
        self.replay_state(current, grants=True)
        return True

    def settle_sky_draw(self, current, route, pending):
        gained = self.cast_coins(current, pending["content"]["drawCopper"]["copper"].copy(), "SPZONE")
        self.sync_redraw_cost(current)
        body = route.get("body")
        if body is not None:
            node = self.get_current_node()
            portal_entry = body.pop("portalEntry", None)
            if body_sky_ready(
                body, floor=self.floor_number(), confirmed_portal_draw=(
                    portal_entry == [node["index"], "choice_ro5_portal1_2"]
                    and "realContent" in node and node["realContent"]["scene"] == PORTAL
                ), e4_committed=self.e4_committed(route),
            ):
                body["phase"] = "sky_ready"
        clarity = route.get("clarity")
        if clarity is not None and self.floor_number() == 4:
            node = self.get_current_node()
            marker = clarity.pop("portalEntry", None)
            if (
                marker == [node["index"], "choice_ro5_portal1_2"]
                and "realContent" in node and node["realContent"]["scene"] == PORTAL
            ):
                result = clarity_sky(
                    clarity, floor=4, node_id=node["index"], accepted_portal_choice=marker[1],
                    sky_entered=route["skyEntered"], other_committed=self.other_clarity_ending(route),
                )
                if result is not None:
                    clarity.update(result)
        memory = route.get("memory")
        if memory is not None and self.floor_number() == 3:
            node = self.get_current_node()
            marker = memory.pop("portalEntry", None)
            if marker == [node["index"], "choice_ro5_portal1_2"]:
                outcome = memory_draw(
                    memory, at=self.node_location(current, node), accepted_portal_choice=marker[1],
                    sky_entered=route["skyEntered"],
                )
                if outcome is not None:
                    memory.update(outcome)
        throw = pending["content"]["drawCopper"]
        self.record_node_fact("yan_copper_draw", copper=throw["copper"].copy(), **throw_record(current, throw))
        self.response["items"] = gained
        for reward in gained:
            self.record_item("item_gain", reward["id"], reward["count"], "yan_copper")

    def rlv2_shopAction(self):
        route = self.route_state()
        if route is not None and route["skyEntered"] and self.request_json["leave"]:
            current = self.player_data["rlv2"]["current"]
            shop = roguelike_pending(current, "SHOP")
            if shop is not None and (
                shop_content(shop)["id"] == SKY_SHOP or "zone_end" in self.get_current_node()
            ):
                route["skyEntered"] = False
        return super().rlv2_shopAction()

    def buy_goods(self):
        route = self.route_state()
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "SHOP")
        if route is None or pending is None or shop_content(pending)["id"] != SKY_SHOP:
            return self.buy_normal_goods(current, route, pending)
        if self.body_committed(route) or self.clarity_committed(route):
            return self.denied_choice()
        events = current["player"]["pending"].copy()
        good, = events[0]["content"]["shop"]["goods"]
        if not good["count"] or "0" not in {str(index) for index in self.request_json.get("buy", ())}:
            return
        prop = current["player"]["property"]
        cost = good["priceCount"]
        if prop["hp"]["current"] <= cost:
            self.response.update(result=1, error="Not enough Life Points")
            return
        apply_run_resource(prop, "HP", -cost)
        self.count_life_loss(current)
        self.add_run_relic(BOX)
        good.update(count=0, _sold=True)
        current["player"]["pending"] = events
        self.record_node_fact("shop_purchase", itemId=BOX, count=1, hpCost=cost)
        self.record_item("item_gain", BOX, 1, "yan_sky_shop")

    def squad_can_battle(self, route, stage_id):
        actors = self.squad_ids()
        if actors is None:
            return False
        chars = set(actors)
        if stage_id == HUNT_BOSS:
            return route["released"] and bool(chars) and chars.issubset(route["enrolled"])
        return not chars.intersection(route["enrolled"])

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        route = self.route_state()
        body = route.get("body") if route is not None else None
        if body is None or body["phase"] != "ink":
            return buffs
        node = self.get_current_node()
        if body_hidden_group(
            body, floor=self.floor_number(), node_id=node["index"], stage_id=node["stage"],
            has_ink=self.has_relic(INK),
        ):
            buffs.extend(roguelike_theme(THEME)["relics"][INK]["buffs"].copy())
        return buffs

    def rlv2_battleFinish(self):
        route = self.route_state()
        body = route.get("body") if route is not None else None
        clarity = route.get("clarity") if route is not None else None
        memory = route.get("memory") if route is not None else None
        if (
            (body is None or body["phase"] != "ink")
            and (clarity is None or clarity["phase"] != "clarity_battle")
            and (memory is None or memory["phase"] != "recording")
        ):
            return super().rlv2_battleFinish()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        previous = len(progress.get("facts", ()))
        super().rlv2_battleFinish()
        accepted = next(
            (fact for fact in progress.get("facts", ())[previous:] if fact["kind"] == "battle_finish"),
            None,
        )
        if accepted is None:
            return
        if memory is not None and memory["phase"] == "recording":
            self.queue_memory_reward(memory, accepted)
        if clarity is not None and clarity["phase"] == "clarity_battle":
            self.queue_clarity_reward(route, accepted)
        if body is None or body["phase"] != "ink":
            return
        node = self.get_current_node()
        outcome = body_after_battle(
            body, floor=self.floor_number(), node_id=node["index"], stage_id=node["stage"],
            accepted_battle=accepted, has_ink=self.has_relic(INK),
        )
        if outcome is None:
            return
        if outcome["grantRelic"] is not None:
            relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
            ink_slot = next(slot for slot, relic in relics if relic["id"] == outcome["removeRelic"])
            if not self.has_relic(outcome["grantRelic"]):
                self.add_run_relic(outcome["grantRelic"])
                self.record_item("item_gain", outcome["grantRelic"], 1, "yan_body")
            del relics[ink_slot]
            self.record_item("item_spend", outcome["removeRelic"], 1, "yan_body")
        body.update(phase=outcome["phase"], remaining=outcome["remaining"])

    def battle_terms(self, current, stage_id):
        terms = {"ticket_changes": coin_ticket_changes(current), "prepare_earn": prepare_memory_battle_earn}
        if stage_id.startswith("ro5_sv_"):
            # LOCAL: 祸乱 always drops a relic, as an emergency battle does.
            terms["relic_rule"] = default_relic_rule(ELITE)
        return terms

    def rlv2_finishBattleReward(self):
        route = self.route_state()
        if route is not None and (
            self.finish_fifth_reward(route) or self.finish_clarity_reward(route)
        ):
            return
        if route is not None and self.scroll_ready(route):
            current = self.player_data["rlv2"]["current"]
            reward = roguelike_pending(current, "BATTLE_REWARD")
            if reward is not None and self.get_current_node()["stage"] in (ALTERED_BOSS, ALTERED_BODY_BOSS):
                current["player"]["state"] = "WAIT_MOVE"
                current["player"]["pending"] = []
                self.leave_node()
                return
        return super().rlv2_finishBattleReward()


    def candle_roster(self, current):
        troop = current["troop"]
        return {
            "recruited_ids": tuple(inst for inst, _ in troop["chars"]),
            "away_ids": troop["expedition"].copy(),
        }

    def early_candle_scout(self, route):
        return route.get("candle") is not None and self.floor_number() in (1, 2, 3)

    def candle_state(self, route):
        """Where the 伺烛客 of the run are kept."""
        return route["candle"] if route is not None and route.get("candle") is not None else self.stash_state()

    def candle_offer(self, current, route, source):
        return candle_ticket(
            self.candle_state(route), source=source, floor=self.floor_number(), **self.candle_roster(current),
        )

    def borrow_candle(self, current, route, scene_id, choice, done_scene):
        """借用司岁台库存: the ticket which lights a recruited operator, once a run."""
        if not (offer := self.candle_offer(current, route, "camp")):
            return self.denied_choice()
        self.show_node_scene(done_scene)
        self.issue_candle_ticket(current, route, offer)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)

    def get_good_lst(self):
        goods = super().get_good_lst()
        route = self.route_state()
        candle = self.candle_state(route) if route is not None and self.floor_number() == 1 else None
        if candle is not None and not candle.get("smokeOffered"):
            candle["smokeOffered"] = True
            price = economy("shop.smoke_price")
            goods.append({
                "index": str(len(goods)), "itemId": SMOKE, "count": 1, "priceId": "rogue_5_gold",
                "priceCount": price, "origCost": price, "displayPriceChg": False, "_retainDiscount": 1,
            })
        if self.procedural_seed() is not None:
            current = self.player_data["rlv2"]["current"]
            level = merchant_level(current)
            self.price_merchant_goods(current, goods, level)
            if level == 0:
                free_good(goods)
        return goods

    def price_merchant_goods(self, current, goods, level):
        coins = [fields for _, fields in active_coins(current, "shop_discount_rarity")]
        apply_merchant_discount(current, goods, coins)
        if level:
            mark_up(goods, level)

    def save_shop(self, current, event, shop):
        super().save_shop(current, event, shop)
        if level := merchant_level(current):
            # A newly bought discount changes the base on which 午商 is charged.
            remaining = [good for good in shop["goods"] if good["count"]]
            for good in remaining:
                good["priceCount"] = good["origCost"]
            discount_goods(roguelike_theme(THEME), current["inventory"], remaining)
            self.price_merchant_goods(current, remaining, level)

    def buy_normal_goods(self, current, route, pending):
        if route is None or pending is None:
            return super().buy_goods()
        indices = {str(index) for index in self.request_json.get("buy", ())}
        buying_smoke = any(
            good["itemId"] == SMOKE and good["count"] and good["index"] in indices
            for _, good in shop_content(pending)["goods"]
        )
        if not buying_smoke:
            return super().buy_goods()
        offer = self.candle_offer(current, route, "smoke")
        if offer is None or self.has_relic(SMOKE):
            return self.denied_choice()
        super().buy_goods()
        if self.has_relic(SMOKE):
            self.issue_candle_ticket(current, route, offer)

    def issue_candle_ticket(self, current, route, offer):
        source = offer["source"]
        slot = self.add_run_ticket(offer["ticketId"], source)
        troop = current["troop"]["chars"]
        ticket = current["inventory"]["recruit"][slot]
        ticket["list"] = [{**troop[inst].copy(), "instId": inst} for inst in offer["eligibleIds"]]
        ticket["state"] = 1
        state = self.candle_state(route)
        state.setdefault("issuedSources", []).append(source)
        player = current["player"]
        event = {"index": f"recruit_{slot}", "type": "RECRUIT", "content": {"recruit": {"ticket": slot}}}
        player["pending"] = [event, *player["pending"].copy()]

    def rlv2_recruitChar(self):
        if self.is_stash_ticket(str(self.request_json.get("ticketIndex"))):
            return self.recruit_stashed()
        current = self.player_data["rlv2"]["current"]
        slot = str(self.request_json.get("ticketIndex"))
        tickets = current["inventory"]["recruit"]
        if self.procedural_seed() is None or slot not in tickets or tickets[slot]["id"] != YAN_CANDLE_TICKET:
            return super().rlv2_recruitChar()
        route = self.route_state()

        ticket = tickets[slot]
        if ticket["state"] == 2:
            if ticket["result"] is not None:
                self.response["chars"] = [ticket["result"].copy()]
            return
        pending = roguelike_pending(current, "RECRUIT")
        option = str(self.request_json.get("optionId"))
        if (
            pending is None or pending["content"]["recruit"]["ticket"] != slot
            or ticket["state"] != 1 or not option.isdecimal() or int(option) >= len(ticket["list"])
        ):
            return self.denied_choice()
        actor = candle_mark(
            self.candle_state(route), source=ticket["from"], char_inst_id=ticket["list"][int(option)]["instId"],
            **self.candle_roster(current),
        )
        if actor is None:
            return self.denied_choice()
        self.light_candle(current, actor, ticket["from"])
        actor_data = current["troop"]["chars"][actor].copy()
        ticket["state"] = 2
        ticket["list"] = []
        ticket["result"] = actor_data
        player = current["player"]
        player["pending"] = player["pending"].copy()[1:]
        self.response["chars"] = [actor_data]

    def stash_state(self):
        return self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(STASH_STATE, {})

    def ensure_stash(self):
        if self.procedural_seed() is None:
            return False
        current = self.player_data["rlv2"]["current"]
        inventory = current["inventory"]
        if STASH_KEY not in inventory:
            inventory[STASH_KEY] = []
        limit = stash_limit(
            roguelike_theme(THEME), self.current_relic_ids(current),
            self.get_difficulty_buff_lst(current["game"]["modeGrade"]), self.unlocked_talents(current),
            self.stash_state().get("limitBonus", 0),
        )
        if STASH_LIMIT_KEY not in inventory or inventory[STASH_LIMIT_KEY] != limit:
            inventory[STASH_LIMIT_KEY] = limit
        if "copper" in current["module"]:
            self.sync_redraw_cost(current)
        return True

    def unlocked_talents(self, current):
        state = self.stash_state()
        return set(state["talents"]) if "talents" in state else self.live_talents(current)

    def live_talents(self, current):
        outer = self.player_data["rlv2"]["outer"]
        if ordinary_map(current["game"]) and THEME in outer and "unlocked" in outer[THEME]["buff"]:
            return {talent for talent, owned in outer[THEME]["buff"]["unlocked"] if owned}
        return set()

    def resolve_remix_band(self, current):
        pending = roguelike_pending(current, "GAME_INIT_RELIC")
        select = str(self.request_json.get("select"))
        if self.procedural_seed() is None or pending is None:
            return
        offered = pending["content"]["initRelic"]["items"]
        if select not in offered or offered[select]["id"] != REMIX_BAND:
            return
        variants = sorted(
            (band for band, ref in roguelike_theme(THEME)["bandRef"]
             if band != REMIX_BAND and ref["normalBandId"] == REMIX_BAND),
            key=lambda band: int(band.rpartition("_")[-1]),
        )
        if variants:
            events = current["player"]["pending"].copy()
            events[0]["content"]["initRelic"]["items"][select]["id"] = Random(
                f"{self.procedural_seed()}:yan-remix"
            ).choice(variants)
            current["player"]["pending"] = events

    def raise_level_cap(self, current):
        for fields in squad_fields(current, "level_limitation_up"):
            current["player"]["property"]["maxLevel"] += int(fields["up"]["value"])

    def grant_floor_stash(self, current, zone_index):
        if not self.ensure_stash():
            return
        floors = self.stash_state().setdefault("floorGrants", [])
        if zone_index in floors:
            return
        floors.append(zone_index)
        with self.shown_on_arrival(current):
            self.pay_floor_stash(current, zone_index)

    def window_stock(self, current):
        # The window of the tickets names those which went into the stash.
        stash = self.stash_entries(current) if STASH_KEY in current["inventory"] else ()
        return {**super().window_stock(current), "RECRUIT_TICKET": {str(at): item_id for at, item_id in enumerate(stash)}}

    def pay_floor_stash(self, current, zone_index):
        zone_id = current["map"]["zones"][str(zone_index)]["id"]
        self.grant_squad_relics(current, "zone_into_reward", f"zone:{zone_index}", zone_id=zone_id)
        for item_id, count in list(zone_rows(roguelike_theme(THEME), current["inventory"], FLOOR_ENTERED, zone_id)):
            self.add_run_relic(item_id)
            self.record_item("item_gain", item_id, count, "relic")
        rules = [
            (fields["id"]["valueStr"], int(fields["count"]["value"]))
            for fields in squad_fields(current, "zone_into_reward_stash_recruit")
        ]
        entries = self.stash_entries(current)
        rng = Random(f"{self.procedural_seed()}:{zone_index}:yan-stash")
        room = current["inventory"][STASH_LIMIT_KEY] - len(entries)
        granted = floor_stash_grants(roguelike_theme(THEME), rules, room, rng)
        if granted:
            current["inventory"][STASH_KEY] = [*entries, *granted]
            self.record_node_fact("stash_grant", stashIds=granted)

    def enter_stash_node(self, current):
        key = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        entered = self.stash_state().setdefault("nodeHope", [])
        if key in entered:
            return
        entered.append(key)
        hope = stash_node_hope(
            roguelike_theme(THEME), list(squad_fields(current, "node_into_reward")),
            self.unlocked_talents(current),
        )
        if hope:
            reward, = self.gain_from_coin(current, "rogue_5_population", hope, "")
            self.response["items"] = [reward]
            self.record_item("item_gain", reward["id"], reward["count"], "yan_stash_node")

    def stash_entries(self, current):
        return [*current["inventory"][STASH_KEY].copy()]

    def denied_stash(self):
        self.response.update(result=1, error="Unavailable Yan recruit stash")

    def dismiss_stash_use(self, current):
        if (
            self.request_json.get("choice") == "choice_leave" and self.procedural_seed() is not None
            and current["player"]["cursor"]["position"] is not None
            and self.get_current_node()["type"] == STASH_NODE
            and roguelike_pending(current, "USE_STASHED_TICKET") is not None
        ):
            current["player"]["pending"] = current["player"]["pending"].copy()[1:]

    def stash_scene(self, current):
        if self.procedural_seed() is None or current["player"]["cursor"]["position"] is None:
            return None
        pending = roguelike_pending(current, "SCENE")
        if pending is None or self.get_current_node()["type"] != STASH_NODE:
            return None
        return pending["content"]["scene"]

    def show_stash_scene(self, current):
        entries = self.stash_entries(current)
        borrow = self.candle_offer(current, self.route_state(), "camp") is not None
        choices = {STASH_USE_CHOICE: int(bool(entries)), CANDLE_BORROW: int(borrow), STASH_LEAVE_CHOICE: 1}
        additional = {
            STASH_USE_CHOICE: {"costs": [], "rewards": []},
            CANDLE_BORROW: {"costs": [], "rewards": [self.item_entry(YAN_CANDLE_TICKET, 1)]},
            STASH_LEAVE_CHOICE: {"costs": [], "rewards": [self.item_entry("rogue_5_hp", STASH_HEAL)]},
        }
        if self.trial_offered():
            choices[CAMP_TRIALS[0]] = 1
            additional[CAMP_TRIALS[0]] = {"costs": [], "rewards": []}
        if self.unceasing_offered(self.route_state()):
            choices[UNCEASING_ASK[0]] = 1
            additional[UNCEASING_ASK[0]] = {"costs": [], "rewards": []}
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [client_reward_preview({
            "index": "e_7", "type": "SCENE",
            "content": {"scene": {"id": STASH_SCENE, "choices": choices, "choiceAdditional": additional}},
        })]

    def select_stash(self, current, scene):
        choice = self.request_json.get("choice")
        if choice not in scene["choices"] or not scene["choices"][choice]:
            return self.denied_choice()
        scene_id = scene["id"]
        if scene_id == CANDLE_CAMP_DONE:
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            return self.finish_node(current)
        if choice in UNCEASING_ASK or scene_id in (*UNCEASING_SHOWN, *UNCEASING_TAKEN):
            return self.select_unceasing(current, scene_id, choice)
        if scene_id != STASH_SCENE:
            return self.denied_choice()
        if choice in CAMP_TRIALS:
            return self.start_trial(current, scene_id, choice)
        if choice == CANDLE_BORROW:
            return self.borrow_candle(current, self.route_state(), scene_id, choice, CANDLE_CAMP_DONE)
        if choice == STASH_USE_CHOICE:
            entries = self.stash_entries(current)
            self.show_node_scene(CANDLE_CAMP_DONE)
            player = current["player"]
            event = stash_use_event(len(entries), candle_recruit_delta(current, entries[0]))
            player["pending"] = [event, *player["pending"].copy()]
        elif choice == STASH_LEAVE_CHOICE:
            prop = current["player"]["property"]
            before = prop["hp"]["current"]
            apply_run_resource(prop, "HP", STASH_HEAL)
            if healed := prop["hp"]["current"] - before:
                self.response["items"] = [self.item_entry("rogue_5_hp", healed)]
                self.record_item("item_gain", "rogue_5_hp", healed, "yan_stash")
            self.show_node_scene(CANDLE_CAMP_DONE)
        else:
            return self.denied_choice()
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)

    def select_unceasing(self, current, scene_id, choice):
        """拆解岁护 in the 烛堂 of a 指点迷津."""
        if choice in UNCEASING_TAKE:
            self.take_unceasing(current)
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        next_scene = roguelike_theme(THEME)["choices"][choice]["nextSceneId"]
        if next_scene is not None:
            self.show_node_scene(next_scene)
        else:
            self.finish_node(current)

    def rlv2_stashRecruitTicket(self):
        if not self.ensure_stash():
            return self.denied_stash()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        ticket_id = str(self.request_json.get("index"))
        pending = roguelike_pending(current, "RECRUIT")
        tickets = current["inventory"]["recruit"]
        if ticket_id in self.stash_state().get("stashed", ()) and tickets[ticket_id]["state"] == 2:
            return
        if pending is None or pending["content"]["recruit"]["ticket"] != ticket_id or ticket_id not in tickets:
            return self.denied_stash()
        ticket = tickets[ticket_id]
        entries = self.stash_entries(current)
        stored = stash_entry(roguelike_theme(THEME), ticket)
        if (
            stored is None or ticket["state"] != 1 or ticket["from"] == "initial"
            or any(event["type"] == "GAME_INIT_RECRUIT" for _, event in player["pending"])
            or len(entries) >= current["inventory"][STASH_LIMIT_KEY]
        ):
            return self.denied_stash()
        ticket["state"] = 2
        ticket["list"] = []
        ticket["result"] = None
        current["inventory"][STASH_KEY] = [*entries, stored]
        player["pending"] = player["pending"].copy()[1:]
        if not player["pending"]:
            player["state"] = "WAIT_MOVE"
        self.stash_state().setdefault("stashed", []).append(ticket_id)
        self.record_node_fact("stash_recruit", ticketId=ticket_id, stashId=stored)

    def rlv2_useStashedTicket(self):
        if not self.ensure_stash():
            return self.denied_stash()
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        requested = str(self.request_json.get("id"))
        pending = roguelike_pending(current, "USE_STASHED_TICKET")
        if self.request_json.get("id") is None:
            if pending is None:
                scene = roguelike_pending(current, "SCENE")
                if scene is None or scene["content"]["scene"]["id"] != CANDLE_CAMP_DONE:
                    return self.denied_stash()
                return
            player["pending"] = player["pending"].copy()[1:]
            return
        if pending is None:
            return self.retry_stashed_use(current, requested)
        use = pending["content"]["useStashedTicket"]
        entries = self.stash_entries(current)
        if use["count"] <= 0 or not entries:
            return self.denied_stash()
        if requested in entries:
            stash_id = requested
        elif requested.isdecimal() and int(requested) < len(entries):
            stash_id = entries[int(requested)]
            logger.warning("useStashedTicket received a stash position %s for %s", requested, stash_id)
        else:
            return self.denied_stash()
        if not self.get_ticket_char_obj_lst(stash_id):
            return self.denied_stash()

        ticket_id = self.add_run_ticket(stash_id, "stash")
        recruit = self.open_run_ticket(ticket_id)
        entries.remove(stash_id)
        current["inventory"][STASH_KEY] = entries
        events = player["pending"].copy()
        head = [recruit]
        if use["count"] > 1 and entries:
            events[0]["content"]["useStashedTicket"]["count"] = use["count"] - 1
            head.append(events[0])
        player["pending"] = [*head, *events[1:]]
        self.stash_state().setdefault("opened", {})[ticket_id] = {"stashId": stash_id, "request": requested}
        self.record_node_fact("stash_use", ticketId=ticket_id, stashId=stash_id)

    def close_copper_event(self, current):
        player = current["player"]
        player["pending"] = player["pending"].copy()[1:]
        if not len(player["pending"]) and player["state"] == "PENDING":
            player["state"] = "WAIT_MOVE"

    def close_gild_event(self, current, left):
        player = current["player"]
        rest = player["pending"].copy()[1:]
        if rest and rest[0]["type"] == "SCENE" and rest[0]["content"]["scene"]["id"] != GILD_HOST:
            player["pending"] = rest
            return
        if rest and rest[0]["type"] == "SCENE":
            rest = rest[1:]
        self.show_node_scene(GILD_LEFT if left else GILD_DONE)
        player["pending"] = [*player["pending"].copy(), *rest]

    def leave_gild_scene(self, current):
        """Handle choice_leave on a gild follow-up scene or its replay; False when the request is not about one."""
        player = current["player"]
        cursor = player["cursor"]
        position = cursor["position"]
        marker = [cursor["zone"], position.copy() if position is not None else None]
        events = player["pending"].copy()
        shown = next((event for event in events if event["type"] == "SCENE"), None)
        # Only the login host may sit below a GILD_COPPER; any other scene is read from the front.
        if shown is not None and shown is not events[0] and not (
            events[0]["type"] == "GILD_COPPER" and shown["content"]["scene"]["id"] == GILD_HOST
        ):
            shown = None
        if shown is None:
            if (
                self.request_json.get("choice") == "choice_leave" and not player["pending"]
                and player["state"] == "WAIT_MOVE" and self.procedural_seed() is not None
                and self.stash_state().get("gildSceneLeft") == marker
            ):
                self.replay_state(current)
                return True
            return False
        scene = shown["content"]["scene"]
        if scene["id"] not in (GILD_HOST, GILD_DONE, GILD_LEFT):
            return False
        choice = self.request_json.get("choice")
        if choice not in scene["choices"] or not scene["choices"][choice]:
            self.denied_choice()
            return True
        self.stash_state()["gildSceneLeft"] = marker
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice)
        if scene["id"] == GILD_HOST:
            closed = (shown, events[0]) if events[0]["type"] == "GILD_COPPER" else (shown,)
            player["pending"] = [event for event in events if all(event is not gone for gone in closed)]
            if not len(player["pending"]) and player["state"] == "PENDING":
                player["state"] = "WAIT_MOVE"
        else:
            self.close_copper_event(current)
        return True

    def host_bare_gild(self, current):
        """Put a host scene under a GILD_COPPER that has none: the client cannot show its dialog over the map."""
        player = current["player"]
        if (
            not len(player["pending"]) or player["pending"][0]["type"] != "GILD_COPPER"
            or any(event["type"] == "SCENE" for _, event in player["pending"])
        ):
            return
        player["state"] = "PENDING"
        player["pending"] = [*player["pending"].copy(), self.node_scene_event(GILD_HOST)]

    def restore_pending(self):
        """Repair, at login, the pending events an older build left in a shape the client cannot show."""
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        if self.procedural_seed() is None or not len(player["pending"]):
            return
        self.host_bare_gild(current)
        draw = roguelike_pending(current, "DRAW_COPPER")
        if draw is None or "drawCopper" not in draw["content"]:
            return
        content = draw["content"]["drawCopper"]
        divine_id = content["divineEventId"] if "divineEventId" in content else None
        if not isinstance(divine_id, str) or not divine_id.startswith("rogue_5_levelEVE_"):
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        route = self.route_state()
        if HOSTED_DRAW in progress and progress[HOSTED_DRAW]["scene"] is None:
            levels = drawn_levels(current, draw)
            events = player["pending"].copy()
            divine = events[0]["content"]["drawCopper"]
            divine["divineEventId"] = self.throw_divine(progress[HOSTED_DRAW], divine["divineEventId"], levels)
            player["pending"] = events
        elif route is not None and route["skyEntered"] and player["cursor"]["position"] is not None:
            self.settle_sky_draw(current, route, draw)
            self.show_node_scene(PORTAL_READY)

    def replay_state(self, current, *, grants=False):
        player = current["player"]
        position = player["cursor"]["position"]
        self.replay_player_pending(player, position.copy() if position is not None else None)
        if grants:
            self.replay_entry_grants(current)

    def copper_event(self, current, kind):
        if self.procedural_seed() is None or "copper" not in current["module"]:
            return None
        return roguelike_pending(current, kind)

    def rlv2_changeYanCopper(self):
        current = self.player_data["rlv2"]["current"]
        index = self.request_json.get("index")
        spent = self.stash_state().setdefault("copperChanged", []) if self.procedural_seed() else []
        closed = self.stash_state().setdefault("copperClosed", []) if self.procedural_seed() else []
        pending = self.copper_event(current, "CHANGE_COPPER")
        if pending is None:
            if index is None and "CHANGE_COPPER" in closed:
                return self.replay_state(current, grants=True)
            if index is not None and str(index) in spent:
                self.replay_state(current, grants=True)
                return self.movement_response(deleted={"rlv2": {"current": {"module": {"copper": {"bag": [str(index)]}}}}})
            return self.denied_copper()
        bag = current["module"]["copper"]["bag"]
        # The client lists a coin which is never changed like the others; choosing it leaves the box as it is.
        if index is None or str(index) in bag and bag[str(index)]["id"] in KEPT_COINS:
            closed.append("CHANGE_COPPER")
            return self.close_copper_event(current)
        target = change_target(pending["content"]["changeCopper"]["newCopper"])
        if str(index) not in bag or target is None:
            return self.denied_copper()
        index = str(index)
        new_key = next_coin_key(bag, spent)
        lost = bag[index].copy()
        del bag[index]
        spent.append(index)
        bag[new_key] = {
            "id": target, "isDrawn": False, "layer": first_layer(target), "countDown": 0, "ts": int(faketime()),
        }
        gained = self.coin_swapped(current, lost, new_key)
        for fields in squad_fields(current, "copper_change_reward"):
            for reward in self.gain_from_coin(current, fields["id"]["valueStr"], int(fields["count"]["value"]), ""):
                gained.append(reward)
                self.record_item("item_gain", reward["id"], reward["count"], "yan_copper_change")
        if gained:
            self.response["items"] = gained
        self.record_node_fact("copper_change", coinKey=index, newKey=new_key, coinId=target, lostId=lost["id"])
        self.close_copper_event(current)

    def rlv2_gildYanCopper(self):
        current = self.player_data["rlv2"]["current"]
        choice = str(self.request_json.get("choice"))
        gilded = self.stash_state().setdefault("copperGilded", []) if self.procedural_seed() else []
        closed = self.stash_state().setdefault("copperClosed", []) if self.procedural_seed() else []
        pending = self.copper_event(current, "GILD_COPPER")
        if pending is None:
            if (
                (self.request_json.get("leave") and "GILD_COPPER" in closed)
                or (not self.request_json.get("leave") and choice in gilded)
            ):
                return self.replay_state(current, grants=True)
            return self.denied_copper()
        if self.request_json.get("leave"):
            closed.append("GILD_COPPER")
            return self.close_gild_event(current, True)
        gild = pending["content"]["gildCopper"]
        bag = current["module"]["copper"]["bag"]
        prop = current["player"]["property"]
        kind = roguelike_theme(THEME)["items"][gild["priceId"]]["type"]
        if choice not in bag or kind not in DIRECT_RESOURCES or prop[DIRECT_RESOURCES[kind]] < gild["cost"]:
            return self.denied_copper()
        target = gild_target(bag[choice]["id"], gild["type"])
        if target is None:
            return self.denied_copper()
        apply_run_resource(prop, kind, -gild["cost"])
        plain = bag[choice]["id"]
        bag[choice]["id"] = target
        self.box_changed(current)
        gilded.append(choice)
        self.record_item("item_spend", gild["priceId"], gild["cost"], "yan_copper_gild")
        self.record_node_fact(
            "copper_gild", coinKey=choice, coinId=target, plainId=plain, gildType=gild["type"],
        )
        self.close_gild_event(current, False)

    def redraw_done(self, zone):
        redraw = self.stash_state().get("redraw")
        return redraw["done"] if redraw is not None and redraw["zone"] == zone else 0

    def sync_redraw_cost(self, current):
        sync_redraw_cost(current, self.redraw_done(current["player"]["cursor"]["zone"]))

    def rlv2_redrawYanCopper(self):
        current = self.player_data["rlv2"]["current"]
        if self.procedural_seed() is None or "copper" not in current["module"]:
            return self.denied_copper()
        zone = self.redraw_zone(current["player"]["cursor"]["zone"])
        frozen = self.request_json.get("freezeIndexes")
        frozen = [] if frozen is None else frozen
        done = self.redraw_done(zone)
        kit_price = redraw_price(current["game"]["modeGrade"], done)
        gold_price = freeze_price(len(frozen)) if isinstance(frozen, list) else 0
        prop = current["player"]["property"]
        consumable = current["inventory"]["consumable"]
        if (
            not self.can_redraw(current, frozen) or kit_count(consumable) < kit_price
            or prop["gold"] < gold_price
        ):
            return self.denied_copper()
        if kit_price:
            spend_kit(consumable, kit_price)
            self.record_item("item_spend", DIVINATION_KIT, kit_price, "yan_copper_redraw")
        if gold_price:
            apply_run_resource(prop, "GOLD", -gold_price)
            self.record_item("item_spend", "rogue_5_gold", gold_price, "yan_copper_redraw")
        rng_key = f"{self.procedural_seed()}:yan-redraw:{zone}:{done}"
        self.stash_state()["redraw"] = {"zone": zone, "done": done + 1}
        gained, throw = self.redraw_coins(current, rng_key, frozen)
        self.sync_redraw_cost(current)
        for reward in gained:
            self.record_item("item_gain", reward["id"], reward["count"], "yan_copper_redraw")
        self.record_node_fact(
            "yan_copper_redraw", copper=list(throw["copper"]), frozen=list(frozen), **throw_record(current, throw),
        )
        self.response.update(throw)

    def can_redraw(self, current, frozen):
        copper = current["module"]["copper"]
        drawn = drawn_keys(copper["bag"])
        if not isinstance(frozen, list) or len(drawn) <= len(frozen):
            return False
        if any(type(key) is not str or key not in drawn for key in frozen) or len(set(frozen)) != len(frozen):
            return False
        if frozen and (not copper["redrawFreeze"] or len(frozen) > copper["redrawFreezeCnt"]):
            return False
        return all(event["type"] not in YAN_COPPER_SCREENS for _, event in current["player"]["pending"])

    def denied_copper(self):
        self.response.update(result=1, error="Unavailable Yan copper action")

    def retry_stashed_use(self, current, requested):
        pending = roguelike_pending(current, "RECRUIT")
        if pending is not None:
            ticket_id = pending["content"]["recruit"]["ticket"]
            opened = self.stash_state().get("opened", {}).get(ticket_id)
            if opened is not None and requested in (opened["stashId"], opened["request"]):
                return
        self.denied_stash()

    def is_stash_ticket(self, ticket_id):
        if self.procedural_seed() is None:
            return False
        tickets = self.player_data["rlv2"]["current"]["inventory"]["recruit"]
        return ticket_id in tickets and "from" in tickets[ticket_id] and tickets[ticket_id]["from"] == "stash"

    def recruit_stashed(self):
        current = self.player_data["rlv2"]["current"]
        ticket_id = str(self.request_json.get("ticketIndex"))
        tickets = current["inventory"]["recruit"]
        fresh = tickets[ticket_id]["state"] == 1
        super().rlv2_recruitChar()
        ticket = tickets[ticket_id]
        if not fresh or self.response.get("result") == 1 or ticket["state"] != 2 or ticket["result"] is None:
            return
        buffs = self.light_candle(current, ticket["result"]["instId"], "stash")
        if buffs is None:
            return
        ticket["result"]["charBuff"] = buffs
        if "chars" in self.response:
            self.response["chars"][0]["charBuff"] = buffs.copy()

    def return_expedition_candle(self, current, inst_id):
        self.light_candle(current, inst_id, "scout_return")

    def light_candle(self, current, inst_id, source):
        """Mark a recruited char as candle-lit; returns its buffs, None when it already was."""
        lit = self.candle_state(self.route_state()).setdefault("litIds", [])
        if inst_id in lit:
            return None
        lit.append(inst_id)
        char = current["troop"]["chars"][inst_id]
        buffs = [*(char["charBuff"].copy() if "charBuff" in char else ()), YAN_CANDLE_BUFF]
        char["charBuff"] = buffs
        self.record_node_fact("yan_candle", charInstId=inst_id, source=source)
        return buffs

    def start_candle_expedition(self, current, scene_id):
        player = current["player"]
        player["pending"] = [{
            "index": "e_8", "type": "EXPEDITION", "content": {"expedition": {
                "type": "GUIDED", "cost": 1, "priceId": "rogue_5_hp", "_choiceId": YAN_SCOUT_CHOICE,
            }},
        }, *player["pending"].copy()]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=YAN_SCOUT_CHOICE)

    def scout_candidates(self, current):
        sendable = set(sendable_operators(current["troop"]))
        unlit = candle_candidates(self.candle_state(self.route_state()), **self.candle_roster(current))
        return [inst for inst in unlit if inst in sendable]

    def hosted_content(self, scene_id):
        # The page behind 提请引烛 is not among the scenes of the shared 先行一步.
        return super().hosted_content(SCOUT if scene_id == SCOUT_SENT else scene_id)

    def hosted_scene(self, content, scene_id):
        """PRTS: every 先行一步 offers 提请引烛."""
        pending = super().hosted_scene(content, scene_id)
        if content.kind == "EXPEDITION" and scene_id == SCOUT:
            current = self.player_data["rlv2"]["current"]
            scene = pending["content"]["scene"]
            payable = current["player"]["property"]["hp"]["current"] >= 2
            scene["choices"][YAN_SCOUT_CHOICE] = int(payable and bool(self.scout_candidates(current)))
            scene["choiceAdditional"][YAN_SCOUT_CHOICE] = {
                "costs": [self.item_entry("rogue_5_hp", 1)], "rewards": [],
            }
        return pending

    def select_hosted_scene(self, content, scene_id):
        if content.kind != "EXPEDITION" or self.request_json.get("choice") != YAN_SCOUT_CHOICE:
            return super().select_hosted_scene(content, scene_id)
        current = self.player_data["rlv2"]["current"]
        choices = roguelike_pending(current, "SCENE")["content"]["scene"]["choices"]
        if YAN_SCOUT_CHOICE not in choices or not choices[YAN_SCOUT_CHOICE]:
            return self.refuse_node_choice()
        if roguelike_pending(current, "EXPEDITION") is None:
            self.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_EXPEDITION] = {
                "key": self.node_record_key(), "choice": YAN_SCOUT_CHOICE,
            }
            self.start_candle_expedition(current, scene_id)

    def rlv2_hostedExpeditionChoice(self):
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "EXPEDITION")
        if pending is None or pending["content"]["expedition"]["_choiceId"] != YAN_SCOUT_CHOICE:
            return super().rlv2_hostedExpeditionChoice()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if progress[HOSTED_EXPEDITION]["key"] != self.node_record_key():
            return self.refuse_node_choice()
        choice = self.request_json.get("choice")
        if self.request_json.get("leave") or choice in (None, ""):
            del progress[HOSTED_EXPEDITION]
            return self.show_story_scene(SCOUT)
        hp = current["player"]["property"]["hp"]
        if hp["current"] < 2 or str(choice) not in self.scout_candidates(current):
            return self.refuse_node_choice()
        apply_run_resource(current["player"]["property"], "HP", -1)
        self.count_life_loss(current)
        self.node_record(EXPEDITION_NODES, create=True)["sent"] = str(choice)
        EXPEDITION_NODES.send(self, current, str(choice))
        self.stash_state().setdefault(CANDLE_SCOUTS, []).append(str(choice))
        del progress[HOSTED_EXPEDITION]
        self.show_story_scene(SCOUT_SENT)

    def light_scouts(self, current):
        """The operators a 引烛 took come back as 伺烛客, with the rewards of any scout."""
        if self.procedural_seed() is None or not (waiting := self.stash_state().get(CANDLE_SCOUTS)):
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        away = {row["charInstId"] for row in progress[EXPEDITION_RUN]["away"]}
        if not (back := [inst for inst in waiting if inst not in away]):
            return
        self.stash_state()[CANDLE_SCOUTS] = [inst for inst in waiting if inst in away]
        troop = current["troop"]
        for inst in back:
            self.light_candle(current, inst, "scout_return")
        report = merged_return_report(troop["expeditionReturn"], [], [])
        for entry in return_report_chars(report):
            if entry["instId"] in back:
                entry["isCandle"] = True
        troop["expeditionReturn"] = report

    def depart_candle(self, current, route):
        if route is None or not self.early_candle_scout(route):
            return self.denied_choice()
        node = self.get_current_node()
        if "realContent" not in node or node["realContent"]["scene"] != SCOUT:
            return self.denied_choice()
        if self.request_json.get("leave"):
            self.show_node_scene(SCOUT)
            return
        hp = current["player"]["property"]
        roster = self.candle_roster(current)
        result = candle_depart(
            route["candle"], floor=self.floor_number(), node_id=node["index"], hp=hp["hp"]["current"],
            char_inst_id=str(self.request_json.get("choice")), **roster,
        )
        if result is None:
            return self.denied_choice()
        apply_run_resource(hp, "HP", -result["hpCost"])
        self.count_life_loss(current)
        actor = result["charInstId"]
        current["troop"]["expedition"] = [*roster["away_ids"], actor]
        route["candle"].setdefault("departures", {})[str(result["departureFloor"])] = {
            **result, "returned": False,
        }
        self.record_node_fact("expedition_depart", charInstId=actor, hpCost=result["hpCost"])
        self.show_node_scene(SCOUT_SENT)

    def leave_node(self, *, advance_floor=False):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        previous_zone = cursor["zone"]
        if self.procedural_seed() is not None:
            self.pay_squad_node_cost(self.player_data["rlv2"]["current"])
        self.leave_candle_node(advance_floor=advance_floor)
        self.light_scouts(self.player_data["rlv2"]["current"])
        if self.procedural_seed() is not None and cursor["zone"] != previous_zone:
            self.grant_floor_stash(self.player_data["rlv2"]["current"], cursor["zone"])

    def leave_candle_node(self, *, advance_floor):
        route = self.route_state()
        state = route.get("candle") if route is not None else None
        if state is None:
            return super().leave_node(advance_floor=advance_floor)
        old_floor = self.floor_number()
        super().leave_node(advance_floor=advance_floor)
        floor = self.floor_number()
        if floor != old_floor + 1:
            return
        current = self.player_data["rlv2"]["current"]
        roster = self.candle_roster(current)
        result = candle_return(state, floor=floor, **roster)
        if result is None:
            return
        actor = result["charInstId"]
        troop = current["troop"]
        troop["expedition"] = [inst for inst in roster["away_ids"] if inst != actor]
        troop["expeditionReturn"] = merged_return_report(
            troop["expeditionReturn"],
            [{
                "instId": actor, "isUpgrade": self.promote_returned(current, actor),
                "isCure": False, "isCandle": result["isCandle"],
            }],
            [],
        )
        troop["hasExpeditionReturn"] = True
        state["departures"][str(result["departureFloor"])]["returned"] = True
        self.light_candle(current, actor, "scout_return")
        state["returnInstId"] = actor

    def rlv2_confirmExpeditonReturn(self):
        route = self.route_state()
        state = route.get("candle") if route is not None else None
        if state is None or "returnInstId" not in state:
            return
        troop = self.player_data["rlv2"]["current"]["troop"]
        report = troop["expeditionReturn"]
        if not troop["hasExpeditionReturn"] or report is None:
            return
        entries = return_report_chars(report).copy()
        if all(entry["isCandle"] for entry in entries) and any(
            entry["instId"] == state["returnInstId"] for entry in entries
        ):
            troop["hasExpeditionReturn"] = False
            troop["expeditionReturn"] = None
            state.pop("returnInstId")

    def rlv2_confirmHostedExpeditionReturn(self):
        super().rlv2_confirmHostedExpeditionReturn()
        route = self.route_state()
        state = route.get("candle") if route is not None else None
        if state is not None and "returnInstId" in state:
            state.pop("returnInstId")

    def other_clarity_ending(self, route):
        return self.body_committed(route) or self.e4_committed(route)

    def valid_clarity_scene(self, route, scene_id):
        if route.get("clarity") is None:
            return False
        node = self.get_current_node()
        return (
            "realContent" in node and "scene" in node["realContent"]
            and node["realContent"]["scene"] == CLARITY_SCENE_ORIGINS[scene_id]
        )

    def current_relic_ids(self, current):
        return tuple(item["id"] for _, item in current["inventory"]["relic"])

    def clarity_action(self, current, route, scene_id, choice):
        node = self.get_current_node()
        candles = candle_available(route.get("candle"), **self.candle_roster(current))
        return clarity_choice(
            route.get("clarity"), floor=self.floor_number(), node_id=node["index"], scene_id=scene_id,
            choice_id=choice, sky_entered=route["skyEntered"], candle_count=len(candles),
            relic_ids=self.current_relic_ids(current), other_committed=self.other_clarity_ending(route),
        )

    def apply_clarity_choice(self, current, route, scene_id, choice, outcome):
        route["clarity"]["phase"] = outcome["phase"]
        if choice == BRUSH_CLOSE and self.has_earned_moji(route):
            candles = candle_available(route.get("candle"), **self.candle_roster(current))
            self.apply_fifth_altar(current, route, candles)
        if outcome["relicId"] is not None:
            self.add_run_relic(outcome["relicId"])
            self.response["items"] = [self.item_entry(outcome["relicId"], 1)]
            self.record_item("item_gain", outcome["relicId"], 1, "yan_clarity")
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["stageId"] is not None:
            offer_node_battle(self, current, outcome["stageId"])
        else:
            self.show_node_scene(outcome["nextSceneId"])

    def queue_clarity_reward(self, route, accepted):
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "BATTLE_REWARD")
        if pending is None:
            return
        node = self.get_current_node()
        reward_id = clarity_reward(
            route["clarity"], floor=self.floor_number(), node_id=node["index"], stage_id=node["stage"],
            accepted_battle=accepted, relic_ids=self.current_relic_ids(current),
            other_committed=self.other_clarity_ending(route),
        )
        if reward_id is None:
            return
        events = current["player"]["pending"].copy()
        groups = events[0]["content"]["battleReward"]["rewards"]
        index = len(groups)
        groups.append({"index": index, "done": False, "items": [{"sub": 0, "id": reward_id, "count": 1}]})
        current["player"]["pending"] = events
        route["clarity"].update(phase="reward", rewardIndex=index)

    def rlv2_chooseBattleReward(self):
        route = self.route_state()
        memory = route.get("memory") if route is not None else None
        if memory is not None and memory["phase"] == "reward" and self.claim_memory_reward(memory):
            return
        state = route.get("clarity") if route is not None else None
        if state is None or state["phase"] != "reward":
            return super().rlv2_chooseBattleReward()
        index = str(state["rewardIndex"])
        selected_cloud = str(self.request_json.get("index")) == index and str(self.request_json.get("sub")) == "0"
        if not selected_cloud:
            return super().rlv2_chooseBattleReward()
        current = self.player_data["rlv2"]["current"]
        before = self.has_relic(CLOUD)
        super().rlv2_chooseBattleReward()
        if before or not self.has_relic(CLOUD):
            return
        node = self.get_current_node()
        claimed = clarity_claim(
            state, floor=self.floor_number(), node_id=node["index"], stage_id=node["stage"], item_id=CLOUD,
        )
        if claimed is not None:
            state.update(claimed)
            current["player"]["toEnding"] = "ro5_ending_3"
            current["player"]["chgEnding"] = True

    def squad_ids(self):
        squad = self.request_json.get("squad", [])
        slots = squad.get("slots") if isinstance(squad, dict) else squad
        if not isinstance(slots, list) or any(slot is not None and not isinstance(slot, dict) for slot in slots):
            return None
        return tuple(str(slot["charInstId"]) for slot in slots if slot and slot.get("charInstId"))

    def candle_squad_can_battle(self, route, stage_id):
        current = self.player_data["rlv2"]["current"]
        roster = self.candle_roster(current)
        actors = self.squad_ids()
        if actors is None or set(actors).intersection(roster["away_ids"]):
            return False
        if stage_id != CLARITY_BOSS:
            return True
        return (
            route["clarity"]["phase"] == "ritual" and self.floor_number() == 6
            and not self.other_clarity_ending(route) and self.has_relic(CLOUD)
            and clarity_squad(actors, candle_available(route["candle"], **roster))
        )

    def rlv2_moveAndBattleStart(self):
        super().rlv2_moveAndBattleStart()
        if not self.response.get("battleId") or self.replay_delta is not None:
            return
        route = self.route_state()
        if route is not None and route.get("memory") is not None:
            node = self.get_current_node()
            self.put_back_memory_coins_if_left(route, node)
            if node["stage"] == HUNT_BOSS and self.has_earned_moji(route):
                route["memory"]["huntSquad"] = list(self.squad_ids())
            elif route.get("fifth") is not None and node["index"] == route["fifth"]["bossNodeId"]:
                route["fifth"]["finalSquad"] = list(self.squad_ids())
        if (
            route is not None and route.get("clarity") is not None
            and self.request_json.get("stageId") == CLARITY_BOSS
        ):
            route["clarity"]["finalSquad"] = list(self.squad_ids())

    def clarity_plan(self, current, route):
        """What follows the accepted battle on the route of ending 3, or None."""
        state, at = route.get("clarity"), self.node_location(current, self.get_current_node())
        ready = state is not None and clarity_squad(
            state.get("finalSquad", ()),
            candle_available(route.get("candle"), **self.candle_roster(current)),
        )
        return clarity_finish(
            state, floor=at["floor"], zone_id=at["zoneId"], node_id=at["nodeId"], stage_id=at["stageId"],
            accepted_battle=self.accepted_battle(), relic_ids=self.current_relic_ids(current),
            other_committed=self.other_clarity_ending(route), valid_final_squad=ready,
        )

    def accepted_battle(self):
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return next((fact for fact in reversed(facts) if fact["kind"] == "battle_finish"), None)

    def finish_clarity_reward(self, route):
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            return False
        node = self.get_current_node()
        state = route.get("clarity")
        if node["stage"] != CLARITY_BOSS and (state is None or state["phase"] != "claimed"):
            return False

        player = current["player"]
        result = self.clarity_plan(current, route)
        if result is not None and result["kind"] == "advance":
            state.update(result["state"])
            player["state"] = "WAIT_MOVE"
            player["pending"] = []
            self.leave_node(advance_floor=True)
            return True
        if node["stage"] == CLARITY_BOSS:
            queue_roguelike_settlement(self.player_data, result["endingId"] if result is not None else None)
            return True
        return False


    def node_location(self, current, node=None):
        cursor = current["player"]["cursor"]
        zone = current["map"]["zones"][str(cursor["zone"])]
        return {
            "floor": self.floor_number(), "zoneId": zone["id"],
            "nodeId": node["index"] if node is not None else None,
            "stageId": node["stage"] if node is not None and "stage" in node else None,
        }

    def has_earned_moji(self, route):
        state = route.get("memory")
        return state is not None and state["phase"] == "moji_claimed" and self.has_relic(YAN_MOJI)

    def memory_action(self, current, route, scene_id, choice):
        return memory_choice(
            route.get("memory"), at=self.node_location(current, self.get_current_node()), scene_id=scene_id,
            choice_id=choice, held_ids=self.current_relic_ids(current),
            resources=current["player"]["property"].copy(),
        )

    def memory_payment_preview(self, current, paid):
        prop = current["player"]["property"]
        costs = (
            ("rogue_5_hpmax", prop["hp"]["max"] - paid["hp"]["max"]),
            ("rogue_5_gold", prop["gold"] - paid["gold"]),
            ("rogue_5_population", prop["population"]["max"] - paid["population"]["max"]),
        )
        return [self.item_entry(resource, cost) for resource, cost in costs if cost]

    def select_memory(self, current, route, scene_id, choice):
        memory = route.get("memory")
        node = self.get_current_node()
        origin = MEMORY_SCENES[scene_id]
        floor, key = (3, "marketNodeId") if origin == MEMORY_MARKET else (5, "gazeNodeId")
        if (
            memory is None or self.floor_number() != floor or memory.get(key) != node["index"]
            or "realContent" not in node or "scene" not in node["realContent"]
            or node["realContent"]["scene"] != origin
        ):
            return self.denied_choice()
        if floor == 3 and not route["skyEntered"]:
            return self.denied_choice()

        if choice not in MEMORY_ACTIONS:
            self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
            if floor == 3:
                self.close_memory_detour(route)
            self.finish_node(current)
            return

        outcome = self.memory_action(current, route, scene_id, choice)
        if outcome is None:
            return self.denied_choice()
        if outcome["relicId"] is not None:
            for item in self.memory_payment_preview(current, outcome["resources"]):
                self.record_item("item_spend", item["id"], item["count"], "yan_memory")
            prop = current["player"]["property"]
            paid = outcome["resources"]
            prop["hp"] = paid["hp"]
            prop["gold"] = paid["gold"]
            prop["population"]["max"] = paid["population"]["max"]
            self.add_run_relic(outcome["relicId"])
            self.response["items"] = [self.item_entry(outcome["relicId"], 1)]
            self.record_item("item_gain", outcome["relicId"], 1, "yan_memory")

        memory["phase"] = outcome["phase"]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["stageId"] is not None:
            offer_node_battle(self, current, outcome["stageId"])
        else:
            self.show_node_scene(outcome["nextSceneId"])

    def close_memory_detour(self, route):
        route["skyEntered"] = False

    def put_back_memory_coins_if_left(self, route, node):
        memory = route.get("memory")
        if (
            memory is not None and self.floor_number() == 3 and route["skyEntered"]
            and node["index"] not in (memory.get("portalNodeId"), memory.get("marketNodeId"))
        ):
            self.close_memory_detour(route)

    def recording_is_ready(self, current, route, node):
        memory = route.get("memory")
        return (
            memory is not None and memory["phase"] == "recording"
            and recording_bound(memory, self.node_location(current, node)) and self.has_relic(YAN_SCOPE)
        )

    def face_memory(self):
        """直面祂 at a gate of a run with a Sky: the recording is fought on this node."""
        at = self.node_location(self.player_data["rlv2"]["current"], self.get_current_node())
        self.route_state()["memory"].update(phase="recording", gaze=[at["floor"], at["zoneId"], at["nodeId"]])
        return node_battle(YAN_RECORDING)

    def queue_memory_reward(self, memory, accepted):
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            return
        reward = memory_recording_reward(
            memory, at=self.node_location(current, self.get_current_node()), accepted_battle=accepted,
            held_ids=self.current_relic_ids(current),
        )
        if reward is None:
            return
        player = current["player"]
        events = player["pending"].copy()
        groups = events[0]["content"]["battleReward"]["rewards"]
        index = len(groups)
        groups.append({"index": index, "done": False, "items": [{"sub": 0, "id": reward, "count": 1}]})
        player["pending"] = events
        memory.update(phase="reward", rewardIndex=index, rewardSub=0)

    def claim_memory_reward(self, memory):
        index, sub = memory["rewardIndex"], memory["rewardSub"]
        if (
            str(self.request_json.get("index")) != str(index)
            or str(self.request_json.get("sub")) != str(sub)
        ):
            return False
        current = self.player_data["rlv2"]["current"]
        had_moji = self.has_relic(YAN_MOJI)
        super().rlv2_chooseBattleReward()
        if self.has_relic(YAN_MOJI) and not had_moji:
            outcome = memory_claim(
                memory, at=self.node_location(current, self.get_current_node()),
                accepted_claim={"index": index, "sub": sub, "itemId": YAN_MOJI},
            )
            if outcome is not None:
                memory.update(outcome)
        return True

    def active_departures(self, route):
        return {
            row["charInstId"] for row in (route.get("candle") or {}).get("departures", {}).values()
            if not row["returned"]
        }

    def apply_fifth_altar(self, current, route, available, *, from_scroll=False):
        troop = current["troop"]
        roster = self.candle_roster(current)
        active = self.active_departures(route)
        still_away = [
            inst for inst in roster["away_ids"]
            if not from_scroll or inst not in route["enrolled"] or inst in active
        ]
        blocked = [inst for inst in roster["recruited_ids"] if inst not in available and inst not in still_away]
        route["memory"]["altarAdded"] = blocked
        troop["expedition"] = [*still_away, *blocked]

    def fifth_context_boss(self, current, route, node):
        state = route.get("fifth")
        if (
            state is None or "realContent" not in node or "scene" not in node["realContent"]
            or node["realContent"]["scene"] != FIFTH_PLAN
        ):
            return None
        if len(node["next"]) != 1:
            return None
        pos = node["next"][0]
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        boss_id = self.get_node_idx(pos["x"], pos["y"])
        if boss_id in nodes and "stage" in nodes[boss_id] and nodes[boss_id]["stage"] == state["stageId"]:
            return nodes[boss_id]
        return None

    def fifth_action(self, current, route, scene_id, choice):
        node = self.get_current_node()
        boss = self.fifth_context_boss(current, route, node)
        if boss is None:
            return None
        return fifth_choice(
            route["fifth"], at=self.node_location(current, node), scene_id=scene_id, choice_id=choice,
            connected_boss_id=boss["index"], held_ids=self.current_relic_ids(current),
        )

    def select_fifth(self, current, route, scene_id, choice):
        outcome = self.fifth_action(current, route, scene_id, choice)
        if outcome is None:
            return self.denied_choice()
        state = route["fifth"]
        if outcome["bossStage"] is not None:
            boss = self.fifth_context_boss(current, route, self.get_current_node())
            boss["stage"] = outcome["bossStage"]
            state["stageId"] = outcome["bossStage"]
        state["phase"] = outcome["phase"]
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice)
        if outcome["nextSceneId"] is not None:
            self.show_node_scene(outcome["nextSceneId"])
        else:
            self.finish_node(current)

    def fifth_battle_permission(self, current, route, target, actors=None):
        state = route.get("fifth")
        if state is None:
            return None
        if actors is None:
            actors = self.squad_ids()
        roster = self.candle_roster(current)
        return fifth_squad(
            state, at=self.node_location(current, target), squad_ids=actors or (),
            recruited_ids=roster["recruited_ids"], current_away_ids=roster["away_ids"],
            held_ids=self.current_relic_ids(current),
        )

    def fifth_precursor(self, current, route, at):
        floor, stage = at["floor"], at["stageId"]
        if floor == 5 and stage == DEFAULT_BOSS:
            return "ro5_ending_1"
        if floor == 5 and stage == BODY_BOSS:
            body = route.get("body")
            if body is not None and body["phase"] == "ritual" and self.has_relic(TABLET):
                return BODY_ENDING
        if floor != 6:
            return None
        roster = self.candle_roster(current)
        if stage == CLARITY_BOSS:
            clarity = route.get("clarity")
            if (
                clarity is not None and clarity["phase"] == "ritual"
                and not self.other_clarity_ending(route) and self.has_relic(CLOUD)
                and clarity_squad(
                    clarity.get("finalSquad", ()), candle_available(route.get("candle"), **roster),
                )
            ):
                return "ro5_ending_3"
        if stage == HUNT_BOSS and route["released"] and self.scroll_ready(route):
            actors = set(route["memory"].get("huntSquad", ()))
            if actors and actors.issubset(route["enrolled"]) and actors.issubset(roster["recruited_ids"]):
                if actors.isdisjoint(roster["away_ids"]):
                    return HUNT_ENDING
        return None

    def fifth_onward(self, current, route):
        """The way from the accepted battle to the floor of ending 5, or None."""
        at = self.node_location(current, self.get_current_node())
        if at["stageId"] not in (DEFAULT_BOSS, BODY_BOSS, CLARITY_BOSS, HUNT_BOSS):
            return None
        precursor = self.fifth_precursor(current, route, at)
        if precursor is None:
            return None
        return fifth_destination(
            route["memory"], at=at, accepted_battle=self.accepted_battle(),
            held_ids=self.current_relic_ids(current), precursor_ending=precursor,
            existing_continuation=at["floor"] == 5 and self.clarity_plan(current, route) is not None,
        )

    def can_continue_ending(self, current, progress, stage_id):
        route = self.route_state()
        if route is None:
            return False
        if self.has_earned_moji(route):
            if route.get("fifth") is not None:
                return False
            if self.fifth_onward(current, route) is not None:
                return True
        plan = self.clarity_plan(current, route)
        if plan is not None and plan["kind"] == "advance":
            return True
        return stage_id in (ALTERED_BOSS, ALTERED_BODY_BOSS) and self.scroll_ready(route)

    def finish_fifth_reward(self, route):
        if not self.has_earned_moji(route):
            return False
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, "BATTLE_REWARD") is None:
            return False
        node = self.get_current_node()
        fifth = route.get("fifth")
        if fifth is not None:
            valid = self.fifth_battle_permission(current, route, node, fifth.get("finalSquad", ()))
            ending = fifth_finish(
                fifth, at=self.node_location(current, node), accepted_battle=self.accepted_battle(),
                held_ids=self.current_relic_ids(current), valid_final_squad=valid,
            )
            queue_roguelike_settlement(self.player_data, ending)
            return True

        destination = self.fifth_onward(current, route)
        if destination is None:
            return False

        route["fifth"] = destination
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        self.leave_node(advance_floor=True)
        troop = current["troop"]
        restored = fifth_restore(
            destination, at=self.node_location(current), current_away_ids=troop["expedition"].copy(),
            altar_added_ids=route["memory"].get("altarAdded", ()),
            active_departure_ids=self.active_departures(route),
        )
        if restored is not None:
            troop["expedition"] = list(restored)
        return True
