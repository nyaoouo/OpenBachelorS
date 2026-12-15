from random import Random

from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .opening_roguelike_blackflow import BLACKFLOW_LIGHT, BLACKFLOW_RULES, BLACKFLOW_SCENE, BLACKFLOW_SCOUT
from .opening_roguelike_blackflow_employ import EMPLOY, EMPLOY_KIND
from .opening_roguelike_blackflow_seeds import BLACKFLOW_SCRAP_SHOP
from .opening_roguelike_blackflow_vision import blackflow_fog_visibility
from .opening_roguelike_items import apply_run_resource
from .opening_roguelike_meta import has_opening_blackflow_life_game_node
from .opening_roguelike_map import GRID_EMPTY
from .opening_roguelike_nodes import NODE_HOSTS, NODE_KINDS, node_scene, place_node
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
FIRST_RELIC_OFFERS = {f"choice_ro6_sacrifice1_{number}" for number in (2, 3, 4)}
PAY_RELIC_AGAIN = "choice_ro6_sacrifice1_6"
SECOND_RELIC_OFFERS = {f"choice_ro6_sacrifice1_{number}" for number in (7, 8, 9)}
STOP_RELIC_EXCHANGE = "choice_ro6_sacrifice1_10"
BLACKFLOW_PALM = "rogue_6_outbuff_32"
BLACKFLOW_SACRIFICE_CONTINUATION = "sacrificeContinuation"
REFRESH = "choice_ro6_wish_3"
SPECIAL_WALK_INCIDENTS = {"scene_ro6_bomb1_enter", "scene_ro6_normal1_enter", "scene_ro6_normal3_enter"}
SANDBOX_SCENES = {BLACKFLOW_SCENE, "scene_ro6_end1_enter"}


class BlackflowEventMixin:
    _sacrifice_reserved_relic_slots = ()

    def get_next_relic_id(self):
        if not self._sacrifice_reserved_relic_slots:
            return super().get_next_relic_id()
        relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
        number = 0
        while f"r_{number}" in relics or f"r_{number}" in self._sacrifice_reserved_relic_slots:
            number += 1
        return f"r_{number}"

    def blackflow_events_enabled(self):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        rules = progress.get(BLACKFLOW_RULES, {})
        return rules.get("layoutVersion") == 2 and rules.get("eventNodes") == 1

    def place_blackflow_event_nodes(self, zone, floor):
        entry = {2: REST + "enter", 3: WISH + "enter", 4: SACRIFICE + "enter", 5: REST + "enter"}.get(floor)
        if entry is None or not self.blackflow_events_enabled() or zone["id"] != f"zone_{floor}":
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        foot_version = progress[BLACKFLOW_RULES].get("eventFootVersion")
        if foot_version in (3, 4):
            self.place_blackflow_optional_walk(zone, entry, progress)
            if foot_version == 4:
                self.place_blackflow_special_walk(zone, floor)
            return
        if foot_version in (1, 2):
            self.place_blackflow_foot_event(zone["nodes"], entry)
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

    def place_blackflow_optional_walk(self, zone, entry, progress):
        nodes = zone["nodes"]
        shop, passage, end = (nodes[self.get_node_idx(x, 0)] for x in (2, 3, 4))
        optional = {}
        optional_types = (BLACKFLOW_LIGHT, EMPLOY, BLACKFLOW_SCRAP_SHOP)
        for key, node in list(nodes.items()):
            if node["type"] in optional_types:
                optional[node["type"]] = nodes.pop(key)

        previous_positions = [node["pos"] for node in optional.values()]
        for node in nodes.values():
            node["next"] = [position for position in node["next"] if position not in previous_positions]

        # Reserve row one without rerolling the optional battles or overlapping the informant.
        for x in (1, 2, 3):
            source = self.get_node_idx(x, 1)
            if source not in nodes:
                continue
            second_row = self.get_node_idx(x, 2)
            if "stage" in nodes[source] and second_row in nodes:
                spare_column = x if self.get_node_idx(x, 3) not in nodes else 2
                self.relocate_blackflow_walk_node(nodes, second_row, {"x": spare_column, "y": 3})
            new_x, new_y = next(
                (column, row) for column, row in ((x, 2), (x, 3), (2, 3))
                if self.get_node_idx(column, row) not in nodes
            )
            self.relocate_blackflow_walk_node(nodes, source, {"x": new_x, "y": new_y})

        # Each strip has a shared empty cell. Every event can rejoin the main route without visiting another event.
        light = {"x": 1, "y": -1}
        north = {"x": 2, "y": -1}
        merchant = {"x": 3, "y": -1}
        scene = {"x": 1, "y": 1}
        south = {"x": 2, "y": 1}
        employ = {"x": 3, "y": 1}
        empty = {"type": GRID_EMPTY}
        scene_node = {"type": NODE_KINDS[ENTRIES[entry]], "realContent": {"scene": entry}}
        near = nodes[self.get_node_idx(1, 0)]
        # The older graph treats some vertical edges as two-way and ignores upward links on the positive strip.
        cells = (
            (light, optional[BLACKFLOW_LIGHT], [near["pos"], north]),
            (north, empty, [shop["pos"], merchant]),
            (merchant, optional.get(BLACKFLOW_SCRAP_SHOP, empty), [passage["pos"], end["pos"]]),
            (scene, scene_node, [south]),
            (south, empty, [shop["pos"], employ]),
            (employ, optional[EMPLOY], [passage["pos"], end["pos"]]),
        )
        for position, source, following in cells:
            key = self.get_node_idx(position["x"], position["y"])
            node = {**source, "index": key, "pos": position, "next": following}
            if "visibility" in passage and "visibility" not in node:
                node["visibility"] = blackflow_fog_visibility(node, GRID_EMPTY)
            nodes[key] = node

        near["next"].extend((light, scene))
        shop["next"].extend((north, south))
        zone_key = str(zone["index"])
        employ_seed = optional[EMPLOY]["index"]
        progress[BLACKFLOW_RULES].setdefault("employSeedNodes", {})[zone_key] = employ_seed
        hosts = progress[NODE_HOSTS][zone_key]
        hosts.pop(employ_seed)
        hosts[self.get_node_idx(3, 1)] = EMPLOY_KIND

    def place_blackflow_special_walk(self, zone, floor):
        nodes = zone["nodes"]
        passage = nodes[self.get_node_idx(3, 0)]

        def node_at(x, y):
            return nodes[self.get_node_idx(x, y)]

        def detach(key):
            node = nodes.pop(key)
            for other in nodes.values():
                other["next"] = [step for step in other["next"] if step != node["pos"]]
            return node

        def place(position, node, following=()):
            x, y = position
            key = self.get_node_idx(x, y)
            placed = {**node, "index": key, "pos": {"x": x, "y": y}, "next": list(following)}
            if "visibility" in passage and "visibility" not in placed:
                placed["visibility"] = blackflow_fog_visibility(placed, GRID_EMPTY)
            nodes[key] = placed

        def link(start, end):
            following = node_at(*start)["next"]
            target = node_at(*end)["pos"]
            if target not in following:
                following.append(target)

        scout_key = self.get_node_idx(0, 1)
        if nodes.get(scout_key, {}).get("realContent", {}).get("scene") == BLACKFLOW_SCOUT:
            scout = detach(scout_key)
            light, passage_to_shop = node_at(1, -1), node_at(2, -1)
            # The scout joins the branch after the first fight. The shop still gives
            # walkers independent access to the light after it moves one column.
            place((1, -1), scout, light["next"])
            place((2, -1), light, passage_to_shop["next"])

        incidents = sorted(
            (node["realContent"]["scene"], key) for key, node in nodes.items()
            if node.get("realContent", {}).get("scene") in SPECIAL_WALK_INCIDENTS
        )
        for index, (_, key) in enumerate(incidents):
            event = detach(key)
            if index == 0:
                place((2, 1), event, node_at(2, 1)["next"])
                link((2, 1), (3, 0))
            elif node_at(2, -1)["type"] == GRID_EMPTY:
                place((2, -1), event, node_at(2, -1)["next"])
            else:
                # Both connector cells are in use. Rejoin the road beside the exit.
                place((4, 1), event)
                link((3, 0), (3, 1))
                link((3, 1), (4, 1))
                link((4, 1), (4, 0))
                # These forward links are also visible to the older planner.
                link((3, 0), (4, 1))
                if floor != 3:
                    place((5, 0), {"type": GRID_EMPTY})
                    link((5, 0), (4, 0))
                link((4, 1), (5, 0))

        if floor != 5:
            return
        sandboxes = [
            key for key, node in nodes.items() if node.get("realContent", {}).get("scene") in SANDBOX_SCENES
        ]
        if not sandboxes:
            return
        original_sandboxes = [detach(key) for key in sorted(sandboxes)]
        # Use the southern branch for all three choices. The northern route and
        # its reserved resident site keep their original approaches.
        for x in (1, 2, 3):
            key = self.get_node_idx(x, 2)
            if key in nodes:
                column = next(
                    column for column in (x, 4, 5, 2, 3, 1) if self.get_node_idx(column, 3) not in nodes
                )
                self.relocate_blackflow_walk_node(nodes, key, {"x": column, "y": 3})
        positions = ((2, 2), (4, 2), (5, 1))
        for position, node in zip(positions, original_sandboxes):
            place(position, node)
        for position in positions:
            # Each pair stays connected for explicit revisits. None are orthogonal
            # neighbours, so the current walk planner uses the separate paths.
            link((3, 0), position)
            for other in positions:
                if other != position:
                    link(position, other)

        for position in ((1, 2), (3, 2), (4, 1), (5, 0)):
            place(position, {"type": GRID_EMPTY})
        routes = (
            ((1, 1), (1, 2), (2, 2), (2, 1)),
            ((3, 0), (3, 1), (3, 2), (4, 2), (4, 1), (4, 0)),
            ((3, 1), (4, 1), (5, 1), (5, 0), (4, 0)),
        )
        for route in routes:
            for start, end in zip(route, route[1:]):
                link(start, end)
        link((3, 1), (3, 0))

        # Keep a forward-column exit visible to the older graph on each path.
        for start, end in (
            ((2, 2), (4, 0)), ((3, 2), (4, 0)), ((4, 1), (5, 0)),
            ((4, 2), (5, 0)), ((5, 1), (4, 0)),
        ):
            link(start, end)

    def relocate_blackflow_walk_node(self, nodes, source, position):
        node = nodes.pop(source)
        for other in nodes.values():
            other["next"] = [position if following == node["pos"] else following for following in other["next"]]
        target = self.get_node_idx(position["x"], position["y"])
        if position["x"] != node["pos"]["x"]:
            # Keep the displaced incident's exit visible in the older graph.
            node["next"].append(nodes[self.get_node_idx(3, 0)]["pos"])
        nodes[target] = {**node, "index": target, "pos": position}

    def place_blackflow_foot_event(self, nodes, entry):
        shop = nodes[self.get_node_idx(2, 0)]
        passage = nodes[self.get_node_idx(3, 0)]
        end = nodes[self.get_node_idx(4, 0)]
        event_key = self.get_node_idx(2, -1)
        approach_key = self.get_node_idx(3, -1)
        event_pos = {"x": 2, "y": -1}
        approach_pos = {"x": 3, "y": -1}
        event = {
            "index": event_key, "pos": event_pos, "next": [shop["pos"], approach_pos],
            "type": NODE_KINDS[ENTRIES[entry]], "realContent": {"scene": entry},
        }
        approach = {
            "index": approach_key, "pos": approach_pos, "type": GRID_EMPTY,
            # The older graph also exposes the return edge from the passage to this cell.
            "next": [passage["pos"], end["pos"]],
        }
        if "visibility" in passage:
            event["visibility"] = blackflow_fog_visibility(event, GRID_EMPTY)
            approach["visibility"] = blackflow_fog_visibility(approach, GRID_EMPTY)
        nodes[event_key] = event
        nodes[approach_key] = approach
        shop["next"].append(event_pos)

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

    def blackflow_event_seed_key(self, key):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        if progress[BLACKFLOW_RULES].get("eventFootVersion") in (3, 4):
            return f"{key.split(':', 1)[0]}:199"
        return key

    def blackflow_wish_offers(self, current, key, refreshed):
        pool = sorted(self.blackflow_relic_candidates(current))
        seed_key = self.blackflow_event_seed_key(key)
        rng = Random(f"{self.procedural_seed()}:{seed_key}:wish:{refreshed}")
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
            seed_key = self.blackflow_event_seed_key(key)
            rng = Random(f"{self.procedural_seed()}:{seed_key}:rest")
            numbers = sorted(rng.sample(list(REST_REWARDS), 3))
            rewards = {f"choice_ro6_rest_{number}": [REST_REWARDS[number]] for number in numbers}
            record["rewards"] = rewards
            self.show_blackflow_event(current, scene, list(rewards), rewards)
        else:
            self.show_blackflow_event(current, scene, (PAY_RELIC, "choice_ro6_sacrifice1_5"))
        return True

    def blackflow_sacrifice_has_palm(self):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        return (
            progress[BLACKFLOW_RULES].get(BLACKFLOW_SACRIFICE_CONTINUATION) == 1
            and has_opening_blackflow_life_game_node(progress, BLACKFLOW_PALM)
        )

    def show_blackflow_relic_continuation(self, current):
        self.show_blackflow_event(current, SACRIFICE + "1", (PAY_RELIC_AGAIN, STOP_RELIC_EXCHANGE))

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
            sacrifice = opening_roguelike_pending(current, "SACRIFICE")
            if (
                choice_id == PAY_RELIC_AGAIN and sacrifice is not None
                and sacrifice["content"]["sacrifice"]["_choiceId"] == choice_id
            ):
                self.response["items"] = []
                self.replay_player_pending(player, player["cursor"]["position"].copy())
                return True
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
        elif choice_id in (PAY_RELIC, PAY_RELIC_AGAIN):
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
            continue_relic_exchange = choice_id in FIRST_RELIC_OFFERS and self.blackflow_sacrifice_has_palm()
            if continue_relic_exchange or choice_id in SECOND_RELIC_OFFERS:
                # A delayed confirmation identifies only its slot, even after a reward has arrived.
                self._sacrifice_reserved_relic_slots = (record["gaveSlot"], record.get("gaveSecondSlot"))
            try:
                for item, count in record.get("rewards", {}).get(choice_id, ()):
                    self.response["items"].append(self.grant_blackflow_event_reward(current, item, count))
            finally:
                self._sacrifice_reserved_relic_slots = ()
            if continue_relic_exchange:
                self.show_blackflow_relic_continuation(current)
            else:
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
            offer_slot = record.get("gaveSecondSlot", record.get("gaveSlot"))
            if (
                scene is not None and isinstance(choice, str) and choice == offer_slot
                and scene["content"]["scene"]["id"] == record.get("offerScene")
            ):
                self.replay_player_pending(player, player["cursor"]["position"].copy())
                deleted = {"rlv2": {"current": {"inventory": {"relic": [choice]}}}}
                return self.movement_response(deleted=deleted)
            return self.refuse_blackflow_event()
        second = pending["content"]["sacrifice"]["_choiceId"] == PAY_RELIC_AGAIN
        if self.request_json.get("leave") or choice in (None, ""):
            if second:
                self.show_blackflow_relic_continuation(current)
            else:
                self.enter_blackflow_event(current, node)
            return None
        relics = current["inventory"]["relic"]
        if not isinstance(choice, str) or choice not in relics or (second and choice == record.get("gaveSlot")):
            return self.refuse_blackflow_event()
        item = relics[choice]["id"]
        source = opening_roguelike_theme(self.theme_id)["items"][item]
        rarity = "NORMAL" if source["subType"] == "CURSE" else source["rarity"]
        if source["type"] != "RELIC" or not source["canSacrifice"] or rarity not in RARITIES:
            return self.refuse_blackflow_event()
        candidates = sorted(candidate for candidate, tier in self.blackflow_relic_candidates(current) if tier == rarity)
        if not candidates:
            return self.refuse_blackflow_event()
        tier = RARITIES.index(rarity)
        seed = f"{self.procedural_seed()}:{key}:sacrifice:{item}"
        rng = Random(f"{seed}:second" if second else seed)
        offer = f"choice_ro6_sacrifice1_{tier + (7 if second else 2)}"
        rewards = {offer: [[rng.choice(candidates), 1]]}
        target = SACRIFICE + str(tier + (6 if second else 2))
        del relics[choice]
        record.update(rewards=rewards, offerScene=target)
        record["gaveSecondSlot" if second else "gaveSlot"] = choice
        self.record_node_fact("sacrifice", itemId=item, tier=rarity)
        self.show_blackflow_event(current, target, [offer], rewards)
        return None
