"""rogue_5 岁的界园志异: hosted nodes."""
from random import Random

from ...run_economy import economy
from ..base import NodeData, Sacrifice, Wish
from ..sacrifice import SacrificeNodes, item, offer, relic
from ..incident_events import option
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_pending, roguelike_theme
from ..items import available_run_relics
from ..nodes import node_scene, normal_run, register_season_content
from ..relic_draw import draw_relics
from ..wish import LEAVE, WISH_NODES, owned_relics
from .copper import (
    DRAW_DIVINATIONS,
    bag_has_level,
    count_level,
    draw_event,
    drawn_levels,
    throw_levels,
    throw_record,
)
from .incidents import EVENTS, IncidentsMixin
from .masters import RADIAN
from .relics import throw_rewards
from .sky import RANDOM_RELIC, SMALL_RELIC
from .sky_gate import GATE_SCENES
from .sky_nodes import SKY_NODES
from .stash import (
    POOL_TICKETS,
    STASH_KEY,
    STASH_LIMIT_KEY,
    TICKET_PREFIX,
    floor_stash_grants,
)


# 移时换物: choice -> (wanted coin, count, success scene, first copperDivineData event of the pair).
CRYSTAL_THROWS = {
    f"choice_ro5_res6_{choice}": (level, count, f"scene_ro5_res6_{scene}", sign + offset)
    for choices, scene, sign in (((5, 8, 9), 4, 54), ((10, 11, 12), 8, 60), ((16, 17, 18), 9, 66))
    for choice, (level, count, offset) in zip(choices, (("HIGH", 1, 0), ("MID", 2, 2), ("LOW", 1, 4)))
}


INCIDENTS = {
    # Floor ranges of 柳儿 and 移时换物 follow PRTS 事件一览.
    "scene_ro5_wait1_enter": {
        "floors": (2, 3, 4), "bespoke": True,
        "effects": {"choice_ro5_wait1_1": "half_gold"},
        "scenes": {"scene_ro5_wait1_enter": (
            option("choice_ro5_wait1_1", (("rogue_5_relic_explore_5", 1),)), option("choice_ro5_wait1_2"),
        )},
    },
    "scene_ro5_res6_enter": {
        "floors": (2, 3), "bespoke": True,
        "effects": dict.fromkeys(CRYSTAL_THROWS, "crystal"),
        "scenes": {
            "scene_ro5_res6_enter": (
                option("choice_ro5_res6_1"), option("choice_ro5_res6_2"), option("choice_ro5_res6_3"),
                option("choice_ro5_res6_4", ((RANDOM_RELIC, 1),)),
            ),
            "scene_ro5_res6_1": tuple(option(f"choice_ro5_res6_{n}") for n in (5, 8, 9)),
            "scene_ro5_res6_2": tuple(option(f"choice_ro5_res6_{n}") for n in (10, 11, 12)),
            "scene_ro5_res6_3": tuple(option(f"choice_ro5_res6_{n}") for n in (16, 17, 18)),
            "scene_ro5_res6_7": (option("choice_ro5_res6_13", ((RANDOM_RELIC, 1),)),),
            **{
                f"scene_ro5_res6_{scene}": (
                    option(f"choice_ro5_res6_{take}", ((f"rogue_5_relic_explore_{relic_id}", 1),)),
                    option(f"choice_ro5_res6_{take + 1}"),
                ) for scene, take, relic_id in ((4, 6, 10), (8, 14, 11), (9, 19, 12))
            },
        },
    },
    "scene_ro5_normal1_enter": {
        "floors": (1, 2, 3, 4, 5, 6),
        "scenes": {"scene_ro5_normal1_enter": (
            option("choice_ro5_normal1_1", (("rogue_5_shield", 2),)),
            option("choice_ro5_normal1_2", (("rogue_5_divinationkit", 2),)),
            option("choice_ro5_normal1_4", (("pool_recruit_1", 1),)),
            option("choice_ro5_normal1_3"),
        )},
    },
    "scene_ro5_res1_enter": {
        "floors": (1, 2, 3, 4, 5, 6),
        "scenes": {"scene_ro5_res1_enter": (
            option("choice_ro5_res1_1", (("rogue_5_divinationkit", 2),)),
            option(
                "choice_ro5_res1_2", (("rogue_5_divinationkit", 2), ("rogue_5_hpmax", 2)),
                gate=("char", "char_4195_radian"),
            ),
            option("choice_ro5_res1_3", (("rogue_5_gold", 8),)),
        )},
    },
    # 见钱问柳: the coin throw picks scene_ro5_ticket_2 (花钱), _4 (厉钱) or _6 (衡钱).
    "scene_ro5_ticket_enter": {
        "floors": (2, 3, 4, 5), "bespoke": True,
        # Taking the gift shows the scene again with the same choice and no rewards, so the tickets open above a scene.
        "settled": {"scene_ro5_ticket_2": "choice_ro5_ticket_3"},
        "effects": {
            "choice_ro5_ticket_1": "stash_limit_up", "choice_ro5_ticket_2": "throw",
            "choice_ro5_ticket_4": "stash_top_up", "choice_ro5_ticket_6": "stash_reroll",
        },
        "scenes": {
            "scene_ro5_ticket_enter": (
                option("choice_ro5_ticket_1", (("pool_recruit_1", 1),)),
                option("choice_ro5_ticket_2"),
                option("choice_ro5_ticket_3"),
            ),
            "scene_ro5_ticket_1": (option("choice_ro5_ticket_4"),),
            "scene_ro5_ticket_3": (option("choice_ro5_ticket_5"),),
            "scene_ro5_ticket_2": (
                option("choice_ro5_ticket_3", (("rogue_5_divinationkit", 1), ("pool_recruit_1", 2))),
            ),
            "scene_ro5_ticket_4": (option("choice_ro5_ticket_6"),),
            "scene_ro5_ticket_5": (option("choice_ro5_ticket_7"),),
            "scene_ro5_ticket_6": (
                option("choice_ro5_ticket_8", (("pool_recruit_1", 1), ("rogue_5_gold", 4))),
            ),
            "scene_ro5_ticket_7": (option("choice_ro5_ticket_9"),),
        },
    },
    # 同心; 后备精通 I of 电弧 opens 请电弧探路, its second level also 请电弧交涉.
    "scene_ro5_double5_enter": {
        "floors": (3, 4, 5),
        "battle": {"choice_ro5_double5_5": "ro5_e_t_8", "choice_ro5_double5_6": "ro5_t_8"},
        "scenes": {
            "scene_ro5_double5_enter": (option("choice_ro5_double5_2"),),
            "scene_ro5_double5_2": (
                option("choice_ro5_double5_1", (("rogue_5_shield", 2),)),
                option("choice_ro5_double5_4"),
                option(
                    "choice_ro5_double5_3", gate=("all", ("char", RADIAN), ("param", "ro5_double5_sounlock_1")),
                ),
                option(
                    "choice_ro5_double5_7", (("rogue_5_shield", 3), (SMALL_RELIC, 1)),
                    gate=("all", ("char", RADIAN), ("param", "ro5_double5_sounlock_2")),
                ),
                option("choice_ro5_double5_8"),
            ),
            "scene_ro5_double5_3": (option("choice_ro5_double5_5"),),
            "scene_ro5_double5_4": (option("choice_ro5_double5_6"),),
        },
    },
}

# Counts come from the choice descriptions in the topic table.
# The option list is PRTS 事件一览 (安全的角落), version 1 of this scene.
# The two candle options need the stash flow in sky_effects.py.
REST_FIRST = {
    "choice_ro5_rest1_1": ("rogue_5_hpmax", 3),
    "choice_ro5_rest1_3": ("rogue_5_squad_capacity", 1),
    "choice_ro5_rest1_5": ("rogue_5_population", 3),
    "choice_ro5_rest1_6": ("rogue_5_recruit_ticket_all", 1),
    "choice_ro5_rest1_7": ("rogue_5_hp", 5),
    "choice_ro5_rest1_11": ("rogue_5_feature_rest_levelcharlimit", 1),
}

REST_CANDLE, REST_BURNING = "choice_ro5_rest1_4", "scene_ro5_rest1_4"
REST_LIGHT, REST_LIT = "choice_ro5_rest1_8", "scene_ro5_rest1_8"  # 布下阵法 of 天师府分队 and its scene
REST_CORNER = {
    "enter": "scene_ro5_rest1_enter",
    "free": True,
    "first": REST_FIRST,
    "scenes": {"scene_ro5_rest1_enter", *(f"scene_ro5_rest1_{number}" for number in range(1, 11))},
    # scene behind an option -> its options with their rewards; the last one enters 岁兽残识
    "onward": {
        REST_LIT: {"choice_ro5_rest1_9": (("rogue_5_feature_ap_rest1_1", 1),)},
        "scene_ro5_rest1_9": {"choice_ro5_rest1_10": ()},
    },
}

# The choices of the scout scene in the topic table.
# Extra table choices belong to the route.
# PRTS 事件节点 describes the return reward. Its amounts are local and stand in `scout.return`.
EXPEDITION = {
    "enter": "scene_ro5_scout_enter", "talent": "rogue_5_outbuff_7",
    "depart": "choice_ro5_scout_1", "stay": ("choice_ro5_scout_2", "rogue_5_population", 2),
    "scenes": ("scene_ro5_scout_enter", "scene_ro5_scout_1", "scene_ro5_scout_2"),
    "return_fixed": (),
}


THEME = "rogue_5"
# Run progress: the coin throw a hosted node waits on, {"kind", "choice", "scene"} plus its outcome "level" or "win";
# scene is set once it is settled.
HOSTED_DRAW = "hostedDraw"
STASH_POOL = "pool_recruit_1"
# 见钱问柳 shows the scene of the divination (花钱 / 衡钱 / 厉钱) the thrown coins gave.
TICKET_THROW_SCENES = {"HIGH": "scene_ro5_ticket_2", "MID": "scene_ro5_ticket_6", "LOW": "scene_ro5_ticket_4"}
DIVINATION_LEVELS = {event: level for level, event in DRAW_DIVINATIONS.items()}
# The draw screen renders only EVENT divinations: the throw outcome picks its copperEve id.
TICKET_THROW_DIVINE = {"HIGH": "rogue_5_copperEve_108", "MID": "rogue_5_copperEve_110", "LOW": "rogue_5_copperEve_109"}
WISH_THROW_DIVINE = {
    "choice_ro5_chest_4": ("rogue_5_copperEve_7", "rogue_5_copperEve_8"),
    "choice_ro5_chest_5": ("rogue_5_copperEve_9", "rogue_5_copperEve_10"),
}

WISH_ENTER = "scene_ro5_chest_enter"
WISH_TRY = "choice_ro5_chest_3"
WISH_LOSS = "scene_ro5_chest_6"
WISH_GOLD = ("rogue_5_gold", 8)
CLOVER = "rogue_5_relic_return_8"
# Per 相会 branch: the coin that wins, the gamble option, the picks (left, right, hidden) and where they lead.
WISH_BRANCHES = {
    "scene_ro5_chest_2": {
        "coin": "HIGH", "gamble": "choice_ro5_chest_4", "win": "scene_ro5_chest_4", "take": (
            ("left", "choice_ro5_chest_1"), ("right", "choice_ro5_chest_2"), ("hidden", "choice_ro5_chest_11"),
        ),
    },
    "scene_ro5_chest_3": {
        "coin": "LOW", "gamble": "choice_ro5_chest_5", "win": "scene_ro5_chest_5", "take": (
            ("left", "choice_ro5_chest_9"), ("right", "choice_ro5_chest_10"), ("hidden", "choice_ro5_chest_12"),
        ),
    },
}
WISH_SCENES = frozenset((WISH_ENTER, *(f"scene_ro5_chest_{number}" for number in range(1, 11))))
# Scenes with a table choice of their own; every other scene of the node only offers choice_leave.
WISH_NEXT = {
    "scene_ro5_chest_4": "choice_ro5_chest_7", "scene_ro5_chest_5": "choice_ro5_chest_8",
    WISH_LOSS: "choice_ro5_chest_6",
}


def wish_coin(gamble):
    """The coin level that wins this 相会 gamble, None for a throw of another kind."""
    return next((entry["coin"] for entry in WISH_BRANCHES.values() if entry["gamble"] == gamble), None)


def wish_won(gamble, levels):
    return wish_coin(gamble) in levels


def wish_branch(seed, node_key):
    """The scene (花钱 or 厉钱 variant) a 相会 node shows after the first option."""
    return Random(f"{seed}:wish-branch:{node_key}:yan").choice(sorted(WISH_BRANCHES))


class NodeHooks(IncidentsMixin):
    """Yan side of the node host: ticket pools, stash effects and the coin throws of hosted events."""

    def resolve_node_pool(self, pool_id, key):
        if pool_id not in POOL_TICKETS:
            return super().resolve_node_pool(pool_id, key)
        return Random(key).choice([f"{TICKET_PREFIX}{suffix}" for suffix in POOL_TICKETS[pool_id]])

    def node_effect(self, effect, key):
        if effect == "throw":
            return self.start_throw("INCIDENT", None, key)
        if effect == "crystal":
            return self.start_throw("CRYSTAL", self.request_json["choice"], key)
        current = self.player_data["rlv2"]["current"]
        if effect == "half_gold":
            if cost := current["player"]["property"]["gold"] // 2:
                self.pay_node_cost(current, self.item_entry("rogue_5_gold", cost))
                self.record_item("item_spend", "rogue_5_gold", cost, "scene")
            return None
        if effect == "stash_limit_up":
            state = self.stash_state()
            state["limitBonus"] = (state["limitBonus"] if "limitBonus" in state else 0) + 1
            self.ensure_stash()
            return None
        entries = self.stash_entries(current)
        if effect == "stash_top_up":
            kept, count = entries, max(0, current["inventory"][STASH_LIMIT_KEY] - len(entries))
        elif effect == "stash_reroll":
            kept, count = [], len(entries)
        else:
            return super().node_effect(effect, key)
        granted = floor_stash_grants(
            roguelike_theme(THEME), [(STASH_POOL, count)], count, Random(key),
        )
        current["inventory"][STASH_KEY] = [*kept, *granted]
        self.record_node_fact("stash_grant", stashIds=granted, source=effect)
        return None

    def on_node_finished(self, current, kind):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if HOSTED_DRAW in progress:
            del progress[HOSTED_DRAW]
        super().on_node_finished(current, kind)

    def select_hosted_scene(self, content, scene_id):
        current = self.player_data["rlv2"]["current"]
        record = self.node_record(content)
        if (
            content.kind == "INCIDENT" and self.request_json.get("choice") == LEAVE
            and "settled" in record and scene_id in record["settled"]
        ):
            # A save from before the settled scene kept the gift choice still lists only the leave.
            stored = roguelike_pending(current, "SCENE")["content"]["scene"]
            if LEAVE in stored["choices"] and stored["choices"][LEAVE]:
                self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=LEAVE)
                self.response["items"] = []
                self.on_node_finished(current, content.kind)
                return self.finish_story_scene()
        return super().select_hosted_scene(content, scene_id)

    def start_throw(self, kind, choice, key):
        """The DRAW_COPPER event of a hosted coin throw; the coins are only read, never marked drawn."""
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = progress[HOSTED_DRAW] = {"kind": kind, "choice": choice, "scene": None}
        event = draw_event(current, f"{key}:throw")
        draw = event["content"]["drawCopper"]
        wanted = CRYSTAL_THROWS[choice][0] if kind == "CRYSTAL" else wish_coin(choice)
        draw["divineEventId"] = self.throw_divine(
            state, draw["divineEventId"], throw_levels(current, draw["copper"], wanted),
        )
        return event

    def throw_divine(self, state, divine_id, levels):
        """Store the outcome of a throw on its state; returns the EVENT divination id that shows it."""
        if state["kind"] == "INCIDENT":
            state["level"] = DIVINATION_LEVELS[divine_id]
            return TICKET_THROW_DIVINE[state["level"]]
        if state["kind"] == "CRYSTAL":
            level, count, scene, sign = CRYSTAL_THROWS[state["choice"]]
            won = levels.count(level) >= count
            state["next"] = scene if won else "scene_ro5_res6_7"
            return f"rogue_5_copperEve_{sign + (not won)}"
        state["win"] = wish_won(state["choice"], levels)
        win, loss = WISH_THROW_DIVINE[state["choice"]]
        return win if state["win"] else loss

    def confirm_hosted_draw(self):
        """Settle the confirmDraw of a hosted coin throw; False when the request is not about one."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if HOSTED_DRAW not in progress:
            return False
        state = progress[HOSTED_DRAW]
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        if state["scene"] is not None:
            shown = player["pending"][0] if len(player["pending"]) else None
            if shown is None or shown["type"] != "SCENE" or shown["content"]["scene"]["id"] != state["scene"]:
                return False
            self.replay_player_pending(player, player["cursor"]["position"].copy())
            self.replay_entry_grants(current)
            return True
        pending = roguelike_pending(current, "DRAW_COPPER")
        if pending is None:
            return False
        levels = drawn_levels(current, pending)
        if state["kind"] == "INCIDENT":
            divine_id = pending["content"]["drawCopper"]["divineEventId"]
            scene = TICKET_THROW_SCENES[state["level"] if "level" in state else DIVINATION_LEVELS[divine_id]]
        elif "next" in state:
            scene = state["next"]
        else:
            scene = YAN_WISH.settle(self, state, levels)
        state["scene"] = scene
        keys = pending["content"]["drawCopper"]["copper"].copy()
        gained = [
            entry for item_id, count in throw_rewards(current, keys, divine=False)
            for entry in self.gain_from_coin(current, item_id, count, "")
        ]
        self.response["items"] = gained
        for reward in gained:
            self.record_item("item_gain", reward["id"], reward["count"], "yan_copper")
        self.record_node_fact(
            "yan_copper_throw", copper=keys, sceneId=scene,
            **throw_record(current, pending["content"]["drawCopper"]),
        )
        self.show_story_scene(scene)
        return True


class SignWish:
    """相会: pick a sign token, or throw the coins for all of them (花钱) or a rarer one (厉钱)."""

    def content(self, route):
        return route.theme_id == THEME and normal_run(route)

    def owns(self, route, scene_id):
        return self.content(route) and scene_id in WISH_SCENES

    def enter_scene(self, route, rng):
        return WISH_ENTER if self.content(route) else None

    def place(self, route, zone, floor):
        """Short floors hold none; those of drawn kinds have their cells already."""
        return []

    def picks(self, route, record):
        """Left, right, hidden and rarer relics, fixed when the node first needs them."""
        if "picks" in record:
            return record["picks"]
        current = route.player_data["rlv2"]["current"]
        floor, node_id = route.node_record_key().split(":")
        rng = Random(f"{route.procedural_seed()}:wish:{floor}:{node_id}:yan")
        pool = available_run_relics(
            roguelike_theme(THEME), current["inventory"], grade=current["game"]["modeGrade"],
            run_progress=route.player_data.extra_save.save_obj[RUN_PROGRESS],
        )
        picks = {}
        for slot in ("left", "right", "hidden", "rare"):
            candidates = [pair for pair in pool if slot != "rare" or pair[1] != "NORMAL"] or pool
            if candidates:
                picks[slot] = draw_relics(rng, candidates, 1, economy("wish.rarity"))[0][0]
                pool = [(item, rarity) for item, rarity in pool if item != picks[slot]]
        offered = [picks[slot] for slot in ("left", "right") if slot in picks]
        if "hidden" in picks and CLOVER in owned_relics(current):
            offered.append(picks["hidden"])
        record = route.node_record(WISH_NODES, create=True)
        record["picks"], record["offered"] = picks, offered
        return picks

    def scene(self, route, scene_id, record):
        branch = WISH_BRANCHES[scene_id] if scene_id in WISH_BRANCHES else None
        picks = self.picks(route, record) if branch is not None or scene_id in WISH_NEXT else {}
        record = route.node_record(WISH_NODES)
        previews, locked = {}, []
        if scene_id == WISH_ENTER:
            choices = [WISH_TRY]
        elif branch is not None:
            held = record["offered"]
            choices = [choice for slot, choice in branch["take"] if slot in picks and picks[slot] in held]
            previews = {choice: [(picks[slot], 1)] for slot, choice in branch["take"] if choice in choices}
            choices.append(branch["gamble"])
            # A 厉钱 win gives the rarer relic and destroys the shown signs, so only the 花钱 gamble previews them.
            previews[branch["gamble"]] = [(item, 1) for item in held] if branch["coin"] == "HIGH" else []
            if not bag_has_level(route.player_data["rlv2"]["current"], branch["coin"]):
                locked.append(branch["gamble"])
        elif scene_id in WISH_NEXT:
            choices = [WISH_NEXT[scene_id]]
            previews[choices[0]] = self.next_rewards(scene_id, record)
        else:
            choices = [LEAVE]
        pending = node_scene(THEME, scene_id, choices, previews)
        for choice in locked:
            pending["content"]["scene"]["choices"][choice] = 0
        return pending

    def next_rewards(self, scene_id, record):
        if scene_id == WISH_LOSS:
            return [WISH_GOLD]
        if scene_id == "scene_ro5_chest_5":
            return [(record["picks"]["rare"], 1)] if "rare" in record["picks"] else []
        return [(item, 1) for item in record["offered"]]

    def rewards(self, route, scene_id, choice_id, record):
        if scene_id in WISH_BRANCHES:
            slots = {choice: slot for slot, choice in WISH_BRANCHES[scene_id]["take"]}
            if choice_id not in slots or slots[choice_id] not in record["picks"]:
                return []
            relic = record["picks"][slots[choice_id]]
            return [(relic, 1)] if relic in record["offered"] else []
        if scene_id in WISH_NEXT and choice_id == WISH_NEXT[scene_id]:
            return self.next_rewards(scene_id, record)
        return []

    def chosen(self, route, record, scene_id, choice_id):
        if scene_id == WISH_ENTER and choice_id == WISH_TRY:
            branch = record["branch"] = wish_branch(route.procedural_seed(), route.node_record_key())
            return self.scene(route, branch, record)
        if scene_id in WISH_BRANCHES and choice_id == WISH_BRANCHES[scene_id]["gamble"]:
            return route.start_throw("WISH", choice_id, f"{route.procedural_seed()}:{route.node_record_key()}")
        return None

    def settle(self, route, state, levels):
        """The scene a settled throw leads to: the winning branch when a coin of its level came up."""
        branch = next(entry for entry in WISH_BRANCHES.values() if entry["gamble"] == state["choice"])
        won = state["win"] if "win" in state else wish_won(state["choice"], levels)
        return branch["win"] if won else WISH_LOSS


# V079 choice amounts and PRTS rarity tiers for 会友. See N-N12 for scene pairings.
YAN = "choice_ro5_sacrifice1_"
YAN_SCENE = "scene_ro5_sacrifice1_"
YAN_LOCK, YAN_LOCK_UPGRADED = "rogue_5_relic_farmer_1", "rogue_5_relic_farmer_2"  # 易锁, 错易锁


def yan_swap(low, mid, high, cup, lock):
    """The results of one swap as (scene, option): by the rarity given, then of 桂花杯 and of 易锁."""
    def result(numbers, *specs):
        return f"{YAN_SCENE}{numbers[0]}", (offer(numbers[1], YAN, *specs),)

    return {
        "tiers": {
            "low": result(low, relic("low")), "mid": result(mid, relic("mid")), "high": result(high, relic("high")),
        },
        "swaps": {
            "rogue_5_relic_legacy_120": result(cup, relic("any"), relic("any")),
            YAN_LOCK: result(lock, item(YAN_LOCK_UPGRADED, 1)),
        },
    }


SACRIFICE_EVENTS = {
    "scene_ro5_sacrifice1_enter": {
        "talent": None, "pay": YAN + "1", "enter": {YAN + "5": ()},
        **yan_swap((2, 2), (3, 3), (4, 4), (6, 6), (7, 7)),
        "scenes": (
            "scene_ro5_sacrifice1_enter", *(f"{YAN_SCENE}{number}" for number in range(1, 35)),
        ),
    },
}

# 拿运气做交易: option -> (level of the three coins, scene of a success, copperEve; that of a failure is the next).
# LOCAL: no source says when it is offered; here while the box holds three coins of the level.
YAN_THROWS = {
    YAN + "8": ("HIGH", YAN_SCENE + "10", 106), YAN + "32": ("LOW", YAN_SCENE + "31", 111),
}
YAN_FAILED, YAN_THROWN = YAN_SCENE + "33", 3
# The further swaps after a 花钱 throw, by the option which hands a relic over; "back" is the scene which has it.
YAN_ROUNDS = {
    YAN + "9": {"back": YAN_SCENE + "10", **yan_swap((11, 10), (13, 12), (17, 16), (15, 14), (16, 15))},
    YAN + "11": {"back": YAN_SCENE + "12", **yan_swap((18, 17), (21, 20), (22, 21), (23, 22), (24, 23))},
    YAN + "18": {"back": YAN_SCENE + "19", **yan_swap((25, 24), (27, 25), (28, 26), (29, 27), (30, 28))},
}
YAN_PAGES = {
    YAN_SCENE + "10": (YAN + "9", YAN + "13"), YAN_SCENE + "12": (YAN + "11", YAN + "13"),
    YAN_SCENE + "19": (YAN + "18", YAN + "19"), YAN_SCENE + "31": (YAN + "29", YAN + "30"),
    YAN_FAILED: (YAN + "31",),
}
YAN_GIFTS = {YAN + "31": [("rogue_5_gold", 8)]}
YAN_CHANGE_ALL = YAN + "29"  # after a 厉钱 throw: every relic becomes another


def yan_relic_page(choice_id):
    """The page which asks for the relic to hand over."""
    return {
        "index": "e_8", "type": "SACRIFICE",
        "content": {"sacrifice": {"type": "RELIC", "cost": 0, "priceId": None, "_choiceId": choice_id}},
    }


class YanSacrifice(SacrificeNodes):
    """会友, whose throws of three coins of a kind open further swaps or the change of every relic."""

    def scene(self, route, scene_id, record):
        if scene_id in YAN_PAGES:
            choices = list(YAN_PAGES[scene_id])
            previews = {choice: YAN_GIFTS[choice] for choice in choices if choice in YAN_GIFTS}
            return node_scene(THEME, scene_id, choices, previews)
        pending = super().scene(route, scene_id, record)
        if scene_id in SACRIFICE_EVENTS:
            current, scene = route.player_data["rlv2"]["current"], pending["content"]["scene"]
            for choice, (level, _, _) in YAN_THROWS.items():
                if count_level(current, level) >= YAN_THROWN:
                    scene["choices"][choice] = 1
                    scene["choiceAdditional"][choice] = {"costs": [], "rewards": []}
        return pending

    def rewards(self, route, scene_id, choice_id, record):
        if choice_id in YAN_GIFTS:
            return YAN_GIFTS[choice_id]
        if choice_id == YAN_CHANGE_ALL:
            return self.changed_relics(route)[1]
        return super().rewards(route, scene_id, choice_id, record)

    def chosen(self, route, record, scene_id, choice_id):
        if choice_id in YAN_ROUNDS:
            return yan_relic_page(choice_id)
        if choice_id in YAN_THROWS:
            return self.throw(route, choice_id)
        if choice_id == YAN_CHANGE_ALL:
            route.give_up_relics(route.player_data["rlv2"]["current"], self.changed_relics(route)[0])
            return None
        return super().chosen(route, record, scene_id, choice_id)

    def changed_relics(self, route):
        """(slots given up, (id, 1) of as many other relics), the same until the option is taken."""
        current = route.player_data["rlv2"]["current"]
        relics = current["inventory"]["relic"]
        lost = {slot: held["id"] for slot, held in relics if self.swappable(route, held["id"]) is not None}
        pool = [
            pair for pair in available_run_relics(
                roguelike_theme(THEME), current["inventory"], grade=current["game"]["modeGrade"],
                run_progress=route.player_data.extra_save.save_obj[RUN_PROGRESS],
            ) if pair[0] not in lost.values()
        ]
        rng = Random(f"{route.procedural_seed()}:yan-change:{route.node_record_key()}")
        drawn = draw_relics(rng, pool, len(lost), economy("event.relic_rarity"))
        return list(lost), [(item_id, 1) for item_id, _ in drawn]

    def throw(self, route, choice_id):
        """The page of the throw, which opens above the first scene and leads to the scene of its result."""
        level, won, sign = YAN_THROWS[choice_id]
        current = route.player_data["rlv2"]["current"]
        page = draw_event(current, f"{route.procedural_seed()}:yan-exchange:{route.node_record_key()}")
        draw = page["content"]["drawCopper"]
        success = throw_levels(current, draw["copper"], level).count(level) >= YAN_THROWN
        draw["divineEventId"] = f"rogue_5_copperEve_{sign + (not success)}"
        route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DRAW] = {
            "kind": "EVENT", "choice": None, "scene": None, "next": won if success else YAN_FAILED,
        }
        return page

    def sacrifice(self, route, pending, choice, leave):
        pay = pending["content"]["sacrifice"]["_choiceId"]
        if pay not in YAN_ROUNDS:
            return super().sacrifice(route, pending, choice, leave)
        swap = YAN_ROUNDS[pay]
        if leave or choice in (None, ""):
            route.show_story_scene(swap["back"])
            return None
        current = route.player_data["rlv2"]["current"]
        relics = current["inventory"]["relic"]
        given = relics[choice]["id"] if isinstance(choice, str) and choice in relics else None
        tier = None if given is None else self.swappable(route, given)
        if tier is None:
            return route.refuse_node_choice()
        key = route.node_record_key()
        rng = Random(f"{route.procedural_seed()}:sacrifice:{key}:{pay}:{given}")
        del relics[choice]
        scene_id, offers = swap["swaps"][given] if given in swap["swaps"] else swap["tiers"][tier]
        picks, available = self.build_picks(route, current, offers, tier, given, rng, 0)
        if not available and given in swap["swaps"]:
            scene_id, offers = swap["tiers"][tier]
            picks, available = self.build_picks(route, current, offers, tier, given, rng, 0)
        route.node_record(self, create=True).update(
            given=given, tier=tier, result=scene_id, offers=available, picks=picks,
        )
        record_roguelike_fact(
            route.player_data, "sacrifice", floor=int(key.partition(":")[0]), itemId=given, tier=tier,
        )
        route.relic_sacrificed(current, given)
        route.show_story_scene(scene_id)
        return None


YAN_SACRIFICE = YanSacrifice()
register_season_content(THEME, YAN_SACRIFICE.kind, YAN_SACRIFICE)


YAN_WISH = SignWish()


# The rows of 岁兽残识 name no floor, so only its own scenes find them.
SKY_ROWS = {**GATE_SCENES, **{enter: row for kind in SKY_NODES for enter, row in kind.scenes.items()}}
NODES = NodeData(
    incidents={**INCIDENTS, **EVENTS, **SKY_ROWS}, rest=REST_CORNER, expedition=EXPEDITION,
    sacrifice=Sacrifice(events=SACRIFICE_EVENTS),
    wish=Wish(enter=WISH_ENTER, handler=YAN_WISH),
)
