"""rogue_1 傀影与猩红孤钻: 幻觉 and 融合, the ones which change battles and resources.

Numbers from PRTS 猩红珍藏, chances ours (`variation.*` rows); the ids of a floor are its zone's `variation`.
Not drawn: the map kinds 1, 2, 3, 13 and their fusions, 4 孤独 (needs hope prices by floor) and 11 痴愚.
"""
from random import Random

from ...run_economy import economy, floor_value
from ..game import RUN_PROGRESS, roguelike_theme
from ..items import apply_run_resource
from ..month_team import MONTH_TEAM
from .buffs import ALL_ENEMIES, NON_LEADERS, PROFESSIONS, battle_buffs, global_row


def _variation(number):
    return f"variation_{number}"


PARANOID, SENSITIVE, IMAGINED, SURVIVAL, CAUTIOUS = (_variation(number) for number in (5, 6, 7, 8, 9))
ANXIOUS, DEJECTED, UNNERVED, SHELTERED, ANGST = (_variation(number) for number in (10, 12, 14, 16, 18))
# id -> (lowest grade, floors without it)
KINDS = {
    PARANOID: (1, (6,)), SENSITIVE: (1, ()), IMAGINED: (1, ()), SURVIVAL: (1, (6,)), CAUTIOUS: (1, ()),
    ANXIOUS: (8, ()), DEJECTED: (8, ()),
}
FUSIONS = {
    frozenset({CAUTIOUS, SENSITIVE}): UNNERVED,
    frozenset({CAUTIOUS, IMAGINED}): SHELTERED,
    frozenset({PARANOID, SENSITIVE}): ANGST,
}
FUSION_GRADE = 11
# Deeper floors count as floor VI.
LAST_FLOOR = 6
# The grades from which a second one can come, and from which it comes more often.
SECOND_GRADE, LATE_GRADE = 2, 8
# The modes which count as another grade than their own; an investigation has the surroundings of grade 2 (PRTS).
MODE_GRADES = {MONTH_TEAM: 2, "CHALLENGE": 2, "EASY": 0}
FLOOR_GOLD = "floorGold"

# id -> the buffs it sends into every battle of the floor
BUFFS = {
    SENSITIVE: (("level_life_point_modify_scale", {"value": 2.0}),),
    IMAGINED: (
        global_row("enemy_atk_down", atk=1.1), global_row("enemy_def_down", **{"def": 1.1}),
        global_row("enemy_max_hp_down", max_hp=1.1),
    ),
    SURVIVAL: (
        ("char_attribute_mul", {"atk": 0.5}), ("char_attribute_add", {"attack_speed": 50.0}),
        global_row("rogue_1_encore_damage_pure", value=50.0, interval=1.0, **PROFESSIONS),
        global_row("rogue_1_encore_damage_pure", value=100.0, interval=1.0, **ALL_ENEMIES),
    ),
    CAUTIOUS: (("level_char_limit_add", {"value": -1.0}),),
    ANXIOUS: (("level_life_point_add", {"value": 5.0}), global_row("enemy_move_speed_down", move_speed=2.0)),
    DEJECTED: (
        ("char_skill_cost_mul", {"scale": 0.3, **PROFESSIONS}),
        ("global_buff_stack", {"key": "modify_sp[born]", "sp": 15.0, **PROFESSIONS}),
        global_row("rogue_4_modify_sp_recover[final_scale]", sp_recovery_per_sec=-0.8, **PROFESSIONS),
    ),
    UNNERVED: (global_row(
        "rogue_1_encore_atk_up_by_time", atk=0.01, interval=1.0, max_stack_cnt=50.0, **ALL_ENEMIES,
    ),),
    SHELTERED: (("char_attribute_mul", {"respawn_time": 1.0, "max_hp": 1.0, "def": 1.0}),),
}
# id -> rows for every enemy but the leaders of 险路恶敌; elsewhere a leader counts as an ordinary enemy.
SPARING = {
    SURVIVAL: (global_row("enemy_atk_down", atk=1.5), global_row("enemy_attack_speed_down", attack_speed=50.0)),
}


def variation_buffs(variation, *, boss_stage):
    """The battle buffs of one 幻觉 of the floor."""
    spared = NON_LEADERS if boss_stage else {}
    rows = [(key, {**blackboard, **spared}) for key, blackboard in SPARING.get(variation, ())]
    return battle_buffs([*BUFFS.get(variation, ()), *rows])


def draw_variations(seed, grade, floor):
    floor = min(floor, LAST_FLOOR)
    rng = Random(f"{seed}:variation:{floor}")
    if grade < 1 or rng.random() >= floor_value(economy("variation.first_chance"), floor):
        return []
    pool = [key for key, (minimum, closed) in KINDS.items() if grade >= minimum and floor not in closed]
    drawn = [rng.choice(pool)]
    early, late = economy("variation.second_chance")
    second = late if grade >= LATE_GRADE else early
    if grade >= SECOND_GRADE and rng.random() < second:
        drawn.append(rng.choice([key for key in pool if key not in drawn]))
        fused = FUSIONS.get(frozenset(drawn))
        if fused is not None and grade >= FUSION_GRADE:
            drawn.append(fused)
    return drawn


class VariationRoute:
    """What the 幻觉 of the floor under the cursor does."""

    def floor_variations(self, current, floor):
        game = current["game"]
        grade = MODE_GRADES[game["mode"]] if game["mode"] in MODE_GRADES else game["modeGrade"]
        return draw_variations(self.procedural_seed(), grade, floor)

    def zone_variations(self, current, zone_index):
        zones = current["map"]["zones"]
        key = str(zone_index)
        return zones[key]["variation"].copy() if key in zones else []

    def current_variations(self, current):
        return self.zone_variations(current, current["player"]["cursor"]["zone"])

    def floor_built(self, current, zone, index, floor, seed):
        super().floor_built(current, zone, index, floor, seed)
        # The first floor is not entered through floor_entered.
        if floor == 1:
            self.begin_floor_state(current, zone["variation"])

    def floor_entered(self, current):
        zone = current["player"]["cursor"]["zone"]
        self.end_floor_state(current, self.zone_variations(current, zone - 1))
        super().floor_entered(current)
        self.begin_floor_state(current, self.zone_variations(current, zone))

    def begin_floor_state(self, current, variations):
        prop = current["player"]["property"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if PARANOID in variations:
            progress[FLOOR_GOLD] = prop["gold"]
        else:
            progress.pop(FLOOR_GOLD, None)
        if CAUTIOUS in variations:
            prop["capacity"] += 1

    def end_floor_state(self, current, variations):
        prop = current["player"]["property"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if PARANOID in variations and FLOOR_GOLD in progress:
            prop["gold"] = min(prop["gold"], progress[FLOOR_GOLD])
        if CAUTIOUS in variations:
            prop["capacity"] = max(0, prop["capacity"] - 1)

    def floor_gain(self, current, kind, count):
        """`count` of a resource change outside battle as the floor's 幻觉 leave it."""
        variations = self.current_variations(current)
        if kind == "HP" and SENSITIVE in variations:
            return count * 2
        if kind == "GOLD" and count > 0 and ANGST in variations:
            return count * 2
        return count

    def pay_relic_node_rewards(self, theme, current, node_type):
        super().pay_relic_node_rewards(theme, current, node_type)
        if PARANOID in self.current_variations(current):
            self.pay_relic_items(current, [(theme["gameConst"]["goldItemId"], 1)])

    def credit_node_reward(self, current, reward, source):
        reward["count"] = self.floor_gain(current, reward["type"], reward["count"])
        super().credit_node_reward(current, reward, source)

    def pay_node_cost(self, current, cost):
        if cost["type"] == "HP":
            cost = {**cost, "count": self.floor_gain(current, "HP", cost["count"])}
        super().pay_node_cost(current, cost)

    def grant_story_reward(self, current, prop, reward):
        reward["count"] = self.floor_gain(current, reward["type"], reward["count"])
        super().grant_story_reward(current, prop, reward)

    def pay_story_cost(self, current, prop, cost):
        if cost["type"] == "HP":
            cost = {**cost, "count": self.floor_gain(current, "HP", cost["count"])}
        super().pay_story_cost(current, prop, cost)

    def take_battle_item(self, current, kind, item_id, count):
        # Battle ingots are already doubled in the reward row.
        if kind == "HP":
            count = self.floor_gain(current, kind, count)
        super().take_battle_item(current, kind, item_id, count)

    def add_run_relic(self, item_id):
        if not self.player_data.is_opening:
            return super().add_run_relic(item_id)
        current = self.player_data["rlv2"]["current"]
        prop = current["player"]["property"]
        life, gold = prop["hp"]["current"], prop["gold"]
        slot = super().add_run_relic(item_id)
        life, gold = prop["hp"]["current"] - life, prop["gold"] - gold
        if life > 0 and (extra := self.floor_gain(current, "HP", life) - life):
            apply_run_resource(prop, "HP", extra, hp_cap=self.life_capped)
        if gold > 0:
            prop["gold"] += self.floor_gain(current, "GOLD", gold) - gold
        return slot

    def apply_route_battle_life(self, current, won, hp, remaining_hp):
        super().apply_route_battle_life(current, won, hp, remaining_hp)
        if remaining_hp is not None and ANGST in self.current_variations(current):
            prop = current["player"]["property"]
            prop["gold"] = max(0, prop["gold"] - max(0, hp["current"] - remaining_hp))

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        current = self.player_data["rlv2"]["current"]
        if not self.player_data.is_opening or not (variations := self.current_variations(current)):
            return buffs
        stage_id = self.node_stage(self.get_current_node())
        boss_stage = roguelike_theme(self.theme_id)["stages"][stage_id]["isBoss"]
        for variation in variations:
            buffs += variation_buffs(variation, boss_stage=boss_stage)
        return buffs
