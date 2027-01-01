"""rogue_1 傀影与猩红孤钻: relics of its own, its curses, and what a run is given by its grade."""
from random import Random

from ...run_economy import economy
from ..effects import Relic, RelicEffect
from ..game import roguelike_theme, record_roguelike_fact
from ..items import available_run_relics
from ..relic_draw import draw_relics
from ..relics import BATTLE_NODES, add_relic_layers, relic_fields, relic_layers, set_relic_layers
from .scene import DANCE, FIRST_ACT, STAND_IN


EASY_RELIC = "rogue_1_relic_a01"
SHADOW = "rogue_1_relic_m12"
# 剧目需求 hands out one of these.
FEATHERS = ("rogue_1_relic_m01", "rogue_1_relic_m02")
MANUSCRIPTS = tuple(f"rogue_1_relic_c{number}" for number in range(13, 17))
CURSES = tuple(f"rogue_1_relic_c{number:02d}" for number in range(1, 7))
REFORGED = tuple(f"rogue_1_relic_c{number:02d}" for number in range(7, 13))
# NORMAL grade -> the curse a run starts with beside one good relic; only the highest met grade counts.
START_CURSES = ((13, REFORGED), (4, CURSES), (3, MANUSCRIPTS))
# pool id of a `zone_into_reward` difficulty row -> the curses it draws from
FLOOR_CURSES = {"pool_hard_script": MANUSCRIPTS, "pool_hard_mode": CURSES}
BOSS_GIFT_POOL = "pool_boss_gift"
ELITE_LAYERS = "layer_zone_in_up_elite_down"
LAYERED = (ELITE_LAYERS, "layer_node_in")


# Relics which only the start, an event or an ending route hands out.
RELICS = tuple(
    Relic(id=item_id, handed_out=True) for item_id in (EASY_RELIC, SHADOW, *FEATHERS, DANCE, FIRST_ACT, STAND_IN)
)

# No relic drops for these: only the curses which this theme's run serves carry them.
EFFECTS = tuple(RelicEffect(id=key, pooled=False) for key in ("node_into_cost", "node_extra_exp", ELITE_LAYERS))


def relic_candidates(theme_id, current, *, rarity=None, troop=None):
    """The ordinary relic pool as (id, rarity) pairs; a relic which gives tickets only with a troop."""
    theme = roguelike_theme(theme_id)
    pool = available_run_relics(theme, current["inventory"], troop=troop, grade=current["game"]["modeGrade"])
    return [relic for relic in pool if rarity in (None, relic[1])]


class CurseRoute:
    """The start and floor gifts of the grades, and what the server does for the curses."""

    def give_relic(self, item_id):
        """Hand the run a relic outside a reward screen."""
        self.add_run_relic(item_id)
        record_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="relic")

    def gift_rng(self, place):
        return Random(f"{self.procedural_seed()}:grade-gift:{place}")

    def gain_gift(self, pool, place):
        self.give_relic(self.gift_rng(place).choice(pool))

    def enter_map(self, current, progress):
        super().enter_map(current, progress)
        game = current["game"]
        if game["mode"] == "EASY":
            self.give_relic(EASY_RELIC)
        elif game["mode"] == "NORMAL":
            curses = next((pool for grade, pool in START_CURSES if game["modeGrade"] >= grade), None)
            if curses is not None:
                self.gain_gift(curses, "start:curse")
                pool = relic_candidates(self.theme_id, current)
                [(item_id, _)] = draw_relics(self.gift_rng("start:relic"), pool, weights=economy("free.relic_rarity"))
                self.give_relic(item_id)

    def floor_entered(self, current):
        super().floor_entered(current)
        self.shift_curse_layer(current, "up_layer", 1)
        game = current["game"]
        if game["mode"] != "NORMAL":
            return
        with self.shown_on_arrival(current):
            self.gain_floor_gifts(current, game["modeGrade"])

    def gain_floor_gifts(self, current, grade):
        """The `zone_into_reward` rows of the difficulty."""
        zone = current["player"]["cursor"]["zone"]
        zone_id = current["map"]["zones"][str(zone)]["id"]
        for number, buff in enumerate(self.get_difficulty_buff_lst(grade)):
            fields = {row["key"]: row for row in buff["blackboard"]}
            if buff["key"] != "zone_into_reward" or fields["zone"]["valueStr"] != zone_id:
                continue
            pool_id = fields["id"]["valueStr"]
            if pool_id in FLOOR_CURSES:
                self.gain_gift(FLOOR_CURSES[pool_id], f"{zone_id}:{number}")
            elif pool_id == BOSS_GIFT_POOL and (pool := relic_candidates(self.theme_id, current, rarity="SUPER_RARE")):
                self.gain_gift([item_id for item_id, _ in pool], f"{zone_id}:{number}")

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        theme = roguelike_theme(self.theme_id)
        if self.player_data.is_opening and item_id in theme["relics"]:
            for _, buff in theme["relics"][item_id]["buffs"]:
                if buff["key"] in LAYERED:
                    init = next(row["value"] for _, row in buff["blackboard"] if row["key"] == "init")
                    self.player_data["rlv2"]["current"]["inventory"]["relic"][slot]["layer"] = int(init)
        return slot

    def shift_curse_layer(self, current, step, sign):
        theme = roguelike_theme(self.theme_id)
        held = next(relic_layers(theme, current["inventory"], ELITE_LAYERS), None)
        if held is not None:
            layer = held[0]
            set_relic_layers(
                theme, current, ELITE_LAYERS, lambda fields: max(0, layer + sign * int(fields[step]["value"])),
            )

    def count_relic_battle(self, current, battle_type, *, won, perfect):
        super().count_relic_battle(current, battle_type, won=won, perfect=perfect)
        if won and battle_type == "cntBattleElite":
            self.shift_curse_layer(current, "down_layer", -1)

    def pay_relic_node_rewards(self, theme, current, node_type):
        super().pay_relic_node_rewards(theme, current, node_type)
        tag = "BAT" if node_type in BATTLE_NODES.values() else "NOBAT"
        for fields in list(relic_fields(theme, current["inventory"], "node_into_cost")):
            item_id = fields["id"]["valueStr"]
            kind = theme["items"][item_id]["type"]
            # Entering a node never takes the last life.
            if tag in fields["node"]["valueStr"].split(",") and not (
                kind == "HP" and current["player"]["property"]["hp"]["current"] <= 1
            ):
                self.pay_node_cost(current, {"id": item_id, "type": kind, "count": int(fields["count"]["value"])})
        if node_type == "ENTERTAINMENT":
            add_relic_layers(theme, current, "layer_node_in")

    def curse_experience(self, current, stage_id, experience):
        """The experience of a won battle after the curses which raise it on 险路恶敌."""
        theme = roguelike_theme(self.theme_id)
        if theme["stages"][stage_id]["isBoss"]:
            for fields in relic_fields(theme, current["inventory"], "node_extra_exp"):
                if "BATTLE_BOSS" in fields["node"]["valueStr"].split(","):
                    experience = int(experience * (1 + fields["ratio"]["value"]) + 1e-4)
        return experience
