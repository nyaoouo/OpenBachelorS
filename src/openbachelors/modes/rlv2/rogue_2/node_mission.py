from random import Random

from ....const.filepath import CHARACTER_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    record_roguelike_fact,
)
from ..items import available_run_relics
from ..relic_draw import draw_relics
from ..battle_report import battle_journal
from .battle import DICE_ITEM, KEY_ITEM
from ..nodes import NODE_KINDS, node_contents, place_node, register_node_content
from ..progress import ordinary_map
from ..route import MAX_ROWS, column_cells, end_column, route_scene


MISSION = "nodeMission"
MISSION_PLACED = "missionPlaced"
NODE_BUCKET = "missionNode"
ENTER = "scene_ro2_task_enter"
CLOSED = "choice_ro2_task_4"
LEAVE = "choice_leave"
LAMP = "rogue_2_san"
BATTLE_NODES = frozenset({"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS"})
# Held by 心胜于物 variants whose item text reads 「完成委托可额外选择一次奖励」; V079 has no blackboard key for it.
EXTRA_BANDS = frozenset({"rogue_2_band_12", "rogue_2_band_13", "rogue_2_band_14"})
REUSE_NUMBER = 6

# Task choice k of scene_ro2_task_enter -> reward tier t of scene_ro2_taskreward<t>_enter (PRTS 地区委托 tables).
TASK_CHOICES = {
    1: ("rogue_2_task_001", "rogue_2_task_002", "rogue_2_task_003", "rogue_2_task_004", "rogue_2_task_005"),
    2: (
        "rogue_2_task_006", "rogue_2_task_007", "rogue_2_task_008", "rogue_2_task_009",
        "rogue_2_task_010", "rogue_2_task_011", "rogue_2_task_012", "rogue_2_task_013",
    ),
    3: (
        "rogue_2_task_014", "rogue_2_task_015", "rogue_2_task_016", "rogue_2_task_017",
        "rogue_2_task_018", "rogue_2_task_019",
    ),
}
TIER_OF_CHOICE = {1: 3, 2: 2, 3: 1}
TASKS = {
    "rogue_2_task_001": {"kind": "battles", "target": 4, "deploy": -2},
    "rogue_2_task_002": {"kind": "battles", "target": 4, "enemy": 1.3},
    "rogue_2_task_003": {"kind": "lamp", "target": 15},
    "rogue_2_task_004": {"kind": "item_cost", "target": 3, "item": KEY_ITEM},
    "rogue_2_task_005": {"kind": "item_cost", "target": 6, "item": DICE_ITEM},
    "rogue_2_task_006": {"kind": "squad", "target": 2, "banned": frozenset({"TANK", "WARRIOR"})},
    "rogue_2_task_007": {"kind": "squad", "target": 2, "banned": frozenset({"CASTER", "SNIPER"})},
    "rogue_2_task_008": {"kind": "squad", "target": 2, "banned": frozenset({"MEDIC", "SUPPORT"})},
    "rogue_2_task_009": {"kind": "squad", "target": 2, "banned": frozenset({"PIONEER", "SPECIAL"})},
    "rogue_2_task_010": {"kind": "kills", "target": 50},
    "rogue_2_task_011": {"kind": "upgrades", "target": 3},
    "rogue_2_task_012": {"kind": "dice_roll", "target": 1, "min": 6},
    "rogue_2_task_013": {"kind": "seamonster", "target": 20},
    "rogue_2_task_014": {"kind": "gold_cost", "target": 10},
    "rogue_2_task_015": {"kind": "enter", "target": 1, "nodes": BATTLE_NODES},
    "rogue_2_task_016": {"kind": "enter", "target": 2, "nodes": frozenset({"INCIDENT"}), "needs": "INCIDENT"},
    "rogue_2_task_017": {"kind": "recruits", "target": 2},
    "rogue_2_task_018": {"kind": "enter", "target": 1, "nodes": frozenset({"REST"})},
    "rogue_2_task_019": {"kind": "dice_use", "target": 1},
}

# Reward options by tier; numbers are the choice_ro2_taskreward<t>_<n> ids.
REWARD_OPTIONS = {
    1: {
        1: ("relic", None), 2: ("item", "rogue_2_dice", 2), 3: ("item", "rogue_2_shield", 3),
        4: ("item", "rogue_2_gold", 5), 5: ("item", KEY_ITEM, 1),
    },
    2: {
        1: ("relic", None), 2: ("pair_ticket",), 3: ("item", "rogue_2_hpmax", 4),
        4: ("item", "rogue_2_gold", 7), 5: ("item", "rogue_2_population", 3),
    },
    3: {
        1: ("relic", "SUPER_RARE"), 2: ("item", "rogue_2_relic_grace_79", 1), 3: ("hope_ticket",),
        4: ("item", "rogue_2_shield", 12), 5: ("item", "rogue_2_gold", 8, KEY_ITEM, 2),
    },
}
SECOND_NUMBER = {
    1: {1: 8, 2: 9, 3: 10, 4: 11, 5: 12},
    2: {1: 8, 2: 9, 3: 10, 4: 11, 5: 12},
    3: {1: 8, 3: 9, 4: 10, 5: 11},
}
REWARD_SCENES = frozenset(
    f"scene_ro2_taskreward{tier}_{suffix}" for tier in (1, 2, 3) for suffix in ("enter", "1", "2", "3")
)
TASK_SCENES = frozenset({ENTER, *(f"scene_ro2_task_{number}" for number in range(1, 5))})
REFRESHING = (
    "rlv2_moveTo", "rlv2_moveAndBattleStart", "rlv2_battleFinish", "rlv2_shopAction", "rlv2_recruitChar",
    "rlv2_diceChoice", "rlv2_selectChoice", "select_hosted_choice", "rlv2_finishBattleReward",
)


def task_available(task_id, route):
    """A task is offered only when the node kind it needs is hosted for this run."""
    needs = TASKS[task_id].get("needs")
    contents = node_contents(route.theme_id)
    return needs is None or (needs in contents and contents[needs].enter_scene(route, Random(0)) is not None)


def offered_tasks(seed, floor, node_id, route):
    rng = Random(f"{seed}:mission-tasks:{floor}:{node_id}")
    return [rng.choice([task for task in TASK_CHOICES[k] if task_available(task, route)]) for k in (1, 2, 3)]


def mission_floor(seed):
    return Random(f"{seed}:mission-floor").choice(economy("mission.floors"))


def place_mission(zone, node_index, boss_type, scene):
    """Add the commission terminal below the cells of the first random column with a free row."""
    nodes = zone["nodes"]
    for column in range(1, end_column(nodes, boss_type)):
        parent, sibling = column_cells(nodes, column - 1)[-1], column_cells(nodes, column)[-1]
        if (row := sibling["pos"]["y"] + 1) < MAX_ROWS:
            node = place_node(zone, node_index, column, row, NODE_KINDS["MISSION"], scene, parent, sibling)
            # The last line of its neighbour, so that none crosses.
            node["next"] = node["next"][-1:]
            return node
    return None


def task_progress(task_id, facts, start):
    """(current, target) of a task from the run facts recorded after it was accepted."""
    spec = TASKS[task_id]
    kind = spec["kind"]
    recent = [fact for fact in facts if fact["id"] > start]

    def total(fact_kind, field, **match):
        return sum(
            fact[field] for fact in recent if fact["kind"] == fact_kind
            and all(fact[key] == value for key, value in match.items())
        )

    if kind == "battles":
        done = sum(1 for fact in recent if fact["kind"] == "battle_finish" and fact["won"])
    elif kind == "lamp":
        done = sum(fact["count"] for fact in recent if fact["kind"] == "item_gain" and fact["itemId"] == LAMP and fact["count"] > 0)
    elif kind == "item_cost":
        done = total("item_cost", "count", itemId=spec["item"])
    elif kind == "squad":
        done = sum(
            1 for fact in recent if fact["kind"] == "mission_squad"
            and fact["professions"] is not None and not spec["banned"].intersection(fact["professions"])
        )
    elif kind == "kills":
        done = sum(max(0, fact["kills"]) for fact in recent if fact["kind"] == "battle_finish")
    elif kind == "seamonster":
        enemies = economy("mission.seamonster")
        done = sum(
            count for fact in recent if fact["kind"] == "battle_finish"
            for enemy_id, count in fact.get("enemyKills", {}).items() if enemy_id in enemies
        )
    elif kind == "upgrades":
        done = sum(1 for fact in recent if fact["kind"] == "recruit" and fact["isUpgrade"])
    elif kind == "recruits":
        done = sum(1 for fact in recent if fact["kind"] == "recruit" and not fact["isUpgrade"])
    elif kind == "dice_roll":
        done = int(any(
            (fact["kind"] == "dice_roll" and fact["roll"] >= spec["min"])
            or (fact["kind"] == "dice_resolve" and fact["roll"] >= spec["min"]) for fact in recent
        ))
    elif kind == "dice_use":
        done = int(any(
            (fact["kind"] == "item_cost" and fact["itemId"] == DICE_ITEM) or fact["kind"] == "dice_resolve"
            for fact in recent
        ))
    elif kind == "gold_cost":
        done = total("shop_purchase", "goldCost")
    else:
        done = sum(1 for fact in recent if fact["kind"] == "node_enter" and fact["nodeType"] in spec["nodes"])
    return min(done, spec["target"]), spec["target"]


def squad_professions(journal, troop):
    """Professions of the squad in a battle report, or None when a member cannot be resolved."""
    if journal is None or "squad" not in journal:
        return None
    characters = const_json_loader[CHARACTER_TABLE]
    professions = []
    for entry in journal["squad"]:
        inst_id = str(entry["charInstId"]) if "charInstId" in entry else None
        if inst_id is None or inst_id not in troop or troop[inst_id]["charId"] not in characters:
            return None
        professions.append(characters[troop[inst_id]["charId"]]["profession"])
    return professions


def wire_item(item_id, count, kind="ITEM"):
    return {"id": item_id, "count": count, "type": kind}


def mission_scene_pending(theme_id, scene_id, choices, rewards):
    """Scene pending whose rewards use the client's reward enum (ITEM, MISSION) rather than table item types."""
    pending = route_scene(theme_id, scene_id, choices, {})
    additional = pending["content"]["scene"]["choiceAdditional"]
    for choice, items in rewards.items():
        additional[choice]["rewards"] = items
    return pending


class MissionNodes:
    """MISSION content for the node scene engine: the commission terminal, once per run."""

    kind = "MISSION"
    bucket = NODE_BUCKET

    def available(self, route):
        if route.theme_id != "rogue_2" or not route.player_data.is_opening or route.procedural_seed() is None:
            return False
        return ordinary_map(route.player_data["rlv2"]["current"]["game"])

    def owns(self, route, scene_id):
        return scene_id in TASK_SCENES and self.available(route)

    def enter_scene(self, route, rng):
        return ENTER if self.available(route) else None

    def place(self, route, zone, floor):
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if not self.available(route) or MISSION_PLACED in progress or not mission_floor(route.procedural_seed()) <= floor <= 4:
            return []
        boss = route.get_node_type_int(route.theme_id, route.NodeType.BOSS_BATTLE)
        node = place_mission(zone, route.get_node_idx, boss, ENTER)
        if node is None:
            return []
        progress[MISSION_PLACED] = f"{floor}:{node['index']}"
        return [node["index"]]

    def scene(self, route, scene_id, record):
        floor, node_id = route.node_record_key().split(":")
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        if scene_id != ENTER:
            return mission_scene_pending(route.theme_id, scene_id, [LEAVE], {})
        if MISSION in progress:
            return mission_scene_pending(route.theme_id, scene_id, [CLOSED], {})
        tasks = offered_tasks(route.procedural_seed(), floor, node_id, route)
        choices = [f"choice_ro2_task_{k}" for k in (1, 2, 3)]
        return mission_scene_pending(
            route.theme_id, scene_id, [*choices, CLOSED],
            {choice: [wire_item(task, 1, "MISSION")] for choice, task in zip(choices, tasks)},
        )

    def rewards(self, route, scene_id, choice_id, record):
        """The task previews are not credited: taking one only starts the commission (see chosen)."""
        return []

    def costs(self, route, scene_id, choice_id, record):
        return []

    def chosen(self, route, record, scene_id, choice_id):
        if scene_id != ENTER or choice_id == CLOSED:
            return
        number = int(choice_id.rpartition("_")[2])
        # The task pool can change while a saved offer is on screen.
        scene = roguelike_pending(route.player_data["rlv2"]["current"], "SCENE")["content"]["scene"]
        task_id = scene["choiceAdditional"][choice_id]["rewards"][0]["id"]
        progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
        record["first"] = choice_id
        progress[MISSION] = {
            "taskId": task_id, "tier": TIER_OF_CHOICE[number], "start": len(progress["facts"]) if "facts" in progress else 0,
            "phase": "active", "tip": True, "shown": None,
        }


MISSION_NODES = MissionNodes()
register_node_content("MISSION", MISSION_NODES)


class MissionRoute:
    """Commission state, progress, claim flow and battle conditions of a Mizuki manager."""

    theme_reward_types = frozenset({"ITEM", "MISSION"})

    def mission_record(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress[MISSION] if MISSION in progress else None

    def mission_facts(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return progress["facts"] if "facts" in progress else []

    def refresh_node_mission(self):
        """Write the commission's state and progress into player.nodeMission when they changed."""
        record = self.mission_record()
        if record is None or record["phase"] == "given_up":
            return
        current, target = task_progress(record["taskId"], self.mission_facts(), record["start"])
        if record["phase"] == "claimed":
            state, current = "ALL_FINISHED", target
        else:
            state = "COMPLETED" if current >= target else "NOT_COMPLETED"
        shown = [state, current, target, record["tip"]]
        if record["shown"] != shown:
            if record["shown"] is not None and record["shown"][0] != state and state == "COMPLETED":
                record["tip"] = shown[3] = True
                record_roguelike_fact(self.player_data, "mission_complete", taskId=record["taskId"])
            record["shown"] = shown
            self.player_data["rlv2"]["current"]["player"]["nodeMission"] = {
                "id": record["taskId"], "state": state, "tip": shown[3], "progress": [current, target],
            }

    def mission_battle_buffs(self):
        record = self.mission_record()
        if record is None or record["phase"] != "active":
            return []
        spec = TASKS[record["taskId"]]
        if "deploy" not in spec and "enemy" not in spec:
            return []
        if task_progress(record["taskId"], self.mission_facts(), record["start"])[0] >= spec["target"]:
            return []
        buffs = []
        if "deploy" in spec:
            buffs.append({"key": "level_char_limit_add", "blackboard": [
                {"key": "value", "value": spec["deploy"], "valueStr": None},
            ]})
        if "enemy" in spec:
            for field, key in (("atk", "enemy_atk_down"), ("max_hp", "enemy_max_hp_down")):
                buffs.append({"key": "global_buff_normal", "blackboard": [
                    {"key": "key", "value": 0.0, "valueStr": key},
                    {"key": field, "value": spec["enemy"], "valueStr": None},
                ]})
        return buffs

    def get_unkeep_buff(self):
        return [*super().get_unkeep_buff(), *self.mission_battle_buffs()]

    def record_mission_battle(self, current, spent):
        """Facts for the squad and dice-roll tasks, taken from an accepted victory."""
        record = self.mission_record()
        if record is None or record["phase"] != "active":
            return
        kind = TASKS[record["taskId"]]["kind"]
        if kind == "squad":
            record_roguelike_fact(
                self.player_data, "mission_squad",
                professions=squad_professions(battle_journal(self.request_json), current["troop"]["chars"]),
            )
        elif kind == "dice_roll" and spent:
            battle = roguelike_pending(current, "BATTLE")["content"]["battle"]
            rolls = battle["diceRoll"].copy()[:spent]
            record_roguelike_fact(self.player_data, "dice_roll", roll=max(rolls))

    def grant_theme_reward(self, current, reward):
        if reward["type"] == "MISSION":
            return
        if reward["type"] != "ITEM":
            return super().grant_theme_reward(current, reward)
        theme = roguelike_theme(self.theme_id)
        real = {**reward, "type": theme["items"][reward["id"]]["type"]}
        self.grant_node_reward(current, None, real, "mission")
        reward["count"] = real["count"]

    def mission_reward_options(self, tier):
        """Reward options of a tier that can be granted now: number -> reward items."""
        current = self.player_data["rlv2"]["current"]
        theme = roguelike_theme(self.theme_id)
        owned = {relic["id"] for _, relic in current["inventory"]["relic"]}
        options = {}
        for number, spec in REWARD_OPTIONS[tier].items():
            rng = Random(f"{self.procedural_seed()}:mission-reward:{tier}:{number}:{len(owned)}")
            if spec[0] == "item":
                if spec[1] in owned:
                    continue
                options[number] = [wire_item(item_id, count) for item_id, count in zip(spec[1::2], spec[2::2])]
            elif spec[0] == "relic":
                pool = sorted(
                    (item_id, rarity) for item_id, rarity in available_run_relics(theme, current["inventory"])
                    if spec[1] is None or rarity == spec[1]
                )
                for item_id, _ in draw_relics(rng, pool, weights=economy("event.relic_rarity")):
                    options[number] = [wire_item(item_id, 1)]
            elif spec[0] == "pair_ticket":
                options[number] = [wire_item(f"rogue_2_recruit_ticket_double_{rng.randint(1, 4)}", 1)]
            else:
                options[number] = [wire_item("rogue_2_population", 3), wire_item("rogue_2_recruit_ticket_all", 1)]
        return options

    def mission_extra_pick(self):
        owned = {relic["id"] for _, relic in self.player_data["rlv2"]["current"]["inventory"]["relic"]}
        return not EXTRA_BANDS.isdisjoint(owned)

    def mission_reward_scene(self, scene_id):
        record = self.mission_record()
        tier = record["tier"]
        prefix = f"choice_ro2_taskreward{tier}_"
        options = self.mission_reward_options(tier)
        if scene_id == f"scene_ro2_taskreward{tier}_enter":
            if "offer" not in record:
                rng = Random(f"{self.procedural_seed()}:mission-offer:{tier}")
                record["offer"] = sorted(rng.sample(sorted(options), min(economy("mission.offered"), len(options))))
            choices = [f"{prefix}{number}" for number in record["offer"]]
            rewards = {f"{prefix}{number}": options[number] for number in record["offer"] if number in options}
        elif scene_id == f"scene_ro2_taskreward{tier}_2":
            first = int(record["first"].rpartition("_")[2])
            remaining = [number for number in record["offer"] if number != first and number in SECOND_NUMBER[tier]]
            choices = [f"{prefix}{SECOND_NUMBER[tier][number]}" for number in remaining]
            rewards = {
                f"{prefix}{SECOND_NUMBER[tier][number]}": options[number] for number in remaining if number in options
            }
        elif scene_id == f"scene_ro2_taskreward{tier}_1" and self.mission_extra_pick() and not record["reused"]:
            choices, rewards = [f"{prefix}{REUSE_NUMBER}", LEAVE], {}
        else:
            choices, rewards = [LEAVE], {}
        return mission_scene_pending(self.theme_id, scene_id, choices, rewards)

    def mission_claiming(self, scene_id):
        record = self.mission_record()
        return (
            self.theme_id == "rogue_2" and record is not None and record["phase"] == "claiming"
            and scene_id in REWARD_SCENES and scene_id.startswith(f"scene_ro2_taskreward{record['tier']}_")
        )

    def is_story_scene(self, scene_id):
        return self.mission_claiming(scene_id) or super().is_story_scene(scene_id)

    def story_scene(self, scene_id):
        if self.mission_claiming(scene_id):
            return self.mission_reward_scene(scene_id)
        return super().story_scene(scene_id)

    def select_story_scene(self, scene_id):
        if not self.mission_claiming(scene_id):
            return super().select_story_scene(scene_id)

        current = self.player_data["rlv2"]["current"]
        record = self.mission_record()
        choice_id = self.request_json.get("choice")
        scene = self.mission_reward_scene(scene_id)["content"]["scene"]
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]
        if (
            choice_id not in scene["choices"] or not scene["choices"][choice_id]
            or choice_id not in pending["choices"] or not pending["choices"][choice_id]
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return

        theme = roguelike_theme(self.theme_id)
        choice = theme["choices"][choice_id]
        rewards = scene["choiceAdditional"][choice_id]["rewards"]
        if scene_id.endswith("_enter"):
            record["first"] = choice_id
        if choice["type"] == "NEXT":
            record["reused"] = True
        granted = []
        for reward in rewards:
            self.grant_node_reward(current, None, reward, "mission")
            granted.append({**reward, "type": theme["items"][reward["id"]]["type"]})
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="scene",
            )
        self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=choice_id)
        self.response["items"] = granted
        if choice["nextSceneId"] is not None:
            self.show_story_scene(choice["nextSceneId"])
            return

        record["phase"] = "claimed"
        player = current["player"]
        player["state"] = "WAIT_MOVE"
        player["pending"] = []

    def mission_refused(self, text="Mission cannot be submitted now"):
        self.response.update(result=1, error=text)

    def rlv2_nodeMissionConfirm(self):
        record = self.mission_record()
        player = self.player_data["rlv2"]["current"]["player"]
        if record is None:
            return self.mission_refused()
        if record["phase"] == "claiming":
            if roguelike_pending(self.player_data["rlv2"]["current"], "SCENE") is None:
                self.mission_refused()
            return
        current, target = task_progress(record["taskId"], self.mission_facts(), record["start"])
        if (
            record["phase"] != "active" or current < target or player["state"] != "WAIT_MOVE"
            or len(player["pending"])
        ):
            return self.mission_refused()
        record["phase"] = "claiming"
        record["reused"] = False
        record.pop("offer", None)
        self.show_story_scene(f"scene_ro2_taskreward{record['tier']}_enter")

    def rlv2_nodeMissionCloseTip(self):
        record = self.mission_record()
        if record is None or record["phase"] == "given_up":
            return self.mission_refused("No Integrated Strategies mission")
        record["tip"] = False

    def rlv2_nodeMissionGiveUp(self):
        record = self.mission_record()
        if record is None or record["phase"] != "active":
            return self.mission_refused("No Integrated Strategies mission to give up")
        record["phase"] = "given_up"
        self.player_data["rlv2"]["current"]["player"]["nodeMission"] = None


def install_mission_refresh(manager_class):
    """Refresh player.nodeMission after every action that records progress facts."""

    def refreshing(original):
        def wrapper(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            self.refresh_node_mission()
            return result
        return wrapper

    for name in (*REFRESHING, "rlv2_nodeMissionCloseTip"):
        setattr(manager_class, name, refreshing(getattr(manager_class, name)))
