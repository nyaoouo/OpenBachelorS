from .game import (
    RUN_PROGRESS,
    roguelike_pending,
    roguelike_theme,
    record_roguelike_fact,
)
from .challenge_map import REST
from .event_battle import NODE_BATTLE, offer_node_battle
from .extra_drop import dropped_here
from .expedition import EXPEDITION_NODES, EXPEDITION_UNCONFIRMED, HOSTED_EXPEDITION
from .incident import INCIDENT_NODES, NEXT_SCENE
from .items import apply_run_resource, immediate_costs, immediate_theme_currencies
from .nodes import (
    HOSTED_DICE, NODE_CONTENT, NodeHost, node_contents, place_end_column_node, register_node_content,
)
from .sacrifice import SACRIFICE_NODES
from .rest import SAFE_CORNER_NODES
from .side_route import CONSUMABLE_TYPES
from .wish import WISH_NODES


register_node_content("REST", SAFE_CORNER_NODES)
register_node_content("WISH", WISH_NODES)
register_node_content("SACRIFICE", SACRIFICE_NODES)
register_node_content("EXPEDITION", EXPEDITION_NODES)
register_node_content("INCIDENT", INCIDENT_NODES)


# Reward types the generic grant credits; a theme adds its own through theme_reward_types.
REWARD_TYPES = frozenset({
    "GOLD", "SHIELD", "SQUAD_CAPACITY", "HP", "HPMAX", "POPULATION", "SAN_POINT", "DICE_POINT",
    "UPGRADE_TICKET", "RECRUIT_TICKET", "RELIC", "FEATURE", "KEY_POINT", "DIVINATION_KIT",
})
COST_TYPES = frozenset({"GOLD", "HP", "POPULATION", "SAN_POINT", "DICE_POINT", "RELIC"})


class NodeSceneRoute(NodeHost):
    """Scene engine for the hosted node kinds; theme managers override the hooks below.

    Content entries are described at NODE_CONTENT. The base
    manager asks hosted_content first, so theme overrides of is_story_scene and friends never see
    scenes of a hosted node.
    """

    theme_reward_types = frozenset()
    theme_cost_types = frozenset()

    def scale_node_gain(self, current, node, item_id, count):
        """Gain actually credited for a reward of a hosted node; the default is the printed count."""
        return count

    def on_node_finished(self, current, kind):
        """Called once when the player leaves a hosted node."""

    def grant_theme_reward(self, current, reward):
        """Credit one reward whose type is in theme_reward_types."""

    def pay_theme_cost(self, current, cost):
        """Take one cost whose type is in theme_cost_types; such a cost is always payable."""

    def resolve_node_pool(self, pool_id, key):
        """Resolve a pool token to one item id, stably for the same key; plain ids pass through."""
        return pool_id

    def incident_wish_pool(self):
        """The candidates for an incident's random wish reward."""
        return ()

    def expedition_thought_pool(self):
        """The candidates for a returned expedition's random thought reward."""
        return ()

    def relic_sacrificed(self, current, item_id):
        """After a relic was handed over at a sacrifice, before its result page is shown."""

    def scout_extras(self, current, floor, inst_id):
        """An operator returns from an expedition of this floor: further [item id, count] entries of the return."""
        return []

    def cure_returned(self, current, inst_id):
        """An operator returns from an expedition: whether the theme cured him of something."""
        return False

    def node_effect(self, effect, key):
        """Run a named side effect of a chosen option; a returned pending event is shown instead of the next scene."""
        return None

    def node_record_key(self, node_id=None):
        """The key of a node of the floor the player is on, by default the current one."""
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        node_id = self.get_current_node()['index'] if node_id is None else node_id
        return f"{self.logical_floor(cursor['zone'])}:{node_id}"

    def node_record(self, content, *, create=False):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        bucket = progress.setdefault(content.bucket, {}) if create else progress.get(content.bucket, {})
        key = self.node_record_key()
        return bucket.setdefault(key, {}) if create else (bucket[key] if key in bucket else {})

    def hosted_content(self, scene_id):
        """Content of the node being visited when it hosts this scene; scenes are keyed by node, not by id."""
        player = self.player_data["rlv2"]["current"]["player"]
        if not self.player_data.is_opening or player["cursor"]["position"] is None:
            return None
        node = self.get_current_node()
        # Floors generated before the registry carry their safe corners as plain REST nodes.
        kind = self.hosted_kind(node) or ("REST" if node["type"] == REST else None)
        content = node_contents(self.theme_id).get(kind)
        return content if content is not None and content.owns(self, scene_id) else None

    def hosted_scene(self, content, scene_id):
        """The scene of a hosted node; an option the run cannot pay is shown closed."""
        pending = content.scene(self, scene_id, self.node_record(content))
        self.close_unpayable(self.player_data["rlv2"]["current"], pending)
        return pending

    def close_unpayable(self, current, pending):
        scene = pending["content"]["scene"]
        for choice, extra in scene["choiceAdditional"].items():
            if not all(self.can_pay(current, cost) for cost in extra["costs"]):
                scene["choices"][choice] = 0

    def select_hosted_choice(self):
        """Handle selectChoice for the scene of a hosted node; False when the pending scene is not one."""
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "SCENE") if self.player_data.is_opening else None
        if pending is None:
            return False
        scene_id = pending["content"]["scene"]["id"]
        content = self.hosted_content(scene_id)
        if content is None:
            return False
        self.select_hosted_scene(content, scene_id)
        return True

    def place_wish_node(self, zone, node_type, scene):
        """Place a wish scene when a floor is built. Most themes use the end column."""
        return place_end_column_node(zone, self.get_node_idx, node_type, scene)

    def hosted_dice(self):
        """Resolve a diceChoice for the dice a hosted node is waiting on; False when there is none."""
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if HOSTED_DICE not in progress or roguelike_pending(current, "DICE") is None:
            return False
        state = progress[HOSTED_DICE]
        NODE_CONTENT[state["kind"]].dice(self, state, self.request_json.get("choice"))
        return True

    def rlv2_sacrificeChoice(self):
        """Hand over a relic for the SACRIFICE pending of a hosted node; `leave` goes back to its first scene."""
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "SACRIFICE")
        node = self.get_current_node() if current["player"]["cursor"]["position"] is not None else None
        content = node_contents(self.theme_id).get("SACRIFICE")
        if pending is None or node is None or content is None or self.hosted_kind(node) != "SACRIFICE":
            return self.refuse_node_choice()
        content.sacrifice(self, pending, self.request_json.get("choice"), bool(self.request_json.get("leave")))

    def expedition_choice(self):
        """Resolve the hosted choice before calling the run's legacy expedition route."""
        if self.hosted_expedition():
            self.rlv2_hostedExpeditionChoice()
            return None
        return super().expedition_choice()

    def hosted_expedition(self):
        """Whether the pending expedition belongs to a hosted node."""
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return HOSTED_EXPEDITION in progress and roguelike_pending(current, "EXPEDITION") is not None

    def rlv2_hostedExpeditionChoice(self):
        return NODE_CONTENT["EXPEDITION"].depart(
            self, self.request_json.get("choice"), bool(self.request_json.get("leave")),
        )

    def confirm_expedition_return(self):
        """A hosted return confirmation takes precedence over the run's legacy return route."""
        if self.hosted_expedition_return():
            self.rlv2_confirmHostedExpeditionReturn()
            return None
        return super().confirm_expedition_return()

    def hosted_expedition_return(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        troop = self.player_data["rlv2"]["current"]["troop"]
        return EXPEDITION_UNCONFIRMED in progress and troop["hasExpeditionReturn"]

    def return_expedition_candle(self, current, inst_id):
        """For a returning expedition char with a saved candle marker."""

    def rlv2_confirmHostedExpeditionReturn(self):
        troop = self.player_data["rlv2"]["current"]["troop"]
        troop["expeditionReturn"] = None
        troop["hasExpeditionReturn"] = False
        del self.player_data.extra_save.save_obj[RUN_PROGRESS][EXPEDITION_UNCONFIRMED]

    def accept_battle_reward(self, current, reward):
        theme = roguelike_theme(self.theme_id)
        kind = theme["items"][reward["id"]]["type"]
        if kind in self.theme_reward_types and self.claims_extra_drop(current):
            self.grant_theme_reward(current, {"id": reward["id"], "count": reward["count"], "type": kind})
            return True
        return super().accept_battle_reward(current, reward)

    def claims_extra_drop(self, current):
        """Whether the reward group being taken came from battle_extra_drop."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        return dropped_here(progress, current, self.get_current_node(), int(self.request_json["index"]))

    def leave_node(self, *, advance_floor=False):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        previous_zone = cursor["zone"]
        super().leave_node(advance_floor=advance_floor)
        if cursor["zone"] != previous_zone:
            EXPEDITION_NODES.return_expeditions(self, self.player_data["rlv2"]["current"])

    def node_items(self, spec):
        items = roguelike_theme(self.theme_id)["items"]
        return [{"id": item_id, "count": count, "type": items[item_id]["type"]} for item_id, count in spec]

    def refuse_node_choice(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies choice")

    def can_pay(self, current, cost):
        prop, count = current["player"]["property"], cost["count"]
        kind = cost["type"]
        if kind == "GOLD":
            return prop["gold"] >= count
        if kind == "HP":
            return prop["hp"]["current"] > count
        if kind == "POPULATION":
            return prop["population"]["max"] - prop["population"]["cost"] >= count
        if kind == "SAN_POINT":
            return "san" in current["module"] and current["module"]["san"]["sanity"] >= count
        if kind == "RELIC":
            return len(self.relic_slots(current, cost["id"])) >= count
        if kind in self.theme_cost_types:
            return True
        return kind == "DICE_POINT" and "dice" in current["module"] and current["module"]["dice"]["count"] >= count

    def relic_slots(self, current, relic_id):
        return [slot for slot, relic in current["inventory"]["relic"] if relic["id"] == relic_id]

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening:
            theme = roguelike_theme(self.theme_id)
            current = self.player_data["rlv2"]["current"]
            self.pay_relic_items(current, immediate_theme_currencies(theme, item_id))
            for cost in self.node_items(immediate_costs(theme, item_id)):
                self.pay_node_cost(current, cost)
        return slot

    def pay_relic_items(self, current, paid):
        """Credit the (item id, count) pairs that relics pay outside a reward screen; returns the credited rewards."""
        credited = []
        for reward in self.node_items(paid):
            # Runs from before the lamp and the dice keep neither.
            if reward["type"] in ("SAN_POINT", "DICE_POINT") and "dice" not in current["module"]:
                continue
            self.credit_node_reward(current, reward, "relic")
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="relic",
            )
            credited.append(reward)
        return credited

    def pay_node_cost(self, current, cost):
        if cost["type"] == "SAN_POINT":
            self.adjust_run_lamp(current, -cost["count"])
        elif cost["type"] == "DICE_POINT":
            current["module"]["dice"]["count"] -= cost["count"]
        elif cost["type"] == "RELIC":
            for slot in self.relic_slots(current, cost["id"])[: cost["count"]]:
                del current["inventory"]["relic"][slot]
        elif cost["type"] in self.theme_cost_types:
            self.pay_theme_cost(current, cost)
        else:
            apply_run_resource(current["player"]["property"], cost["type"], -cost["count"])
            if cost["type"] == "HP":
                self.count_life_loss(current)

    def select_hosted_scene(self, content, scene_id):
        current = self.player_data["rlv2"]["current"]
        choice_id = self.request_json.get("choice")
        scene = self.hosted_scene(content, scene_id)["content"]["scene"]
        pending = roguelike_pending(current, "SCENE")["content"]["scene"]
        if (
            choice_id not in scene["choices"] or not scene["choices"][choice_id]
            or choice_id not in pending["choices"] or not pending["choices"][choice_id]
        ):
            return self.refuse_node_choice()

        choice = roguelike_theme(self.theme_id)["choices"][choice_id]
        record = self.node_record(content)
        costs = self.node_items(content.costs(self, scene_id, choice_id, record))
        rewards = self.node_items(content.rewards(self, scene_id, choice_id, record))
        known = REWARD_TYPES | self.theme_reward_types
        if (
            any(reward["type"] not in known for reward in rewards)
            or any(
                cost["type"] not in COST_TYPES | self.theme_cost_types or not self.can_pay(current, cost)
                for cost in costs
            )
        ):
            return self.refuse_node_choice()

        follow = content.chosen(self, self.node_record(content, create=True), scene_id, choice_id)
        node = self.get_current_node()
        for cost in costs:
            self.pay_node_cost(current, cost)
        for reward in rewards:
            self.grant_node_reward(current, node, reward, content.kind.lower())
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="scene",
            )
        for cost in costs:
            if cost["type"] == "HP":
                record_roguelike_fact(
                    self.player_data, "item_cost", itemId=cost["id"], count=cost["count"], source="scene",
                )
        paid = sum(cost["count"] for cost in costs if cost["type"] == "GOLD")
        self.record_node_fact(
            "choice_resolve", sceneId=scene_id, choiceId=choice_id, **({"goldCost": paid} if paid else {}),
        )
        self.response["items"] = rewards
        if follow is not None and follow["type"] == NEXT_SCENE:
            self.show_story_scene(follow["sceneId"])
            return
        if follow is not None and follow["type"] == NODE_BATTLE:
            self.on_node_finished(current, content.kind)
            offer_node_battle(self, current, follow["stageId"])
            return
        if follow is not None:
            player = current["player"]
            player["state"] = "PENDING"
            # A hosted event keeps the scene below it: the client opens the event only while the scene is still pending.
            player["pending"] = [follow] if follow["type"] == "SCENE" else [follow, *player["pending"].copy()]
            return
        if choice["nextSceneId"] is not None:
            self.show_story_scene(choice["nextSceneId"])
            return

        self.on_node_finished(current, content.kind)
        self.finish_story_scene()

    def grant_node_reward(self, current, node, reward, source):
        """Credit one scene reward and write the amount actually credited back into it."""
        reward["count"] = self.scale_node_gain(current, node, reward["id"], reward["count"])
        self.credit_node_reward(current, reward, source)

    def credit_node_reward(self, current, reward, source):
        kind = reward["type"]
        if kind in self.theme_reward_types:
            self.grant_theme_reward(current, reward)
        elif kind == "SAN_POINT":
            reward["count"] = self.adjust_run_lamp(current, reward["count"])
        elif kind == "DICE_POINT":
            current["module"]["dice"]["count"] += reward["count"]
        elif kind in CONSUMABLE_TYPES:
            consumable = current["inventory"]["consumable"]
            consumable[reward["id"]] = (consumable[reward["id"]] if reward["id"] in consumable else 0) + reward["count"]
        elif kind in ("UPGRADE_TICKET", "RECRUIT_TICKET"):
            for _ in range(reward["count"]):
                self.add_run_ticket(reward["id"], source)
        elif kind in ("RELIC", "FEATURE"):
            for _ in range(reward["count"]):
                self.add_run_relic(reward["id"])
        else:
            apply_run_resource(
                current["player"]["property"], kind, reward["count"], hp_cap=self.life_capped,
            )
