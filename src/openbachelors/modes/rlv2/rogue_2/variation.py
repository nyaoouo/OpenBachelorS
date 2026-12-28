"""rogue_2 水月与深蓝之树: 大群的呼唤, the 回响 heard on entering a floor, which lasts until the floor is left.

Effects: variationData and PRTS 深蓝记录仪; chances: our `variation.*` rows; the ids of a floor stand in its zone's `variation`.
"""
from ....mission.missions import copy_mission_state
from ....push_message import message, push
from ....util.run_random import Random, weighted_sample
from ...run_economy import economy, floor_value
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..items import apply_run_resource, available_run_relics
from ..node_fog import FogRoute
from ..relic_draw import draw_relics
from ..relics import BATTLE_NODES
from .san_check import EXPLORATION, WATER_RULES, lamp_loss


STRIFE, ALTERATION, WITHERING, NURTURE, MANY_SELVES, OVERGROWTH, ADAPTATION = (
    f"rogue_2_variation_{number}" for number in range(2, 9)
)
KINDS = (EXPLORATION, STRIFE, ALTERATION, WITHERING, NURTURE, MANY_SELVES, OVERGROWTH, ADAPTATION)
# 探索: columns a floor gains.
LONGER = 2
# 改造: ingots for each node without a battle; run progress keeps the ingots the floor was entered with.
ALTERATION_GOLD = 3
FLOOR_GOLD = "floorGold"
# 给养: the chance of a recruit ticket after a battle, and the drop pool it comes from.
NURTURE_CHANCE = 0.3
TICKET_POOL = "pool_ro2_variation_ticket"
# id -> (battle experience, battle ingots) are multiplied by
EARNINGS = {WITHERING: (1, 2), MANY_SELVES: (1.5, 1)}


def _buff(key, /, **blackboard):
    return {"key": key, "blackboard": [
        {"key": name, "valueStr" if isinstance(value, str) else "value": value} for name, value in blackboard.items()
    ]}


def battle_buffs(variation, *, boss_node):
    """The rows a 回响 sends into a battle. PRTS: a leader counts as one at 险路恶敌 only."""
    if variation == STRIFE:
        spared = {"selector.enemy_level_type": "NORMAL|ELITE"} if boss_node else {}
        return [
            _buff("char_attribute_add", attack_speed=50),
            _buff("global_buff_normal", key="enemy_attack_speed_down", attack_speed=50, **spared),
            _buff("global_buff_normal", key="heal_scale", heal_scale=0.3),
            _buff("global_buff_normal", key="hp_recovery_per_sec[mul]", hp_recovery_per_sec=-0.7),
            _buff(
                "global_buff_normal", key="hp_recovery_per_sec_by_max_hp_ratio[mul]",
                hp_recovery_per_sec_by_max_hp_ratio=-0.7,
            ),
        ]
    if variation == NURTURE:
        return [_buff("enemy_attribute_add", magic_resistance=15)]
    if variation == MANY_SELVES:
        return [_buff("global_buff_normal", key="enemy_def_down", **{"def": 1.5})]
    if variation == OVERGROWTH:
        return [_buff("level_life_point_modify_scale", value=2)]
    return []


def _echoes(rng, kinds):
    return rng.sample(kinds, 2 if rng.random() < economy("variation.second_chance") else 1)


def draw_variations(seed, floor, lamp, kinds):
    """The 回响 of a new floor, by the lamp with which it is entered."""
    chances = economy("variation.chance")
    rng = Random(f"{seed}:variation:{floor}")
    if rng.random() >= floor_value(chances[min(top for top in chances if lamp <= top)], floor):
        return []
    return _echoes(rng, kinds)


def side_floor_variations(run, floor):
    """The 回响 of the side floor entered from this one: always some, by the wikis of Fandom and GamePress.

    LOCAL: never 探索, for whose longer floor the fixed columns have no room.
    """
    if WATER_RULES not in run.player_data.extra_save.save_obj[RUN_PROGRESS]:
        return []
    kinds = [kind for kind in KINDS if kind != EXPLORATION]
    return _echoes(Random(f"{run.procedural_seed()}:side-variation:{floor}"), kinds)


def draw_ticket(rng):
    """A recruit ticket of 给养, by the weights of the tickets after a battle."""
    return f"rogue_2_recruit_ticket_{weighted_sample(rng, economy('battle.ticket_weights'))[0]}"


def current_variations(current):
    """The 回响 of the floor under the cursor."""
    zones, zone = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
    return zones[zone]["variation"].copy() if zone in zones else []


class VariationRoute(FogRoute):
    """What the 回响 of a floor do."""

    def floor_variations(self, current, floor):
        if WATER_RULES not in self.player_data.extra_save.save_obj[RUN_PROGRESS]:
            return []
        # A floor of fixed columns has no room for more of them.
        kinds = [kind for kind in KINDS if kind != EXPLORATION or self.draws_kinds(floor)]
        return draw_variations(self.procedural_seed(), floor, current["module"]["san"]["sanity"], kinds)

    def new_floor_has(self, floor, variation):
        """While a floor is being built: whether it will have this 回响."""
        return variation in self.floor_variations(self.player_data["rlv2"]["current"], floor)

    def column_weights(self, floor):
        columns = super().column_weights(floor)
        return [*columns, *columns[-1:] * LONGER] if self.new_floor_has(floor, EXPLORATION) else columns

    def floor_in_fog(self, floor):
        return self.new_floor_has(floor, ADAPTATION)

    def floor_built(self, current, zone, index, floor, seed):
        super().floor_built(current, zone, index, floor, seed)
        # The first floor is not entered from another one.
        if floor == 1:
            self.begin_floor(current, zone["variation"])

    def end_floor(self, current):
        """A floor is left: 改造 takes back what was gained on it."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if FLOOR_GOLD in progress:
            prop = current["player"]["property"]
            prop["gold"] = min(prop["gold"], progress.pop(FLOOR_GOLD))

    def floor_entered(self, current):
        self.end_floor(current)
        super().floor_entered(current)

    def leave_node(self, *, advance_floor=False):
        current = self.player_data["rlv2"]["current"]
        left = current["player"]["cursor"]["zone"]
        super().leave_node(advance_floor=advance_floor)
        # What the way into the floor pays, such as a returning scout, is not gained on it.
        if self.procedural_seed() is not None and current["player"]["cursor"]["zone"] != left:
            self.begin_floor(current, current_variations(current))

    def begin_floor(self, current, variations):
        if ALTERATION in variations:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            progress[FLOOR_GOLD] = current["player"]["property"]["gold"]

    def replay_player_pending(self, player, position):
        super().replay_player_pending(player, position)
        if position is not None and current_variations(self.player_data["rlv2"]["current"]):
            # The lost reply also paid for the step.
            self.replay_delta["rlv2"]["current"]["player"]["property"] = copy_mission_state(player["property"])

    def pay_relic_node_rewards(self, theme, current, node_type):
        super().pay_relic_node_rewards(theme, current, node_type)
        const, variations = theme["gameConst"], current_variations(current)
        battle = node_type in BATTLE_NODES.values()
        if ALTERATION in variations and not battle:
            self.pay_relic_items(current, [(const["goldItemId"], ALTERATION_GOLD)])
        if WITHERING in variations and battle and current["player"]["property"]["hp"]["current"] > 1:
            self.pay_node_cost(current, {"id": const["hpItemId"], "type": "HP", "count": 1})
        if ADAPTATION in variations and node_type == "WISH":
            self.pay_first_wish(theme, current)

    def pay_first_wish(self, theme, current):
        """适应: a relic on entering the first 得偿所愿 of the floor."""
        zone = current["player"]["cursor"]["zone"]
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS]["facts"]
        if sum(
            fact["kind"] == "node_enter" and fact["nodeType"] == "WISH" and fact["zoneIndex"] == zone for fact in facts
        ) != 1:
            return
        pool = available_run_relics(
            theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
        )
        rng = Random(f"{self.procedural_seed()}:variation-relic:{zone}")
        picked = [item_id for item_id, _ in draw_relics(rng, pool, 1, economy("free.relic_rarity"))]
        for item_id in picked:
            self.add_run_relic(item_id)
            record_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="relic")
        if picked:
            push(self.response, message("rlv2GotRandRelic", {"idList": picked}))

    def can_pay(self, current, cost):
        if cost["type"] == "SAN_POINT":
            cost = {**cost, "count": lamp_loss(current, cost["count"])}
        return super().can_pay(current, cost)

    def variation_terms(self, current, terms):
        """The terms of the pay of a won battle, with what the 回响 of the floor raise."""
        if not (raised := [EARNINGS[kind] for kind in current_variations(current) if kind in EARNINGS]):
            return terms
        prepare = terms.get("prepare_earn")

        def prepare_earn(*place):
            adjust = prepare(*place) if prepare is not None else None

            def earn(experience, gold):
                if adjust is not None:
                    experience, gold = adjust(experience, gold)
                for more_experience, more_gold in raised:
                    experience, gold = int(experience * more_experience + 0.5), gold * more_gold
                return experience, gold

            return earn

        return {**terms, "prepare_earn": prepare_earn}

    def extra_drop_rows(self, current):
        rows = super().extra_drop_rows(current)
        if NURTURE not in current_variations(current):
            return rows
        ticket = {"id": {"valueStr": TICKET_POOL}, "count": {"value": 1}, "rate": {"value": NURTURE_CHANCE}}
        return [*rows, ticket]

    def pay_squad_battle(self, current, progress, earn):
        super().pay_squad_battle(current, progress, earn)
        if OVERGROWTH in current_variations(current):
            apply_run_resource(current["player"]["property"], "HPMAX", 1)
            earn["maxHpUp"] += 1

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        current = self.player_data["rlv2"]["current"]
        if not self.player_data.is_opening or not (variations := current_variations(current)):
            return buffs
        boss_node = self.node_type_name(self.get_current_node()) == "BATTLE_BOSS"
        return buffs + [buff for kind in variations for buff in battle_buffs(kind, boss_node=boss_node)]
