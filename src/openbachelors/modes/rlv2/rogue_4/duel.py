"""rogue_4 萨卡兹的无终奇语: 狭路相逢, its stories, its battles and what they pay."""
import logging
import re
from random import Random

from ....util.run_random import weighted_sample
from ...run_economy import economy, floor_value
from ..battle_report import duel_result
from ..event_battle import node_battle
from ..game import roguelike_battle_result, roguelike_theme
from ..incident import LEAVE
from ..items import available_run_relics
from ..nodes import NODE_KINDS, DrawnNodes, node_scene, normal_run, register_node_content
from ..relic_draw import draw_relics
from ..route import STORY, has_route_relic
from .ending_4 import DUEL_STAGE, IDEA, LOTUS, LOTUS_GROUP, PETAL, petal_open
from .nodes import thought_pool


logger = logging.getLogger(__name__)

THEME = "rogue_4"
DUEL = NODE_KINDS["DUEL"]
SCENE = re.compile(r"scene_ro4_sala([123])_(enter|[123])")
STAGES = {"1": "ro4_duel_1", "2": "ro4_duel_2", "3": "ro4_duel_3"}
DUEL_STAGES = frozenset((*STAGES.values(), DUEL_STAGE))
PETAL_COST = 2
# The results of battle_report.duel_result.
DRAW, WON = 2, 3
NO_RELIC_ROW = (0, {}, 0)


class DuelNodes(DrawnNodes):
    """DUEL content: one of three stories, whose battle is fought against one of three enemies."""

    kind = "DUEL"
    bucket = "duelNodes"

    def content(self, route):
        return STAGES if route.theme_id == THEME and normal_run(route) else None

    def place(self, route, zone, floor):
        return []

    def owns(self, route, scene_id):
        return self.content(route) is not None and SCENE.fullmatch(scene_id) is not None

    def enter_scene(self, route, rng):
        return None if self.content(route) is None else weighted_sample(rng, economy("duel.scene_weights"))[0]

    def scene(self, route, scene_id, record):
        story, part = SCENE.fullmatch(scene_id).groups()
        first, decline, fight, petal, boat = (f"choice_ro4_sala{story}_{number}" for number in range(1, 6))
        choices = {"enter": (first, decline), "1": (fight,), "2": (LEAVE,), "3": (boat, LEAVE)}[part]
        if part == "enter" and self.takes_petal(route):
            choices = (first, petal, decline)
        return node_scene(THEME, scene_id, choices, costs={petal: [(IDEA, PETAL_COST)]})

    def takes_petal(self, route):
        return (
            petal_open(route.current_lotus_route())
            and has_route_relic(route.player_data["rlv2"]["current"], PETAL)
        )

    def rewards(self, route, scene_id, choice_id, record):
        return []

    def costs(self, route, scene_id, choice_id, record):
        return [(IDEA, PETAL_COST)] if choice_id.endswith("_4") else []

    def chosen(self, route, record, scene_id, choice_id):
        story, number = SCENE.fullmatch(scene_id)[1], choice_id.rpartition("_")[2]
        if number == "3":
            return node_battle(STAGES[story])
        if number in ("4", "5"):
            phase = "paid" if number == "4" else "duel"
            route.save_lotus_route({"phase": phase, "nodeId": route.get_current_node()["index"]})
        return node_battle(DUEL_STAGE) if number == "5" else None


DUEL_NODES = DuelNodes()
register_node_content("DUEL", DUEL_NODES)


class DuelMixin:
    """What a rogue_4 run does for 狭路相逢."""

    pathless_types = frozenset({STORY, DUEL})
    # the duel whose report is being read: {"group", "draw", "petal"}; group is 0 unless it was won
    duel = None

    def column_weights(self, floor):
        fixed = floor_value(economy("duel.columns"), floor)
        return [
            {"duel": 1} if column in fixed else weights
            for column, weights in enumerate(super().column_weights(floor), 1)
        ]

    def read_battle_result(self, current, pending, stage_id):
        if stage_id not in DUEL_STAGES:
            return super().read_battle_result(current, pending, stage_id)
        decoded = roguelike_battle_result(self.player_data, self.request_json, stage_id)
        petal = stage_id == DUEL_STAGE
        if decoded is None or petal and not self.on_petal_duel(current):
            return None, None
        reported, kills, _, report_id, _ = decoded
        duel = duel_result(self.player_data, self.request_json, stage_id, reported)
        if duel is None:
            logger.warning("Duel report of %s has no readable rlv2_duel_result", stage_id)
        group, result = duel or (None, None)
        # A run out of time is reported as a won battle. No duel changes the life, so a won one is perfect.
        won = reported and result == WON
        self.duel = {"group": group if won else 0, "draw": reported and result == DRAW, "petal": petal}
        prop = current["player"]["property"]
        outcome = (won, kills, prop["hp"]["current"] + prop["shield"] if won else None, report_id, None)
        return outcome, None if won else self.duel

    def on_petal_duel(self, current):
        route = self.current_lotus_route()
        return bool(
            route and route["phase"] == "duel" and route["nodeId"] == self.get_current_node()["index"]
            and has_route_relic(current, PETAL)
        )

    def settle_petal_duel(self):
        if self.duel["petal"]:
            phase = "duel_reward" if self.duel["group"] == LOTUS_GROUP else "duel_done"
            self.save_lotus_route({"phase": phase, "nodeId": self.get_current_node()["index"]})

    def before_battle_reward(self, current, progress):
        super().before_battle_reward(current, progress)
        if self.duel is not None:
            self.settle_petal_duel()

    def apply_special_battle(self, duel, reward):
        """A lost duel ends nothing, and a draw still pays."""
        current = self.player_data["rlv2"]["current"]
        self.settle_petal_duel()
        self.settle_battle_inspiration(current, reward, False)
        if duel["draw"]:
            reward.update(state=0, rewards=[
                {"index": number, "done": False, "items": [{"sub": 0, "id": item_id, "count": 1}]}
                for number, (item_id,) in enumerate(self.duel_prize(current))
            ])
        self.queue_battle_reward(reward)

    def duel_prize(self, current):
        """The reward rows of a duel besides its ingots and ticket, each a list of item ids."""
        group, petal = self.duel["group"], self.duel["petal"]
        amounts = economy("duel.petal_thoughts") if petal else economy("duel.thoughts")
        place = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        rng = Random(f"{self.procedural_seed()}:duel-prize:{place}")
        pool = thought_pool(("WISH", "INSPIRATION"))
        rows = [[rng.choice(pool)] for _ in range(amounts[group])]
        if petal and group == LOTUS_GROUP:
            return [*rows, [LOTUS]]
        if weights := economy("duel.relic_rarity").get(group):
            relics = available_run_relics(
                roguelike_theme(self.theme_id), current["inventory"], troop=current["troop"],
                grade=current["game"]["modeGrade"],
            )
            rows += [[item_id] for item_id, _ in draw_relics(rng, relics, 1, weights)]
        return rows

    def battle_drops(self, current, stage_id):
        drops = tuple(super().battle_drops(current, stage_id))
        return (*self.duel_prize(current), *drops) if stage_id in DUEL_STAGES else drops

    def battle_terms(self, current, stage_id):
        terms = super().battle_terms(current, stage_id)
        return {**terms, "relic_rule": NO_RELIC_ROW} if stage_id in DUEL_STAGES else terms

    def guest_relics(self, stage_id, guests):
        """A guest met as the enemy of a duel gives what the duel gives."""
        return 0 if stage_id in DUEL_STAGES else super().guest_relics(stage_id, guests)

    def get_stage_floor(self, stage_id):
        """A duel stands on several floors: its enemies have grown as on the floor it is met on."""
        if stage_id in DUEL_STAGES:
            return self.logical_floor(self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        return super().get_stage_floor(stage_id)
