from random import Random

from .opening_roguelike import RUN_PROGRESS, opening_roguelike_pending, opening_roguelike_theme
from .opening_roguelike_items import available_run_relics
from .opening_roguelike_nodes import NODE_KINDS, node_scene, normal_run, place_end_column_node
from .opening_roguelike_wish import LEAVE, THEME_WISH, WISH_NODES, owned_relics
from .opening_roguelike_yan_copper import (
    DRAW_DIVINATIONS,
    grant_yan_draw_squad_rewards,
    yan_bag_has_level,
    yan_draw_event,
    yan_drawn_levels,
    yan_throw_levels,
)
from .opening_roguelike_yan_stash import (
    POOL_TICKETS,
    STASH_KEY,
    STASH_LIMIT_KEY,
    TICKET_PREFIX,
    yan_floor_stash_grants,
)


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
WISH_FLOOR = 2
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


def wish_won(gamble, levels):
    """Whether a throw holds the coin level that wins this 相会 gamble."""
    return next(entry for entry in WISH_BRANCHES.values() if entry["gamble"] == gamble)["coin"] in levels


def wish_branch(seed, node_key):
    """The scene (花钱 or 厉钱 variant) a 相会 node shows after the first option."""
    return Random(f"{seed}:wish-branch:{node_key}:yan").choice(sorted(WISH_BRANCHES))


class YanNodeHooks:
    """Yan side of the node host: ticket pools, stash effects and the coin throws of hosted events."""

    def resolve_node_pool(self, pool_id, key):
        if pool_id not in POOL_TICKETS:
            return super().resolve_node_pool(pool_id, key)
        return Random(key).choice([f"{TICKET_PREFIX}{suffix}" for suffix in POOL_TICKETS[pool_id]])

    def node_effect(self, effect, key):
        if effect == "throw":
            return self.yan_start_throw("INCIDENT", None, key)
        current = self.player_data["rlv2"]["current"]
        if effect == "stash_limit_up":
            state = self.yan_stash_state()
            state["limitBonus"] = (state["limitBonus"] if "limitBonus" in state else 0) + 1
            self.yan_ensure_stash()
            return None
        entries = self.yan_stash_entries(current)
        if effect == "stash_top_up":
            kept, count = entries, max(0, current["inventory"][STASH_LIMIT_KEY] - len(entries))
        elif effect == "stash_reroll":
            kept, count = [], len(entries)
        else:
            return super().node_effect(effect, key)
        granted = yan_floor_stash_grants(
            opening_roguelike_theme(THEME), [(STASH_POOL, count)], count, Random(key),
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
            stored = opening_roguelike_pending(current, "SCENE")["content"]["scene"]
            if LEAVE in stored["choices"] and stored["choices"][LEAVE]:
                self.record_node_fact("choice_resolve", sceneId=scene_id, choiceId=LEAVE)
                self.response["items"] = []
                self.on_node_finished(current, content.kind)
                return self.finish_opening_scene()
        return super().select_hosted_scene(content, scene_id)

    def yan_start_throw(self, kind, choice, key):
        """The DRAW_COPPER event of a hosted coin throw; the coins are only read, never marked drawn."""
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        state = progress[HOSTED_DRAW] = {"kind": kind, "choice": choice, "scene": None}
        event = yan_draw_event(current, f"{key}:throw")
        draw = event["content"]["drawCopper"]
        draw["divineEventId"] = self.yan_throw_divine(
            state, draw["divineEventId"], yan_throw_levels(current, draw["copper"]),
        )
        return event

    def yan_throw_divine(self, state, divine_id, levels):
        """Store the outcome of a throw on its state; returns the EVENT divination id that shows it."""
        if state["kind"] == "INCIDENT":
            state["level"] = DIVINATION_LEVELS[divine_id]
            return TICKET_THROW_DIVINE[state["level"]]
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
        pending = opening_roguelike_pending(current, "DRAW_COPPER")
        if pending is None:
            return False
        levels = yan_drawn_levels(current, pending)
        if state["kind"] == "INCIDENT":
            divine_id = pending["content"]["drawCopper"]["divineEventId"]
            scene = TICKET_THROW_SCENES[state["level"] if "level" in state else DIVINATION_LEVELS[divine_id]]
        elif "next" in state:
            scene = state["next"]
        else:
            scene = THEME_WISH[THEME].settle(self, state, levels)
        state["scene"] = scene
        gained = grant_yan_draw_squad_rewards(current, levels.count("HIGH"))
        self.response["items"] = gained
        for reward in gained:
            self.yan_record_item("item_gain", reward["id"], reward["count"], "yan_copper")
        self.record_node_fact(
            "yan_copper_throw", copper=pending["content"]["drawCopper"]["copper"].copy(), sceneId=scene,
        )
        self.show_opening_scene(scene)
        return True


class YanWish:
    """相会: pick a sign token, or throw the coins for all of them (花钱) or a rarer one (厉钱)."""

    def content(self, route):
        return route.theme_id == THEME and normal_run(route)

    def owns(self, route, scene_id):
        return self.content(route) and scene_id in WISH_SCENES

    def enter_scene(self, route, rng):
        return WISH_ENTER if self.content(route) else None

    def place(self, route, zone, floor):
        if not self.content(route) or floor != WISH_FLOOR or zone["id"] != f"zone_{floor}":
            return []
        node = place_end_column_node(zone, route.get_node_idx, NODE_KINDS["WISH"], WISH_ENTER)
        return [node["index"]] if node is not None else []

    def picks(self, route, record):
        """Left, right, hidden and rarer relics, fixed when the node first needs them."""
        if "picks" in record:
            return record["picks"]
        current = route.player_data["rlv2"]["current"]
        floor, node_id = route.node_record_key().split(":")
        rng = Random(f"{route.procedural_seed()}:wish:{floor}:{node_id}:yan")
        pool = available_run_relics(
            opening_roguelike_theme(THEME), current["inventory"], grade=current["game"]["modeGrade"],
        )
        picks = {}
        for slot in ("left", "right", "hidden", "rare"):
            candidates = [item for item, rarity in pool if slot != "rare" or rarity != "NORMAL"] or [
                item for item, _ in pool
            ]
            if candidates:
                picks[slot] = rng.choice(candidates)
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
            if not yan_bag_has_level(route.player_data["rlv2"]["current"], branch["coin"]):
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
            return route.yan_start_throw("WISH", choice_id, f"{route.procedural_seed()}:{route.node_record_key()}")
        return None

    def settle(self, route, state, levels):
        """The scene a settled throw leads to: the winning branch when a coin of its level came up."""
        branch = next(entry for entry in WISH_BRANCHES.values() if entry["gamble"] == state["choice"])
        won = state["win"] if "win" in state else wish_won(state["choice"], levels)
        return branch["win"] if won else WISH_LOSS


THEME_WISH[THEME] = YanWish()
