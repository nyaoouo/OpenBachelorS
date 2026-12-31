"""rogue_5 岁的界园志异: 狭路相逢, its two stories, its battles, what they pay and 以战伺烛."""
import logging
import re
from random import Random

from ...run_economy import economy, floor_value
from ..battle_pay import ticket_rows
from ..battle_report import DEPLOYED, battle_journal, duel_result
from ..challenge_map import SACRIFICE
from ..event_battle import drawn_stage, node_battle
from ..game import RUN_PROGRESS, roguelike_battle_result, roguelike_theme
from ..incident import LEAVE
from ..items import available_run_relics
from ..map import random_columns
from ..meta import roguelike_talent_ids
from ..nodes import NODE_KINDS, DrawnNodes, node_scene, node_unlocked, normal_run, register_season_content
from ..relic_draw import draw_relics
from ..relics import add_relic_layers
from ..route import MAX_ROWS, column_cells, foot_cell
from ....util.run_random import weighted_sample
from .coin_gain import EXTRA_DROP_TALENT, coin_drops
from .copper import change_target, coin_ticket_changes
from .sky_gate import GATE_NODE


logger = logging.getLogger(__name__)

THEME = "rogue_5"
DUEL = NODE_KINDS["DUEL"]
TALENT = "rogue_5_outbuff_8"  # 《论道篇》
SCENE = re.compile(r"scene_ro5_sala([12])_(enter|[123])")
# story -> the forms of its battle, and the battle of 以战伺烛, whose winners are lit
STAGES = {"1": ("ro5_duel_1", "ro5_duel_1_b"), "2": ("ro5_duel_2", "ro5_duel_2_b", "ro5_duel_2_c")}
LIT_STAGES = {"1": "ro5_duel_3", "2": "ro5_duel_4"}
DUEL_STAGES = frozenset((*(stage for forms in STAGES.values() for stage in forms), *LIT_STAGES.values()))
# In the official levels the enemies are picked left of this column and fought right of it.
ARENA_COLUMN = 10
# The results of battle_report.duel_result.
DRAW, WON = 2, 3
NO_RELIC_ROW = (0, {}, 0)


class DuelNodes(DrawnNodes):
    """DUEL content of rogue_5: one of two stories, each with its own battle and one for a candle."""

    kind = "DUEL"
    bucket = "duelNodes"

    def content(self, route):
        return STAGES if normal_run(route) and node_unlocked(route, TALENT) else None

    def place(self, route, zone, floor):
        return []

    def owns(self, route, scene_id):
        return normal_run(route) and SCENE.fullmatch(scene_id) is not None

    def enter_scene(self, route, rng):
        return None if self.content(route) is None else weighted_sample(rng, economy("duel.scene_weights"))[0]

    def scene(self, route, scene_id, record):
        story, part = SCENE.fullmatch(scene_id).groups()
        first, fight, decline, candle, lit_fight = (f"choice_ro5_sala{story}_{number}" for number in range(1, 6))
        choices = {"enter": (first, candle, decline), "1": (fight,), "2": (LEAVE,), "3": (lit_fight,)}[part]
        return node_scene(THEME, scene_id, choices)

    def rewards(self, route, scene_id, choice_id, record):
        return []

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        story, number = SCENE.fullmatch(scene_id)[1], choice_id.rpartition("_")[2]
        if number == "2":
            key = f"{route.procedural_seed()}:yan-duel:{route.node_record_key()}"
            return node_battle(drawn_stage(STAGES[story], route.floor_number(), key))
        return node_battle(LIT_STAGES[story]) if number == "5" else None


DUEL_NODES = DuelNodes()
register_season_content(THEME, "DUEL", DUEL_NODES)


class DuelMixin:
    """What a rogue_5 run does for 狭路相逢."""

    # the duel whose report is being read: {"stage", "group"}; group is 0 unless it was won
    duel = None

    def place_floor_nodes(self, zone, floor):
        # The official table lists DUEL for the zones 3 to 6; 始末陵 is zone_6, with columns of its own.
        if self.draws_kinds(floor) or zone["id"] == "zone_6" and self.last_floor(zone) is not None:
            self.hold_duel(zone, floor)
        super().place_floor_nodes(zone, floor)

    def hold_duel(self, zone, floor):
        """Add a 狭路相逢 to a floor, with the chance of the floor."""
        nodes = zone["nodes"]
        rng = Random(f"{self.procedural_seed()}:floor-duel:{floor}")
        if (
            DUEL_NODES.room(self, floor) and rng.random() < floor_value(economy("duel.floor_chance"), floor)
            and (node := self.duel_cell(nodes, floor, rng)) is not None
        ):
            node.pop("stage", None)
            node["type"] = DUEL

    def duel_cell(self, nodes, floor, rng):
        """A new cell, or where every column is full a drawn one which holds no battle, gate or 失与得.

        A last floor keeps its shape: one of its cells without a battle, scene or merchant.
        """
        if not self.draws_kinds(floor):
            shop = self.get_node_type_int(THEME, self.NodeType.SHOP)
            quiet = [
                node for node in nodes.values()
                if "stage" not in node and "realContent" not in node and node["type"] != shop
            ]
            return rng.choice(quiet) if quiet else None
        columns = random_columns(floor)
        if free := [column for column in columns if len(column_cells(nodes, column)) < MAX_ROWS]:
            return foot_cell(nodes, self.get_node_idx, rng.choice(free))
        kept = (SACRIFICE, GATE_NODE, self.get_node_type_int(THEME, self.NodeType.BATTLE))
        spare = [
            node for column in columns for node in column_cells(nodes, column)
            if "realContent" not in node and node["type"] not in kept
        ]
        return rng.choice(spare) if spare else None

    def read_battle_result(self, current, pending, stage_id):
        if stage_id not in DUEL_STAGES:
            return super().read_battle_result(current, pending, stage_id)
        decoded = roguelike_battle_result(self.player_data, self.request_json, stage_id)
        if decoded is None:
            return None, None
        reported, kills, _, report_id, _ = decoded
        duel = duel_result(self.player_data, self.request_json, stage_id, reported)
        if duel is None:
            logger.warning("Duel report of %s has no readable rlv2_duel_result", stage_id)
        group, result = duel or (None, None)
        # A run out of time is reported as a won battle. No duel changes the life, so a won one is perfect.
        won = reported and result == WON
        self.duel = {"stage": stage_id, "group": group if won else 0}
        prop = current["player"]["property"]
        outcome = (won, kills, prop["hp"]["current"] + prop["shield"] if won else None, report_id, None)
        return outcome, None if won else {"duel": reported and result == DRAW}

    def apply_special_battle(self, special, reward):
        """A lost duel ends nothing, and a draw still pays."""
        if "duel" not in special:
            return super().apply_special_battle(special, reward)
        if special["duel"]:
            current = self.player_data["rlv2"]["current"]
            reward.update(state=0, rewards=[
                {"index": number, "done": False, "items": [
                    {"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(offered)
                ]}
                for number, offered in enumerate(self.duel_prize(current))
            ])
        self.queue_battle_reward(reward)

    def duel_prize(self, current):
        """The reward rows of a duel besides its ingots and double ticket, each a list of item ids."""
        group = self.duel["group"]
        theme, inventory = roguelike_theme(THEME), current["inventory"]
        place = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        seed = f"{self.procedural_seed()}:duel-prize:{place}"
        rng = Random(seed)
        rows = []
        if self.takes_coins(current):
            talents = roguelike_talent_ids(self.player_data, THEME, current["game"])
            held = self.held_coins(current)
            for _ in range(economy("duel.coins")[group]):
                coins, = coin_drops(
                    current["game"]["modeGrade"], elite=True, floor=self.floor_number(),
                    talents=talents - {EXTRA_DROP_TALENT}, rng=rng, held=held,
                )
                held += [change_target(item_id) for item_id in coins]
                rows.append(coins)
        if weights := economy("duel.relic_rarity").get(group):
            relics = available_run_relics(
                theme, inventory, troop=current["troop"], grade=current["game"]["modeGrade"],
                run_progress=self.player_data.extra_save.save_obj[RUN_PROGRESS],
            )
            rows += [[item_id] for item_id, _ in draw_relics(rng, relics, 1, weights)]
        if tickets := rng.choice(economy("duel.single_tickets")[group]):
            rows += ticket_rows(
                theme, THEME, inventory, (economy("battle.ticket_weights"),) * tickets, 1, f"{seed}:single",
                coin_ticket_changes(current),
            )
        return rows

    def battle_drops(self, current, stage_id):
        # A duel pays by the enemy which was beaten, so no ordinary drop joins it.
        if stage_id in DUEL_STAGES:
            return self.duel_prize(current)
        return super().battle_drops(current, stage_id)

    def battle_terms(self, current, stage_id):
        terms = super().battle_terms(current, stage_id)
        return {**terms, "relic_rule": NO_RELIC_ROW} if stage_id in DUEL_STAGES else terms

    def guest_relics(self, stage_id, guests):
        """A guest met as the enemy of a duel gives what the duel gives."""
        return 0 if stage_id in DUEL_STAGES else super().guest_relics(stage_id, guests)

    def before_battle_reward(self, current, progress):
        super().before_battle_reward(current, progress)
        if self.duel is not None and self.duel["stage"] in LIT_STAGES.values():
            self.light_fighters(current)

    def light_fighters(self, current):
        """The operators of the squad who were put into the arena become 伺烛客."""
        journal = battle_journal(self.request_json) or {}
        deployed = {
            entry["signiture"]["charId"] for entry in journal.get("logs", ())
            if entry["op"] in DEPLOYED and entry["pos"]["col"] >= ARENA_COLUMN
        }
        chars = current["troop"]["chars"]
        for slot in journal.get("squad", ()):
            inst_id = str(slot["charInstId"])
            if inst_id not in chars or not deployed.intersection((chars[inst_id]["charId"], slot.get("tmplId"))):
                continue
            if self.light_candle(current, inst_id, "battle") is not None:
                add_relic_layers(roguelike_theme(THEME), current, "layer_battle_get_candle")
