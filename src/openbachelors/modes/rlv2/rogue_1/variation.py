"""rogue_1 傀影与猩红孤钻: 幻觉 and 融合, what they do to the map, the battles and the resources of a floor.

Numbers from PRTS 猩红珍藏, chances ours (`variation.*` rows); the ids of a floor are its zone's `variation`.
"""
from math import ceil
from random import Random

from ....mission.missions import apply_mission_changes, copy_mission_state
from ...run_economy import economy, floor_value
from ..game import RUN_PROGRESS, roguelike_theme
from ..incident import INCIDENT_RECORDS
from ..items import apply_run_resource, available_run_relics
from ..map import add_columns, available_stages, stage_choices
from ..month_team import MONTH_TEAM
from ..node_fog import FOG, FogRoute, cover_floor
from ..nodes import NODE_HOSTS, NODE_KINDS, node_contents
from ..recruit import difficulty_grade
from ..relic_draw import draw_relics
from ..relics import BATTLE_NODES
from ..route import MAX_ROWS
from .buffs import ALL_ENEMIES, NON_LEADERS, PROFESSIONS, battle_buffs, global_row
from .relics import MANUSCRIPTS


def _variation(number):
    return f"variation_{number}"


LOST, BLIND, FURIOUS, LONELY = (_variation(number) for number in range(1, 5))
PARANOID, SENSITIVE, IMAGINED, SURVIVAL, CAUTIOUS = (_variation(number) for number in (5, 6, 7, 8, 9))
ANXIOUS, FOOLISH, DEJECTED, FRANTIC = (_variation(number) for number in range(10, 14))
UNNERVED, OVERCHARGED, SHELTERED, ENRAGED, ANGST, RECKLESS, FROZEN = (_variation(number) for number in range(14, 21))
# id -> (lowest grade, floors without it)
KINDS = {
    LOST: (1, (6,)), BLIND: (1, ()), FURIOUS: (1, (6,)), LONELY: (1, ()),
    PARANOID: (1, (6,)), SENSITIVE: (1, ()), IMAGINED: (1, ()), SURVIVAL: (1, (6,)), CAUTIOUS: (1, ()),
    # Same late pool as 焦虑 and 颓废. Only floors I to IV have a portal zone for the detour of 狂乱.
    ANXIOUS: (8, ()), FOOLISH: (8, ()), DEJECTED: (8, ()), FRANTIC: (8, (5, 6)),
}
FUSIONS = {
    frozenset({CAUTIOUS, SENSITIVE}): UNNERVED,
    frozenset({LOST, PARANOID}): OVERCHARGED,
    frozenset({CAUTIOUS, IMAGINED}): SHELTERED,
    frozenset({FURIOUS, IMAGINED}): ENRAGED,
    frozenset({PARANOID, SENSITIVE}): ANGST,
    frozenset({FURIOUS, BLIND}): RECKLESS,
    frozenset({SURVIVAL, CAUTIOUS}): FROZEN,
}
FUSION_GRADE = 11
# Deeper floors count as floor VI.
LAST_FLOOR = 6
# The grades from which a second one can come, and from which it comes more often.
SECOND_GRADE, LATE_GRADE = 2, 8
# The modes which count as another grade than their own; an investigation has the surroundings of grade 2 (PRTS).
MODE_GRADES = {MONTH_TEAM: 2, "CHALLENGE": 2, "EASY": 0}
FLOOR_GOLD = "floorGold"
RETURN_FLOOR = "franticFloor"
# The detour of 狂乱 lies at this index and the number of the floor it leads back to.
ZONE_BASE = 2000
# Repeatable, unconditional choices with no follow-up battle or ticket on the way out.
COMMON_INCIDENTS = ("scene_hp_enter", "scene_gold_enter", "scene_population_enter")
# 孤独: hope added to a recruit of one of these rarities, and to any promotion.
LONELY_RARITIES = ("TIER_4", "TIER_5", "TIER_6")
LONELY_RECRUIT, LONELY_PROMOTION = 1, -1
# ruleDesc of the difficulties: from this grade a six-star costs one more from this floor on.
LATE_HOPE_GRADE, LATE_HOPE_FLOOR = 9, 4
OVERCHARGE = 1.5
# 怒盲症: life lost and ingots gained on entering a battle.
RECKLESS_LIFE, RECKLESS_GOLD = 1, 2

# id -> the buffs it sends into every battle of the floor
BUFFS = {
    SENSITIVE: (("level_life_point_modify_scale", {"value": 2.0}),),
    IMAGINED: (
        global_row("enemy_atk_down", atk=1.1), global_row("enemy_def_down", **{"def": 1.1}),
        global_row("enemy_max_hp_down", max_hp=1.1),
    ),
    SURVIVAL: (
        ("char_attribute_mul", {"atk": 0.5}), ("char_attribute_add", {"attack_speed": 50.0}),
        global_row("periodic_damage", damage=50.0, **PROFESSIONS),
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
    FROZEN: (
        ("char_ability_new", {"key": "rogue_2_frozen[limited]", "freeze": 10.0, **PROFESSIONS}),
        ("enemy_ability_new", {"key": "rogue_2_frozen[limited]", "freeze": 10.0}),
    ),
    SHELTERED: (("char_attribute_mul", {"respawn_time": 1.0, "max_hp": 1.0, "def": 1.0}),),
}
# The same for 紧急作战 only. The hidden group of their levels: the enemies which PRTS lists by floor.
EMERGENCY = {
    ENRAGED: (("level_hidden_group_enable", {"key": "extra"}),),
}
# id -> rows for every enemy but the leaders of 险路恶敌; elsewhere a leader counts as an ordinary enemy.
SPARING = {
    SURVIVAL: (
        global_row("periodic_damage[enemy]", damage=100.0),
        global_row("enemy_atk_down", atk=1.5), global_row("enemy_attack_speed_down", attack_speed=50.0),
    ),
}


def variation_buffs(variation, stage):
    """The battle buffs of one 幻觉 of the floor."""
    spared = NON_LEADERS if stage["isBoss"] else {}
    rows = [(key, {**blackboard, **spared}) for key, blackboard in SPARING.get(variation, ())]
    emergency = EMERGENCY.get(variation, ()) if stage["isElite"] else ()
    return battle_buffs([*BUFFS.get(variation, ()), *emergency, *rows])


def draw_variations(seed, grade, floor):
    floor = min(floor, LAST_FLOOR)
    rng = Random(f"{seed}:variation:{floor}")
    fixed = floor_value(economy("variation.fixed"), floor)
    if not fixed and (grade < 1 or rng.random() >= floor_value(economy("variation.first_chance"), floor)):
        return []
    pool = [key for key, (minimum, closed) in KINDS.items() if grade >= minimum and floor not in closed]
    drawn = [fixed or rng.choice(pool)]
    early, late = economy("variation.second_chance")
    second = late if grade >= LATE_GRADE else early
    if grade >= SECOND_GRADE and rng.random() < second:
        drawn.append(rng.choice([key for key in pool if key not in drawn]))
        fused = FUSIONS.get(frozenset(drawn))
        if fused is not None and grade >= FUSION_GRADE:
            drawn.append(fused)
    return drawn


def detour_end_zone(current, progress, level, zone, ending):
    """The settlement of a run which ends on the detour names its portal zone and the floor behind it."""
    if zone >= ZONE_BASE:
        return zone - ZONE_BASE, current["map"]["zones"][str(zone)]["id"]
    return None


def zone_variations(current, zone_index):
    zones = current["map"]["zones"]
    key = str(zone_index)
    return zones[key]["variation"].copy() if key in zones else []


def lonely_hope(current, rarity, upgrade):
    """What 孤独 on the floor under the cursor adds to the hope of a recruit or promotion."""
    if LONELY not in zone_variations(current, current["player"]["cursor"]["zone"]):
        return 0
    return LONELY_PROMOTION if upgrade else LONELY_RECRUIT * (rarity in LONELY_RARITIES)


def late_hope(current, rarity, upgrade):
    """What the grade adds to a recruit on the deeper floors and their detours."""
    zones, zone = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
    # The first recruits come before the map.
    if upgrade or rarity != "TIER_6" or zone not in zones:
        return 0
    grade = difficulty_grade(roguelike_theme(current["game"]["theme"]), current["game"])
    return int(grade >= LATE_HOPE_GRADE and int(zones[zone]["id"].rpartition("_")[2]) >= LATE_HOPE_FLOOR)


def floor_hope(current, rarity, upgrade):
    """What the floor under the cursor adds to the hope of a recruit or promotion."""
    return lonely_hope(current, rarity, upgrade) + late_hope(current, rarity, upgrade)


def longer_columns(columns, more, weights, rng):
    """The random columns of a floor under 迷茫: one of weights `more`, and one of battles where the floor has any."""
    battles = {kind: weights[kind] for kind in ("battle", "elite") if weights.get(kind, 0) > 0}
    columns = [*columns, more]
    columns.insert(rng.randint(1, len(columns)), battles or weights)
    return columns


class VariationRoute(FogRoute):
    """What the 幻觉 of the floor under the cursor does."""

    def floor_variations(self, current, floor):
        game = current["game"]
        grade = MODE_GRADES[game["mode"]] if game["mode"] in MODE_GRADES else game["modeGrade"]
        return draw_variations(self.procedural_seed(), grade, floor)

    def current_variations(self, current):
        return zone_variations(current, current["player"]["cursor"]["zone"])

    def new_floor_variations(self, floor):
        """The 幻觉 of a floor while it is being built."""
        return self.floor_variations(self.player_data["rlv2"]["current"], floor)

    def column_weights(self, floor):
        columns, variations = super().column_weights(floor), self.new_floor_variations(floor)
        if LOST in variations:
            rng = Random(f"{self.procedural_seed()}:variation-columns:{floor}")
            weights = floor_value(economy("floor.kind_weights"), floor)
            columns = longer_columns(columns, weights, weights, rng)
        if FURIOUS in variations:
            factor = economy("variation.battle_factor")
            columns = [
                {kind: weight * (factor if kind in ("battle", "elite") else 1) for kind, weight in weights.items()}
                for weights in columns
            ]
        return columns

    def cells_weights(self, floor):
        """The weights of the cells of a random column where the 幻觉 of a new floor change them, else None."""
        if LOST in self.new_floor_variations(floor):
            return floor_value(economy("variation.cells_weights"), floor)
        return None

    def floor_in_fog(self, floor):
        return BLIND in self.new_floor_variations(floor)

    def logical_floor(self, zone_index):
        return zone_index - ZONE_BASE if zone_index >= ZONE_BASE else super().logical_floor(zone_index)

    def frantic_zone(self, floor, variations):
        """The detour of 狂乱: the portal zone of the floor, of 不期而遇 and the battles which 迷茫 adds."""
        rng = Random(f"{self.procedural_seed()}:frantic:{floor}")
        exit_scene = rng.choice(COMMON_INCIDENTS)
        candidates = node_contents(self.theme_id)["INCIDENT"].candidates(self, floor)
        scenes = [scene for scene in candidates if scene != exit_scene]
        rng.shuffle(scenes)
        lost = LOST in variations
        incidents = {"incident": 1}
        inner = [incidents] * (floor_value(economy("variation.frantic_columns"), floor) - 1)
        if lost:
            inner = longer_columns(inner, incidents, floor_value(economy("floor.kind_weights"), floor), rng)
        sizes = floor_value(economy("variation.frantic_cells"), floor)
        columns = []
        for weights in [*inner, incidents]:
            cells = min(int(rng.choices(list(sizes), list(sizes.values()))[0]) + lost, MAX_ROWS)
            columns.append(rng.choices(list(weights), list(weights.values()), k=cells))
        battles, _, _ = stage_choices(self.theme_id)
        stages = {"battle": available_stages(battles, floor, "n"), "elite": available_stages(battles, floor, "e")}
        types = {
            "incident": NODE_KINDS["INCIDENT"],
            "battle": self.get_node_type_int(self.theme_id, self.NodeType.BATTLE),
            "elite": self.get_node_type_int(self.theme_id, self.NodeType.ELITE_BATTLE),
        }
        nodes = {}

        def add(x, y, kind, *, stage=None):
            key = self.get_node_idx(x, y)
            node = {"index": key, "pos": {"x": x, "y": y}, "next": [], "type": types[kind]}
            if stage is not None:
                node["stage"] = stage
            elif x == len(columns) - 1:
                node.update(realContent={"scene": exit_scene}, zone_end=True)
            else:
                node["realContent"] = {"scene": scenes.pop() if scenes else rng.choice(COMMON_INCIDENTS)}
            nodes[key] = node
            return node

        add_columns(columns, rng, stages, add, branching=True)
        return {"id": f"portal_zone_{floor}", "index": ZONE_BASE + floor, "variation": variations, "nodes": nodes}

    def enter_frantic(self, current):
        """On coming to a floor under 狂乱: stand on its detour, with the floor itself kept for later."""
        cursor = current["player"]["cursor"]
        floor = self.logical_floor(cursor["zone"])
        variations = self.current_variations(current)
        if FRANTIC not in variations:
            return
        zone = self.frantic_zone(floor, variations)
        index = zone["index"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        progress[RETURN_FLOOR] = {"fog": progress.pop(FOG, {})}
        progress.setdefault(NODE_HOSTS, {})[str(index)] = {
            key: "INCIDENT" for key, node in zone["nodes"].items() if "stage" not in node
        }
        if BLIND in variations:
            progress[FOG] = cover_floor(zone["nodes"], self.get_node_idx)
        current["map"]["zones"][str(index)] = zone
        cursor["zone"] = index

    def rlv2_finishEvent(self):
        # The first floor is not entered through floor_entered.
        built = super().rlv2_finishEvent()
        if built and self.procedural_seed() is not None:
            self.enter_frantic(self.player_data["rlv2"]["current"])
        return built

    def replay_exit_arrival(self, current):
        player = current["player"]
        index, trace = player["cursor"]["zone"], player["trace"]
        if index < ZONE_BASE:
            return super().replay_exit_arrival(current)
        if len(trace) and trace[-1]["zone"] == self.get_zone_idx(index - ZONE_BASE - 2):
            self.replay_floor_arrival(current)

    def reenter_floor(self, current):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if RETURN_FLOOR not in progress:
            return False
        variations = self.current_variations(current)
        player = current["player"]
        index = player["cursor"]["zone"]
        floor = self.logical_floor(index)
        detour = current["map"]["zones"][str(index)]
        saved = progress.pop(RETURN_FLOOR)
        if BLIND in variations:
            progress[FOG] = saved["fog"]
        # Node keys of the detour are those of the floor too. Keep the facts for scoring and the course.
        for node_id, _ in detour["nodes"]:
            progress.get(INCIDENT_RECORDS, {}).pop(f"{floor}:{node_id}", None)
        self.record_node_fact("floor_return", variation=variations)
        if index >= ZONE_BASE:
            player["cursor"]["zone"] = self.get_zone_idx(floor - 1)
            zone = current["map"]["zones"][str(player["cursor"]["zone"])]
        else:
            # A detour of an older save lies in place of its floor.
            zone = detour
            progress[NODE_HOSTS][str(index)] = saved["hosts"]
            apply_mission_changes(zone["nodes"], copy_mission_state(zone["nodes"]), saved["nodes"])
        zone["variation"] = [kind for kind in variations if kind != FRANTIC]
        player["trace"] = [step for step in player["trace"].copy() if step["zone"] != index]
        player["cursor"]["position"] = None
        self.gain_gift(MANUSCRIPTS, f"frantic:{floor}")
        return True

    def replace_relic(self, current, item_id, place, excluded):
        """痴愚 rolls on the offer. Only ordinary pool relics may replace one another."""
        rng = Random(f"{self.procedural_seed()}:foolish:{self.node_record_key()}:{place}")
        if rng.random() >= economy("variation.replace_chance"):
            return item_id
        theme = roguelike_theme(self.theme_id)
        # Only a battle reward can open a ticket from its relic. Treasure keeps the scene pool's restriction.
        pool = available_run_relics(
            theme, current["inventory"], troop=current["troop"] if place.startswith("battle:") else None,
            grade=current["game"]["modeGrade"],
            run_progress=self.player_data.extra_save.save_obj[RUN_PROGRESS],
        )
        if item_id not in dict(pool):
            return item_id
        choices = [row for row in pool if row[0] not in excluded]
        drawn = draw_relics(rng, choices, weights=economy("free.relic_rarity"))
        return drawn[0][0] if drawn else item_id

    def queue_battle_reward(self, reward):
        current = self.player_data["rlv2"]["current"]
        if self.player_data.is_opening and FOOLISH in self.current_variations(current):
            theme = roguelike_theme(self.theme_id)
            offered = [item for group in reward["rewards"] for item in group["items"]]
            excluded = {item["id"] for item in offered}
            for slot, item in enumerate(offered):
                if theme["items"][item["id"]]["type"] == "RELIC":
                    item["id"] = self.replace_relic(current, item["id"], f"battle:{slot}", excluded)
                    excluded.add(item["id"])
        super().queue_battle_reward(reward)

    def zone_stages(self, zone):
        """The stages of the floor the player has just come to, covered ones too."""
        fog = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(FOG, {})
        nodes = [*(node for _, node in zone["nodes"]), *fog.values()]
        return {node["stage"] for node in nodes if "stage" in node}

    def shelf_rarity(self, current):
        if OVERCHARGED in self.current_variations(current):
            return economy("variation.shelf_rarity")
        return super().shelf_rarity(current)

    def add_shop_goods(self, current, theme, goods):
        super().add_shop_goods(current, theme, goods)
        if OVERCHARGED in self.current_variations(current):
            for good in goods:
                good["origCost"] = good["priceCount"] = ceil(good["origCost"] * OVERCHARGE)

    def floor_built(self, current, zone, index, floor, seed):
        super().floor_built(current, zone, index, floor, seed)
        # The first floor is not entered through floor_entered.
        if floor == 1:
            self.begin_floor_state(current, zone["variation"])

    def floor_entered(self, current):
        zone = current["player"]["cursor"]["zone"]
        self.end_floor_state(current, zone_variations(current, zone - 1))
        super().floor_entered(current)
        self.begin_floor_state(current, zone_variations(current, zone))
        self.enter_frantic(current)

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
        const, variations = theme["gameConst"], self.current_variations(current)
        if PARANOID in variations:
            self.pay_relic_items(current, [(const["goldItemId"], 1)])
        if RECKLESS in variations and node_type in BATTLE_NODES.values():
            if current["player"]["property"]["hp"]["current"] > 1:
                self.pay_node_cost(current, {"id": const["hpItemId"], "type": "HP", "count": RECKLESS_LIFE})
            self.pay_relic_items(current, [(const["goldItemId"], RECKLESS_GOLD)])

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
        stage = roguelike_theme(self.theme_id)["stages"][stage_id]
        for variation in variations:
            buffs += variation_buffs(variation, stage)
        return buffs
