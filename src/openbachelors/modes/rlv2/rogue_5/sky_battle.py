"""rogue_5 岁的界园志异, module SKY: 祸乱."""
import re
from collections import Counter
from random import Random

from ....util.helper import decode_battle_replay, encode_battle_replay
from ...run_economy import economy
from ..battle_pay import ELITE
from ..battle_report import report_stats
from ..chests import beaten_guests
from ..game import roguelike_pending, roguelike_theme
from ..relic_draw import draw_relics
from .copper import DIVINATION_KIT
from .relics import SKY_CANDLE
from .sky import candles, in_sky, module_zone, sky_kind, spend_candles
from .sky_nodes import SkyNode


# Numbers of the ro5_sv_* stages of each kind in 是非境; 今昔境 draws any `_dlc1` one (topic table, PRTS).
BATTLE_STAGES = frozenset((2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 15))
HARD_STAGES = frozenset((1, 10, 11, 12))
_STAGE = re.compile(r"ro5_sv_(\d+)(?:_[bc])?(_dlc1)?")
# The enemies the client counts, from the level files of 2.8.01: SPAWN actions which survive the draw of random groups,
# without hidden groups and what is marked notCountInTotal. The draw varies 3_b (24 or 26) and 11 (8 to 18): averages.
ENEMIES = {f"ro5_sv_{stage}": count for stage, count in (
    ("1", 1), ("1_b", 4), ("2", 14), ("2_b", 13), ("2_c", 8), ("3", 16), ("3_b", 25), ("4", 9), ("5", 4),
    ("5_b", 10), ("6", 6), ("6_b", 35), ("7", 5), ("7_b", 4), ("8", 10), ("8_b", 4), ("9", 5), ("9_b", 14),
    ("9_c", 5), ("10", 4), ("10_b", 8), ("11", 11), ("12", 8), ("13", 28), ("14", 19), ("15", 26),
    ("1_dlc1", 3), ("1_b_dlc1", 4), ("3_dlc1", 29), ("3_b_dlc1", 25), ("4_dlc1", 9), ("5_dlc1", 10),
    ("5_b_dlc1", 12), ("6_dlc1", 8), ("6_b_dlc1", 34), ("7_dlc1", 5), ("7_b_dlc1", 4), ("8_dlc1", 10),
    ("8_b_dlc1", 5), ("9_dlc1", 6), ("10_dlc1", 3), ("10_b_dlc1", 8),
)}
LOSS_COST = 1  # candles of a lost battle: spzone_battle_fail_cost_ap of the run's start buffs


def stage_drawn(numbers):
    """The `drawn` of a battle kind: one form of a base number which the map does not use yet."""
    def drawn(rng, zone_id, grade, taken):
        past = zone_id == "zone_sky_2"
        forms = {}
        for stage_id in sorted(stage_id for stage_id, _ in roguelike_theme("rogue_5")["stages"]):
            found = _STAGE.fullmatch(stage_id)
            if found and bool(found[2]) == past and (past or int(found[1]) in numbers):
                if f"sv_{found[1]}" not in taken:
                    forms.setdefault(int(found[1]), []).append(stage_id)
        number = rng.choice(sorted(forms))
        taken.add(f"sv_{number}")
        return {}, {"stage": rng.choice(forms[number])}
    return drawn


def fight(route, current, node_id, record):
    route.start_battle_pending(bound_stage_id=record["stage"])


NODES = (
    SkyNode(id="BATTLE", type=2, opened=fight, drawn=stage_drawn(BATTLE_STAGES)),
    SkyNode(id="BATTLE_HARD", type=512, opened=fight, drawn=stage_drawn(HARD_STAGES)),
)


def summed_kills(snapshot):
    """{(wave, fragment, action): killed}: the client adds its rows to those it was given and never sums them."""
    killed = Counter()
    for *action, count in decode_battle_replay(snapshot)["actionKill"]:
        killed[tuple(action)] += count
    return killed


class SkyBattleRoute:
    """祸乱 on a run of rogue_5: a lost one takes a candle, never life, and keeps the enemies which fell."""

    def battle_node(self, current):
        """The module.sky node the run fights on, and its saved record."""
        node_id = self.get_current_node()["index"]
        zone = str(current["player"]["cursor"]["zone"])
        return module_zone(current)["nodes"][node_id], self.sky_progress()["nodes"][zone][node_id]

    def start_battle_pending(self, *, bound_stage_id=None):
        super().start_battle_pending(bound_stage_id=bound_stage_id)
        current = self.player_data["rlv2"]["current"]
        if bound_stage_id is None or not in_sky(current):
            return
        events = current["player"]["pending"].copy()
        _, record = self.battle_node(current)
        battle = events[0]["content"]["battle"]
        # The seed draws the enemies, and the kills of the snapshot name them by their place in that draw.
        battle.update(
            battleFailDisplay="FAIL_R5_SKY", battleSnapshot=record.get("snapshot", ""),
            seed=record.setdefault("seed", battle["seed"]),
        )
        current["player"]["pending"] = events

    def read_battle_result(self, current, pending, stage_id):
        result, special = super().read_battle_result(current, pending, stage_id)
        if result is None or not in_sky(current):
            return result, special
        won, kills, _, report_id, observation = result
        # The levels have one life point of their own: the life of the run is not at stake.
        prop = current["player"]["property"]
        life = prop["hp"]["current"] + prop["shield"] if won else None
        return (won, kills, life, report_id, observation), None if won else {"stageId": stage_id}

    def battle_facts(self, current, progress, stage_id, **result):
        facts = super().battle_facts(current, progress, stage_id, **result)
        if in_sky(current):
            facts["nodeType"] = sky_kind(self.battle_node(current)[0]).id
        return facts

    def apply_special_battle(self, special, reward):
        """A battle of the zone was lost."""
        current = self.player_data["rlv2"]["current"]
        if snapshot := (self.request_json.get("rlv2Data") or {}).get("battleSnapshot"):
            node, record = self.battle_node(current)
            killed, total = summed_kills(snapshot), ENEMIES[special["stageId"]]
            rows = [[*action, count] for action, count in killed.items()]
            record["snapshot"] = encode_battle_replay({"actionKill": rows})
            node["battleProgress"] = [min(killed.total(), total - 1), total]
            # A guest which fell does not come again at the next try, so his relic waits for the win.
            stats = report_stats(self.player_data, self.request_json, special["stageId"], False)
            if fallen := beaten_guests(roguelike_theme("rogue_5"), stats):
                record["guests"] = record.get("guests", 0) + fallen
        if cost := min(LOSS_COST, candles(current)):
            spend_candles(current, cost)
            self.record_item("item_spend", SKY_CANDLE, cost, "yan_sky")
        self.queue_battle_reward(reward)

    def guest_relics(self, stage_id, guests):
        current = self.player_data["rlv2"]["current"]
        if in_sky(current):
            guests += self.battle_node(current)[1].get("guests", 0)
        return super().guest_relics(stage_id, guests)

    def battle_drops(self, current, stage_id):
        drops = super().battle_drops(current, stage_id)
        return ((DIVINATION_KIT,), *drops) if in_sky(current) else drops

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        """The second 票券 of a won battle, at times a relic which the page does not offer yet."""
        if not in_sky(current):
            return super().accepted_battle_route_reward(current, stage_id, result, reward)
        self.battle_node(current)[0]["battleProgress"] = []
        cursor = current["player"]["cursor"]
        rng = Random(f"{self.procedural_seed()}:sky-battle:{cursor['zone']}:{self.get_current_node()['index']}")
        if rng.random() >= economy("sky.battle_relic_chance"):
            return DIVINATION_KIT
        shown = {item["id"] for group in reward["rewards"] for item in group["items"]}
        pool = [relic for relic in self.sky_relics(current) if relic[0] not in shown]
        drawn = draw_relics(rng, pool, weights=economy("battle.relic_rarity")[ELITE])
        return drawn[0][0] if drawn else DIVINATION_KIT

    def rlv2_finishBattleReward(self):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().rlv2_finishBattleReward()
        # No battle of the zone ends a run, whatever the ending routes wait for.
        if (page := roguelike_pending(current, "BATTLE_REWARD")) is None:
            return None
        won = page["content"]["battleReward"]["state"] == 0
        current["player"]["state"] = "WAIT_MOVE"
        current["player"]["pending"] = []
        return self.end_sky_node(current, passed=won)
