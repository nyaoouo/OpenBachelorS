from random import Random

from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_items import apply_run_resource
from .opening_roguelike_nodes import NODE_KINDS, node_scene, place_node
from .opening_roguelike_route import MAX_ROWS


REST = "scene_ro6_rest_"
WISH = "scene_ro6_wish_"
SACRIFICE = "scene_ro6_sacrifice1_"
ENTRIES = {REST + "enter": "REST", WISH + "enter": "WISH", SACRIFICE + "enter": "SACRIFICE"}
REST_REWARDS = {
    1: ("rogue_6_hpmax", 3),
    2: ("rogue_6_squad_capacity", 1),
    3: ("rogue_6_population", 3),
    4: ("rogue_6_upgrade_ticket_all", 1),
    5: ("rogue_6_ap", 2),
    6: ("rogue_6_max_weight", 1),
}
GOLD = "rogue_6_gold"
RARITIES = ("NORMAL", "RARE", "SUPER_RARE")
LEAVE = "choice_leave"
PAY_RELIC = "choice_ro6_sacrifice1_1"
REFRESH = "choice_ro6_wish_3"


class BlackflowEventMixin:
    def blackflow_events_enabled(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        rules = progress.get(BLACKFLOW_RULES, {})
        return rules.get("layoutVersion") == 2 and rules.get("eventNodes") == 1

    def place_blackflow_event_nodes(self, zone, floor):
        entry = {2: REST + "enter", 3: WISH + "enter", 4: SACRIFICE + "enter", 5: REST + "enter"}.get(floor)
        if entry is None or not self.blackflow_events_enabled() or zone["id"] != f"zone_{floor}":
            return
        nodes = zone["nodes"]
        for column in (2, 3, 1):
            parent = nodes.get(self.get_node_idx(column - 1, 0))
            sibling = nodes.get(self.get_node_idx(column, 0))
            if parent is None or sibling is None or sibling["pos"] not in parent["next"]:
                continue
            if "realContent" in sibling or "zone_end" in sibling:
                continue
            for row in range(1, MAX_ROWS):
                node = place_node(zone, self.get_node_idx, column, row, NODE_KINDS[ENTRIES[entry]], entry,
                                  parent, sibling)
                if node is not None:
                    if "visibility" in sibling:
                        node["visibility"] = sibling["visibility"]
                    return

    def blackflow_event_entry(self, node):
        if not self.blackflow_events_enabled() or "realContent" not in node or "scene" not in node["realContent"]:
            return None
        scene = node["realContent"]["scene"]
        if scene in ENTRIES and node["type"] == NODE_KINDS[ENTRIES[scene]]:
            return scene

    def node_type_name(self, node):
        entry = self.blackflow_event_entry(node)
        return ENTRIES[entry] if entry is not None else super().node_type_name(node)

    def blackflow_event_record(self, current, node):
        key = f"{current['player']['cursor']['zone']}:{node['index']}"
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        return key, progress.setdefault("blackflowEventNodes", {}).setdefault(key, {})

    def blackflow_wish_offers(self, current, key, refreshed):
        pool = sorted(self.blackflow_relic_candidates(current))
        rng = Random(f"{self.procedural_seed()}:{key}:wish:{refreshed}")
        normal = [item for item, rarity in pool if rarity == "NORMAL"]
        high = [item for item, rarity in pool if rarity in RARITIES[1:]]
        if refreshed:
            picks = rng.sample(high, min(2, len(high)))
            return dict(zip((4, 5), picks + rng.sample(normal, min(2 - len(picks), len(normal)))))
        pool = normal if len(normal) >= 2 else normal + high
        return dict(zip((1, 2), rng.sample(pool, min(2, len(pool)))))

    def show_blackflow_event(self, current, scene, options=(), rewards=None, costs=None):
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [node_scene(self.theme_id, scene, options or [LEAVE], rewards, costs)]

    def show_blackflow_wish(self, current, key, record, refreshed):
        picks = self.blackflow_wish_offers(current, key, refreshed)
        rewards = {f"choice_ro6_wish_{number}": [[item, 1]] for number, item in picks.items()}
        record["rewards"] = rewards
        can_refresh = not refreshed and current["player"]["property"]["gold"] >= 4 and any(
            rarity in RARITIES[1:] for _, rarity in self.blackflow_relic_candidates(current)
        )
        costs = {REFRESH: [(GOLD, 4)]} if can_refresh else {}
        self.show_blackflow_event(current, WISH + ("2" if refreshed else "enter"), [*rewards, *costs], rewards, costs)

    def enter_blackflow_event(self, current, node):
        scene = self.blackflow_event_entry(node)
        if scene is None:
            return False
        key, record = self.blackflow_event_record(current, node)
        if record.get("done"):
            return True
        if scene == WISH + "enter":
            self.show_blackflow_wish(current, key, record, False)
        elif scene == REST + "enter":
            rng = Random(f"{self.procedural_seed()}:{key}:rest")
            numbers = sorted(rng.sample(list(REST_REWARDS), 3))
            rewards = {f"choice_ro6_rest_{number}": [REST_REWARDS[number]] for number in numbers}
            record["rewards"] = rewards
            self.show_blackflow_event(current, scene, list(rewards), rewards)
        else:
            self.show_blackflow_event(current, scene, (PAY_RELIC, "choice_ro6_sacrifice1_5"))
        return True

    def grant_blackflow_event_reward(self, current, item, count):
        kind = opening_roguelike_theme(self.theme_id)["items"][item]["type"]
        if kind == "RELIC":
            self.add_run_relic(item)
        elif kind == "UPGRADE_TICKET":
            self.add_run_ticket(item, "rest")
        elif kind == "SPECIAL_ZONE_AP":
            current["module"]["gridZone"]["stepRemain"] += count
            current["module"]["gridZone"]["needConfirmStepZero"] = False
        elif kind == "MAX_WEIGHT":
            current["module"]["scrap"]["limit"] += count
        else:
            apply_run_resource(current["player"]["property"], kind, count)
        record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item, count=count, source="scene")
        return {"id": item, "count": count, "type": kind}

    def refuse_blackflow_event(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies choice")

    def select_blackflow_event(self, current, pending, choice_id):
        player = current["player"]
        if not self.blackflow_events_enabled() or player["cursor"]["position"] is None:
            return False
        node = self.get_current_node()
        entry = self.blackflow_event_entry(node)
        if entry is None:
            return False
        key, record = self.blackflow_event_record(current, node)
        if not isinstance(choice_id, str):
            self.refuse_blackflow_event()
            return True
        receipt = record.get("receipt")
        if receipt and receipt["choice"] == choice_id and any(
            event["type"] == "SCENE" and event["content"]["scene"]["id"] == receipt["next"]
            for event in player["pending"].copy()
        ):
            self.response["items"] = receipt["items"]
            self.replay_player_pending(player, player["cursor"]["position"].copy())
            self.replay_entry_grants(current)
            return True
        if pending is None:
            self.refuse_blackflow_event()
            return True
        scene = pending["content"]["scene"]
        if not scene["id"].startswith(entry.removesuffix("enter")):
            return False
        if choice_id not in scene["choices"] or not scene["choices"][choice_id]:
            self.refuse_blackflow_event()
            return True
        self.response["items"] = []
        fact = {}
        if choice_id == REFRESH:
            prop = player["property"]
            if prop["gold"] < 4 or record.get("refreshed"):
                self.refuse_blackflow_event()
                return True
            self.show_blackflow_wish(current, key, record, True)
            prop["gold"] -= 4
            record["refreshed"] = True
            fact["goldCost"] = 4
        elif choice_id == PAY_RELIC:
            player["pending"] = [{
                "index": "e_8", "type": "SACRIFICE",
                "content": {"sacrifice": {"type": "RELIC", "cost": 0, "priceId": None, "_choiceId": choice_id}},
            }, *player["pending"].copy()]
            return True
        elif choice_id == LEAVE:
            record["done"] = True
            self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice_id)
            self.finish_opening_scene()
            return True
        else:
            for item, count in record.get("rewards", {}).get(choice_id, ()):
                self.response["items"].append(self.grant_blackflow_event_reward(current, item, count))
            target = opening_roguelike_theme(self.theme_id)["choices"][choice_id]["nextSceneId"]
            self.show_blackflow_event(current, target)
        next_scene = opening_roguelike_pending(current, "SCENE")["content"]["scene"]["id"]
        record["receipt"] = {"choice": choice_id, "next": next_scene, "items": self.response["items"]}
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=choice_id, **fact)
        return True

    def rlv2_sacrificeChoice(self):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        node = self.get_current_node() if player["cursor"]["position"] is not None else {}
        pending = opening_roguelike_pending(current, "SACRIFICE")
        choice = self.request_json.get("choice")
        if self.blackflow_event_entry(node) != SACRIFICE + "enter":
            return self.refuse_blackflow_event()
        key, record = self.blackflow_event_record(current, node)
        if pending is None:
            scene = opening_roguelike_pending(current, "SCENE")
            if (
                scene is not None and isinstance(choice, str) and choice == record.get("gaveSlot")
                and scene["content"]["scene"]["id"] == record.get("offerScene")
            ):
                self.replay_player_pending(player, player["cursor"]["position"].copy())
                deleted = {"rlv2": {"current": {"inventory": {"relic": [choice]}}}}
                return self.movement_response(deleted=deleted)
            return self.refuse_blackflow_event()
        if self.request_json.get("leave") or choice in (None, ""):
            self.enter_blackflow_event(current, node)
            return None
        relics = current["inventory"]["relic"]
        if not isinstance(choice, str) or choice not in relics:
            return self.refuse_blackflow_event()
        item = relics[choice]["id"]
        source = opening_roguelike_theme(self.theme_id)["items"][item]
        rarity = "NORMAL" if source["subType"] == "CURSE" else source["rarity"]
        if source["type"] != "RELIC" or not source["canSacrifice"] or rarity not in RARITIES:
            return self.refuse_blackflow_event()
        candidates = sorted(candidate for candidate, tier in self.blackflow_relic_candidates(current) if tier == rarity)
        if not candidates:
            return self.refuse_blackflow_event()
        number = 2 + RARITIES.index(rarity)
        rng = Random(f"{self.procedural_seed()}:{key}:sacrifice:{item}")
        offer = f"choice_ro6_sacrifice1_{number}"
        rewards = {offer: [[rng.choice(candidates), 1]]}
        target = SACRIFICE + str(number)
        del relics[choice]
        record.update(rewards=rewards, gaveSlot=choice, offerScene=target)
        self.record_node_fact("sacrifice", itemId=item, tier=rarity)
        self.show_blackflow_event(current, target, [offer], rewards)
        return None
