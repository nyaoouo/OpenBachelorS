from random import Random

from .opening_roguelike import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .opening_roguelike_blackflow import (
    BLACKFLOW_EXPEDITION, BLACKFLOW_LIGHT, BLACKFLOW_RULES, BLACKFLOW_SCENE, BLACKFLOW_SCOUT,
)
from .opening_roguelike_blackflow_employ import EMPLOY, EMPLOY_KIND
from .opening_roguelike_blackflow_incidents import (
    ANY_RELIC, BLACKFLOW_INCIDENTS, GOLD, INCIDENT_TRADES, LIFE, PRECIOUS_RELIC, draw_incidents, incident_family,
    incident_price,
)
from .opening_roguelike_blackflow_residents import BLACKFLOW_RESIDENTS
from .opening_roguelike_blackflow_scrap import (
    PART_KINDS, add_blackflow_scrap, blackflow_scrap_progress, part_pool, scrap_catalogue, scrap_enrolled,
    walk_blackflow_vehicle,
)
from .opening_roguelike_blackflow_seeds import BLACKFLOW_SCRAP_SHOP
from .opening_roguelike_blackflow_sun import BLACKFLOW_SUN, blackflow_sun_incidents
from .opening_roguelike_blackflow_tuning import (
    AUTOPSY_MARK, AUTOPSY_STAGE, CULTURE_MARK, CULTURE_RELIC, CULTURE_SCENE, GODDESS_RELIC, LIGHT_RELIC,
    VILLAGE_MARK, VILLAGE_SCENE, missing_tuning_relics,
)
from .opening_roguelike_blackflow_vision import blackflow_fog_visibility
from .opening_roguelike_items import apply_run_resource
from .opening_roguelike_meta import has_opening_blackflow_life_game_node
from .opening_roguelike_map import GRID_EMPTY, INCIDENT
from .opening_roguelike_nodes import NODE_HOSTS, NODE_KINDS, node_scene


REST = "scene_ro6_rest_"
WISH = "scene_ro6_wish_"
SACRIFICE = "scene_ro6_sacrifice1_"
SACRIFICES = (SACRIFICE + "enter", CULTURE_SCENE)
ENTRIES = {REST + "enter": "REST", WISH + "enter": "WISH", **dict.fromkeys(SACRIFICES, "SACRIFICE")}
REST_REWARDS = {
    1: ("rogue_6_hpmax", 3),
    2: ("rogue_6_squad_capacity", 1),
    3: ("rogue_6_population", 3),
    4: ("rogue_6_upgrade_ticket_all", 1),
    5: ("rogue_6_ap", 2),
    6: ("rogue_6_max_weight", 1),
}
RARITIES = ("NORMAL", "RARE", "SUPER_RARE")
LEAVE = "choice_leave"
PAY_RELIC = "choice_ro6_sacrifice1_1"
FIRST_RELIC_OFFERS = {f"choice_ro6_sacrifice1_{number}" for number in (2, 3, 4)}
PAY_RELIC_AGAIN = "choice_ro6_sacrifice1_6"
STOP_RELIC_EXCHANGE = "choice_ro6_sacrifice1_10"
PAY_SCRAP = "choice_ro6_sacrifice1_11"
FIRST_SCRAP_OFFERS = {f"choice_ro6_sacrifice1_{number}" for number in (12, 13, 18, 20)}
PAY_SCRAP_AGAIN = "choice_ro6_sacrifice1_14"
STOP_SCRAP_EXCHANGE = "choice_ro6_sacrifice1_17"
# (result scene, claim choice) for a delivered NORMAL, RARE, SUPER_RARE part and for G_13.
SCRAP_RESULTS = ((11, 12), (12, 13), (18, 18), (20, 20))
SCRAP_AGAIN_RESULTS = ((14, 15), (15, 16), (19, 19), (21, 21))
SCRAP_UNPAID = {f"rogue_6_scrap_G_{number:02d}" for number in (1, 8, 12, 13)}
# RARE parts that only a SUPER_RARE part brings.
SCRAP_HIGH_PAYOUTS = {f"rogue_6_scrap_{part}" for part in ("M_08", "P_04", "P_05", "P_06", "P_08")}
SCRAP_HERB = "rogue_6_scrap_G_13"
SCRAP_HERB_PAYOUTS = tuple(f"rogue_6_scrap_G_{number:02d}" for number in (4, 6, 7, 9, 10, 11, 14, 16, 17, 18))
RESTORE_CULTURE, TAKE_CULTURE = "choice_ro6_sacrifice2_20", "choice_ro6_sacrifice2_21"
CULTURE_GOODS = 2
# 回滚文明 repeats the ids of the ordinary 失与得, except for the two results of 薄葬草.
CULTURE_NUMBERS = {"20": "22", "21": "23"}
BLACKFLOW_VOICE = "rogue_6_outbuff_8"
BLACKFLOW_PALM = "rogue_6_outbuff_32"
REFRESH = "choice_ro6_wish_3"
SPECIAL_WALK_INCIDENTS = {"scene_ro6_bomb1_enter", "scene_ro6_normal1_enter", "scene_ro6_normal3_enter"}
RESIDENT_FLOORS = (2, 4)
SANDBOX_SCENES = {BLACKFLOW_SCENE, "scene_ro6_end1_enter"}


def culture_id(ordinary_id):
    head, _, number = ordinary_id.rpartition("_")
    return f"{head.replace('_sacrifice1', '_sacrifice2')}_{CULTURE_NUMBERS.get(number, number)}"


ORDINARY_CHOICES = {
    culture_id(choice): choice for choice in (f"choice_ro6_sacrifice1_{number}" for number in range(1, 22))
}


class BlackflowEventMixin:
    def ordinary_blackflow_run(self):
        return self.has_blackflow_route() and self.player_data["rlv2"]["current"]["game"]["mode"] == "NORMAL"

    def place_blackflow_event_nodes(self, zone, floor):
        entry = {2: REST + "enter", 3: WISH + "enter", 4: SACRIFICE + "enter", 5: REST + "enter"}.get(floor)
        if entry is None or not self.ordinary_blackflow_run() or zone["id"] != f"zone_{floor}":
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        relics = self.player_data["rlv2"]["current"]["inventory"]["relic"]
        missing = missing_tuning_relics(
            progress.get(BLACKFLOW_EXPEDITION), (item["id"] for _, item in relics), floor=floor,
        )
        culture = CULTURE_RELIC in missing and floor in (4, 5)
        if culture:
            # Floor V has no 失与得: its rest gives way, or an expedition from floor IV could never earn the relic.
            entry = SACRIFICE + "enter"
        self.place_blackflow_optional_walk(zone, entry, progress)
        incidents = [{"realContent": {"scene": scene}} for scene in blackflow_sun_incidents(
            progress.get(BLACKFLOW_SUN), floor=floor, relic_ids=[item["id"] for _, item in relics],
        )]
        if GODDESS_RELIC in missing:
            incidents.append({"realContent": {"scene": VILLAGE_SCENE}, "attach": [VILLAGE_MARK]})
        self.place_blackflow_special_walk(zone, floor, incidents)
        nodes = zone["nodes"]
        if culture:
            nodes[self.get_node_idx(1, 1)].update(realContent={"scene": CULTURE_SCENE}, attach=[CULTURE_MARK])
        if LIGHT_RELIC in missing:
            nodes[self.get_node_idx(1, 0)].update(stage=AUTOPSY_STAGE, attach=[AUTOPSY_MARK])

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

    def place_blackflow_special_walk(self, zone, floor, added=()):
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
        events = [detach(key) for _, key in incidents] + [{"type": INCIDENT, **event} for event in added]
        # There are three cells for them; the last ones added are optional.
        for index, event in enumerate(events[:3]):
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

    def place_blackflow_incidents(self, zone, floor):
        """Fill the cells which neither a special scene nor a resident uses with ordinary incidents."""
        if not self.ordinary_blackflow_run() or floor > 5 or zone["id"] != f"zone_{floor}":
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        nodes = zone["nodes"]
        seed = f"{self.procedural_seed()}:{zone['index']}:incidents"

        def node_at(x, y):
            return nodes[self.get_node_idx(x, y)]

        def place(x, y, following, **content):
            key = self.get_node_idx(x, y)
            node = {**nodes.get(key, {}), "index": key, "pos": {"x": x, "y": y}, "next": following, **content}
            if "visibility" in node_at(3, 0):
                node["visibility"] = blackflow_fog_visibility(node, GRID_EMPTY)
            nodes[key] = node

        end = node_at(4, 0)["pos"]
        if floor == 1:
            lane = next(node["pos"]["y"] for node in nodes.values() if node["pos"]["x"] == 2 and "stage" in node)
            cells = [(3, lane)]
        else:
            # Residents of floors II and IV live on the two empty cells of the branches.
            cells = [] if floor in RESIDENT_FLOORS and BLACKFLOW_RESIDENTS in progress else [
                cell for cell in ((2, 1), (2, -1)) if node_at(*cell)["type"] == GRID_EMPTY
            ]
            # Beside the boss of floor III the way out would lead around him.
            if floor != 3 and self.get_node_idx(4, 1) not in nodes:
                cells.append((4, 1))
        scenes = draw_incidents(floor, len(cells), progress.get(BLACKFLOW_INCIDENTS, ()), seed)
        for (x, y), scene in zip(cells, scenes):
            if (x, y) == (4, 1):
                place(5, 0, [end], type=GRID_EMPTY)
                following = [end, {"x": 5, "y": 0}]
                sources = [node_at(3, 0), node_at(3, 1)]
            elif floor == 1:
                following = [end]
                sources = [Random(f"{seed}:way").choice((node_at(2, 0), node_at(2, y)))]
            else:
                following, sources = node_at(x, y)["next"], ()
                if y > 0:
                    following = [*following, node_at(3, 0)["pos"]]
            place(x, y, following, type=INCIDENT, realContent={"scene": scene})
            for source in sources:
                source["next"].append({"x": x, "y": y})

    def blackflow_resident_nodes(self, zone):
        """The nodes for placing residents, who must not depend on an ordinary incident beside the exit."""
        nodes, key = zone["nodes"], self.get_node_idx(4, 1)
        if key not in nodes or incident_family(nodes[key].get("realContent", {}).get("scene")) is None:
            return nodes
        return {node_id: node for node_id, node in nodes.items() if node_id not in (key, self.get_node_idx(5, 0))}

    def relocate_blackflow_walk_node(self, nodes, source, position):
        node = nodes.pop(source)
        for other in nodes.values():
            other["next"] = [position if following == node["pos"] else following for following in other["next"]]
        target = self.get_node_idx(position["x"], position["y"])
        if position["x"] != node["pos"]["x"]:
            # Keep the displaced incident's exit visible in the older graph.
            node["next"].append(nodes[self.get_node_idx(3, 0)]["pos"])
        nodes[target] = {**node, "index": target, "pos": position}

    def blackflow_event_entry(self, node):
        if not self.ordinary_blackflow_run() or "realContent" not in node or "scene" not in node["realContent"]:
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
        rng = Random(f"{self.procedural_seed()}:{key.split(':', 1)[0]}:199:wish:{refreshed}")
        normal = [item for item, rarity in pool if rarity == "NORMAL"]
        high = [item for item, rarity in pool if rarity in RARITIES[1:]]
        if refreshed:
            picks = rng.sample(high, min(2, len(high)))
            return dict(zip((4, 5), picks + rng.sample(normal, min(2 - len(picks), len(normal)))))
        pool = normal if len(normal) >= 2 else normal + high
        return dict(zip((1, 2), rng.sample(pool, min(2, len(pool)))))

    def show_blackflow_event(self, current, scene, options=(), rewards=None, costs=None, *, locked=()):
        if self.blackflow_event_entry(self.get_current_node()) == CULTURE_SCENE:
            if scene.startswith(SACRIFICE):
                scene = culture_id(scene)
            ids = {ordinary: choice for choice, ordinary in ORDINARY_CHOICES.items()}
            options = [ids.get(choice, choice) for choice in options]
            rewards = {ids.get(choice, choice): row for choice, row in (rewards or {}).items()}
        pending = node_scene(self.theme_id, scene, options or [LEAVE], rewards, costs)
        pending["content"]["scene"]["choices"].update(dict.fromkeys(locked, 0))
        player = current["player"]
        player["state"] = "PENDING"
        player["pending"] = [pending]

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
            rng = Random(f"{self.procedural_seed()}:{key.split(':', 1)[0]}:199:rest")
            numbers = sorted(rng.sample(list(REST_REWARDS), 3))
            rewards = {f"choice_ro6_rest_{number}": [REST_REWARDS[number]] for number in numbers}
            record["rewards"] = rewards
            self.show_blackflow_event(current, scene, list(rewards), rewards)
        else:
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            scraps = (
                (PAY_SCRAP,) if has_opening_blackflow_life_game_node(progress, BLACKFLOW_VOICE)
                and len(current["module"]["scrap"]["inventory"]) else ()
            )
            culture = (RESTORE_CULTURE,) if scene == CULTURE_SCENE else ()
            self.show_blackflow_event(
                current, SACRIFICE + "enter", (PAY_RELIC, *scraps, *culture, "choice_ro6_sacrifice1_5"),
                locked=culture if len(self.blackflow_goods_slots(current)) < CULTURE_GOODS else (),
            )
        return True

    def blackflow_goods_slots(self, current):
        kinds = scrap_catalogue()["scrapItemToType"]
        return sorted(slot for slot, item in current["module"]["scrap"]["inventory"] if kinds[item["id"]] == "GOODS")

    def blackflow_sacrifice_has_palm(self):
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        return has_opening_blackflow_life_game_node(progress, BLACKFLOW_PALM)

    def show_blackflow_relic_continuation(self, current):
        self.show_blackflow_event(current, SACRIFICE + "1", (PAY_RELIC_AGAIN, STOP_RELIC_EXCHANGE))

    def blackflow_exchange_scraps(self, current, item_id):
        """List the sorted part ids that one delivered part can be exchanged for."""
        items = opening_roguelike_theme(self.theme_id)["items"]
        if item_id == SCRAP_HERB:
            pool = SCRAP_HERB_PAYOUTS
        else:
            rarity = items[item_id]["rarity"]
            pool = [
                key for key, _ in scrap_catalogue()["scrapItemToType"]
                if ("SUPER_RARE" if key in SCRAP_HIGH_PAYOUTS else items[key]["rarity"]) == rarity
            ]
        start = current["game"]["start"]
        return [key for key in sorted(set(pool) - SCRAP_UNPAID) if scrap_enrolled(key, start)]

    def show_blackflow_scrap_continuation(self, current):
        again = (PAY_SCRAP_AGAIN,) if len(current["module"]["scrap"]["inventory"]) else ()
        self.show_blackflow_event(current, SACRIFICE + "13", (*again, STOP_SCRAP_EXCHANGE))

    def grant_blackflow_event_reward(self, current, item, count):
        kind = opening_roguelike_theme(self.theme_id)["items"][item]["type"]
        if kind == "RELIC":
            self.add_run_relic(item)
        elif kind == "UPGRADE_TICKET":
            self.add_run_ticket(item, "rest")
        elif kind == "RECRUIT_TICKET":
            self.add_run_ticket(item, "scene")
        elif kind == "SCRAP":
            add_blackflow_scrap(current["module"]["scrap"], blackflow_scrap_progress(self.player_data), item)
        elif kind == "SPECIAL_ZONE_AP":
            current["module"]["gridZone"]["stepRemain"] += count
            current["module"]["gridZone"]["needConfirmStepZero"] = False
        elif kind == "MAX_WEIGHT":
            current["module"]["scrap"]["limit"] += count
        else:
            apply_run_resource(current["player"]["property"], kind, count)
        record_opening_roguelike_fact(self.player_data, "item_gain", itemId=item, count=count, source="scene")
        return {"id": item, "count": count, "type": kind}

    def blackflow_incident_seed(self, current):
        return f"{self.procedural_seed()}:{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"

    def locked_incident_choices(self, current, choices):
        """Priced choices which the run cannot pay or whose goods it cannot take."""
        prop, scrap = current["player"]["property"], current["module"]["scrap"]
        for choice in choices:
            if (price := incident_price(choice, prop)) is None:
                continue
            item, count = price
            payable = 0 < count < prop["hp"]["current"] if item == LIFE else count <= prop["gold"]
            _, goods = INCIDENT_TRADES[choice]
            if (
                not payable
                or any(pool in PART_KINDS for pool, _ in goods) and len(scrap["inventory"]) >= scrap["limit"]
                or any(pool == ANY_RELIC and amount > len(self.blackflow_relic_candidates(current))
                       for pool, amount in goods)
            ):
                yield choice

    def trade_blackflow_incident(self, current, choice, rng):
        """Pay the price of a choice, hand over its goods and return the facts to record."""
        prop = current["player"]["property"]
        receipt = {}
        if (price := incident_price(choice, prop)) is not None:
            item, count = price
            if item == LIFE:
                prop["hp"]["current"] -= count
            else:
                prop["gold"] -= count
                receipt["goldCost"] = count
        for item, count in INCIDENT_TRADES[choice][1]:
            drawn = [(item, count)]
            if item in PART_KINDS:
                drawn = [(rng.choice(part_pool(item, current["game"]["start"])), count)]
            elif item in (ANY_RELIC, PRECIOUS_RELIC):
                relics = self.blackflow_relic_candidates(current)
                pool = [relic for relic, rarity in relics if item in (ANY_RELIC, rarity)]
                drawn = [(relic, 1) for relic in rng.sample(pool, min(count, len(pool)))]
            self.response["items"] += [self.grant_blackflow_event_reward(current, *gain) for gain in drawn]
        return receipt

    def refuse_blackflow_event(self):
        self.response.update(result=1, error="Unavailable Integrated Strategies choice")

    def select_blackflow_event(self, current, pending, choice_id):
        player = current["player"]
        if not self.ordinary_blackflow_run() or player["cursor"]["position"] is None:
            return False
        node = self.get_current_node()
        entry = self.blackflow_event_entry(node)
        if entry is None:
            return False
        key, record = self.blackflow_event_record(current, node)
        if not isinstance(choice_id, str):
            self.refuse_blackflow_event()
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
        shown_id = choice_id
        choice_id = ORDINARY_CHOICES.get(choice_id, choice_id)
        if choice_id == RESTORE_CULTURE:
            slots = self.blackflow_goods_slots(current)
            if len(slots) < CULTURE_GOODS:
                self.refuse_blackflow_event()
                return True
            inventory = current["module"]["scrap"]["inventory"]
            for slot in Random(f"{self.procedural_seed()}:{key}:culture").sample(slots, CULTURE_GOODS):
                del inventory[slot]
            record["rewards"] = {TAKE_CULTURE: [[CULTURE_RELIC, 1]]}
            self.show_blackflow_event(current, "scene_ro6_sacrifice2_20", [TAKE_CULTURE], record["rewards"])
        elif choice_id == REFRESH:
            prop = player["property"]
            if prop["gold"] < 4 or record.get("refreshed"):
                self.refuse_blackflow_event()
                return True
            self.show_blackflow_wish(current, key, record, True)
            prop["gold"] -= 4
            record["refreshed"] = True
            fact["goldCost"] = 4
        elif choice_id in (PAY_RELIC, PAY_RELIC_AGAIN, PAY_SCRAP, PAY_SCRAP_AGAIN):
            kind = "SCRAP" if choice_id in (PAY_SCRAP, PAY_SCRAP_AGAIN) else "RELIC"
            player["pending"] = [{
                "index": "e_8", "type": "SACRIFICE",
                "content": {"sacrifice": {"type": kind, "cost": 0, "priceId": None, "_choiceId": shown_id}},
            }, *player["pending"].copy()]
            return True
        elif choice_id == LEAVE:
            record["done"] = True
            self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=shown_id)
            self.finish_opening_scene()
            return True
        else:
            continue_relic_exchange = choice_id in FIRST_RELIC_OFFERS and self.blackflow_sacrifice_has_palm()
            continue_scrap_exchange = choice_id in FIRST_SCRAP_OFFERS and self.blackflow_sacrifice_has_palm()
            for item, count in record.get("rewards", {}).get(choice_id, ()):
                self.response["items"].append(self.grant_blackflow_event_reward(current, item, count))
            if continue_relic_exchange:
                self.show_blackflow_relic_continuation(current)
            elif continue_scrap_exchange:
                self.show_blackflow_scrap_continuation(current)
            else:
                target = opening_roguelike_theme(self.theme_id)["choices"][shown_id]["nextSceneId"]
                self.show_blackflow_event(current, target)
        self.record_node_fact("choice_resolve", sceneId=scene["id"], choiceId=shown_id, **fact)
        return True

    def rlv2_sacrificeChoice(self):
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        node = self.get_current_node() if player["cursor"]["position"] is not None else {}
        pending = opening_roguelike_pending(current, "SACRIFICE")
        choice = self.request_json.get("choice")
        if self.blackflow_event_entry(node) not in SACRIFICES:
            return self.refuse_blackflow_event()
        key, record = self.blackflow_event_record(current, node)
        if pending is None:
            return self.refuse_blackflow_event()
        paid = pending["content"]["sacrifice"]["_choiceId"]
        paid = ORDINARY_CHOICES.get(paid, paid)
        second = paid in (PAY_RELIC_AGAIN, PAY_SCRAP_AGAIN)
        if self.request_json.get("leave") or choice in (None, ""):
            if paid == PAY_SCRAP_AGAIN:
                self.show_blackflow_scrap_continuation(current)
            elif second:
                self.show_blackflow_relic_continuation(current)
            else:
                self.enter_blackflow_event(current, node)
            return None
        if paid in (PAY_SCRAP, PAY_SCRAP_AGAIN):
            return self.exchange_blackflow_scrap(current, key, record, choice, second)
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
        tier = RARITIES.index(rarity)
        seed = f"{self.procedural_seed()}:{key}:sacrifice:{item}"
        rng = Random(f"{seed}:second" if second else seed)
        offer = f"choice_ro6_sacrifice1_{tier + (7 if second else 2)}"
        rewards = {offer: [[rng.choice(candidates), 1]]}
        target = SACRIFICE + str(tier + (6 if second else 2))
        del relics[choice]
        record["rewards"] = rewards
        self.record_node_fact("sacrifice", itemId=item, tier=rarity)
        self.show_blackflow_event(current, target, [offer], rewards)
        return None

    def exchange_blackflow_scrap(self, current, key, record, choice, second):
        scrap = current["module"]["scrap"]
        inventory = scrap["inventory"]
        if not isinstance(choice, str) or choice not in inventory:
            return self.refuse_blackflow_event()
        item = inventory[choice]["id"]
        candidates = self.blackflow_exchange_scraps(current, item)
        rarity = opening_roguelike_theme(self.theme_id)["items"][item]["rarity"]
        tier = len(RARITIES) if item == SCRAP_HERB else RARITIES.index(rarity)
        seed = f"{self.procedural_seed()}:{key}:sacrifice:{item}"
        rng = Random(f"{seed}:second" if second else seed)
        scene, number = (SCRAP_AGAIN_RESULTS if second else SCRAP_RESULTS)[tier]
        offer = f"choice_ro6_sacrifice1_{number}"
        rewards = {offer: [[rng.choice(candidates), 1]]}
        del inventory[choice]
        vehicle = scrap["activeVehicle"]
        if "instId" in vehicle and vehicle["instId"] == choice:
            walk_blackflow_vehicle(vehicle)
        record["rewards"] = rewards
        self.record_node_fact("sacrifice", itemId=item, tier=rarity)
        self.show_blackflow_event(current, SACRIFICE + str(scene), [offer], rewards)
        return None
