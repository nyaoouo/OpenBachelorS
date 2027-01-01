"""The run of an act12d6 game."""
from random import Random

from ..battle_pay import PROFESSIONS
from ..event_battle import WaitingBattleRoute
from ..game import roguelike_theme
from ..items import available_run_relics
from ..node_scenes import NodeSceneRoute
from ..run import Rlv2BasicManager
from .endings import EndingRoute
from .incidents import EventRoute
from .out_buffs import Preparation
from .relics import GOOD_GUY, StageChange

CURSES = tuple(f"act12d6_relic_{number}" for number in range(179, 183))


def hide_bank(player_data):
    """前瞻性投资系统 came with the later themes."""
    bank = player_data["rlv2"]["outer"]["act12d6"]["bank"]
    if bank["show"]:
        bank["show"] = False


class Rlv2Act12D6Manager(
    Preparation, StageChange, WaitingBattleRoute, EndingRoute, EventRoute, NodeSceneRoute, Rlv2BasicManager,
):
    life_capped = False

    def draw(self, purpose):
        return Random(f"{self.procedural_seed()}:act12d6:{purpose}")

    def initial_tickets(self, current, group, progress):
        """PRTS: two ordinary tickets and an advanced one, drawn at the start."""
        first, second, advanced = self.draw("start-tickets").sample(PROFESSIONS, 3)
        return tuple(f"act12d6_recruit_ticket_{kind}" for kind in (first, second, f"{advanced}_sp"))

    def squad_chosen(self, current):
        game = current["game"]
        if game["mode"] == "EASY":
            self.add_run_relic(GOOD_GUY)
        elif game["modeGrade"]:
            rng, theme = self.draw("curse"), roguelike_theme(self.theme_id)
            # PRTS: the trifle is a NORMAL relic which the account has unlocked.
            pool = available_run_relics(theme, current["inventory"])
            trifles = [item_id for item_id, rarity in pool if rarity == "NORMAL"]
            self.add_run_relic(rng.choice(CURSES))
            self.add_run_relic(rng.choice(trifles))

    def shelf_tools(self, current, theme, progress, floor):
        """The event has no 支援道具."""
        return []
