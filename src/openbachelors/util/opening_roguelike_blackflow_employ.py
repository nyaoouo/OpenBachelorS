from random import Random

from ..const.filepath import CHARACTER_TABLE
from .const_json_loader import const_json_loader
from .opening_mission import copy_mission_state
from .opening_roguelike import RUN_PROGRESS, opening_roguelike_pending, opening_roguelike_theme
from .opening_roguelike_blackflow import BLACKFLOW_RULES
from .opening_roguelike_blackflow_refresh import BLACKFLOW_REFRESH, BLACKFLOW_REFRESH_RULE
from .opening_roguelike_blackflow_scrap import blackflow_selected_band
from .opening_roguelike_blackflow_vision import BLACKFLOW_FOG, VISIBLE
from .opening_roguelike_blackflow_weather import BLACKFLOW_WEATHER, blackflow_weather_effect
from .opening_roguelike_meta import (
    BLACKFLOW_TONGUE, has_opening_blackflow_life_game_node, opening_roguelike_shop_bank,
)
from .opening_roguelike_mizuki_battle import battle_journal
from .opening_roguelike_nodes import NODE_CONTENT, NodeHost, register_host, register_node_content
from .opening_roguelike_recruit import opening_squad_buffs
from .opening_roguelike_shop_event import shop_content
from .player_data import player_data_template
from .helper import get_char_num_id


# Torappu.RoguelikeEventType bit for EMPLOY; see squad-follow-up/shared/nodes-evidence.md.
EMPLOY = 33554432
EMPLOY_KIND = "EMPLOY"
EMPLOY_FLOORS = range(2, 6)
EMPLOY_OFFERS = 8
EMPLOY_FREE_COUNTS = (2, 3)
EMPLOY_PRICE = 4
EMPLOY_HIRE_LIMIT = 3
EMPLOY_CHAR_TYPE = "MERCENARY"
EMPLOY_SHOP_ID = "zone_1_shop"
FREE_RARITY = "NORMAL"
DISPATCH_RARITY = "TIER_5"
# Employ shelves price operators in the topic's gold item; the band buff `shop_refresh_cost_node` names the node it frees.
DISCOUNT_KEY = "shop_discount_item"
REFRESH_FREE_KEY = "shop_refresh_cost_node"
# The tongue talent turns this feature relic's discount on for the run.
TONGUE_DISCOUNT = "rogue_6_employ_discount"
ZONE_GRANT_KEY = "zone_into_reward"
ZONE_GRANT_POOL = "employ_6star"
ZONE_GRANT_RARITY = "TIER_6"
ZONE_GRANTS = "employGrants"
# Facts that follow `floor_enter` when a zone is entered: (kind, source).
ZONE_ENTRY_PAYOUTS = {("employ_hire", ZONE_GRANT_KEY), ("item_gain", "fog_clear")}


def employ_pools(theme, characters):
    """(dispatch, reserve, regular) operator ids of the employ shop: the free exclusives by initial rarity, then the paid ones."""
    dispatch, reserve, regular = [], [], []
    for item_id, item in theme["items"]:
        if item["type"] != "CHARACTER":
            continue
        if item["rarity"] == FREE_RARITY:
            (dispatch if characters[item_id]["rarity"] == DISPATCH_RARITY else reserve).append(item_id)
        else:
            regular.append(item_id)
    return sorted(dispatch), sorted(reserve), sorted(regular)


def employ_discounts(theme, relic_ids):
    """(probability, ratio) of each held relic that discounts paid operators."""
    rules = []
    for relic_id in dict.fromkeys(relic_ids):
        if relic_id not in theme["relics"]:
            continue
        for _, buff in theme["relics"][relic_id]["buffs"]:
            if buff["key"] != DISCOUNT_KEY:
                continue
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            if fields["type"]["valueStr"] == "CHARACTER" and fields["rarity"]["valueStr"] == "SUPER_RARE":
                rules.append((fields["prob"]["value"] if "prob" in fields else 1.0, fields["ratio"]["value"]))
    return rules


def employ_zone_grant(theme, relic_ids, zone_id):
    """Operators the held relics grant on entering the zone."""
    count = 0
    for relic_id in dict.fromkeys(relic_ids):
        if relic_id not in theme["relics"]:
            continue
        for _, buff in theme["relics"][relic_id]["buffs"]:
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            if (
                buff["key"] == ZONE_GRANT_KEY and "id" in fields and fields["id"]["valueStr"] == ZONE_GRANT_POOL
                and fields["zone"]["valueStr"] == zone_id
            ):
                count += int(fields["count"]["value"])
    return count


def employ_grant_pool(theme, *, owned, available):
    """Employable operators of the zone-entry grant: the six-star ones not yet in the squad."""
    characters = const_json_loader[CHARACTER_TABLE]
    return [
        char_id for char_id in employ_pools(theme, characters)[2]
        if char_id in available and char_id not in owned and characters[char_id]["rarity"] == ZONE_GRANT_RARITY
    ]


def employ_offer(theme, rng, *, owned, discounts, available):
    """Eight (operator id, price, original price) rows: 2-3 free exclusives, dispatch ones first, and 5-6 paid ones."""
    characters = const_json_loader[CHARACTER_TABLE]
    dispatch, reserve, regular = (
        [char_id for char_id in pool if char_id not in owned and char_id in available]
        for pool in employ_pools(theme, characters)
    )
    free_count = rng.choice(EMPLOY_FREE_COUNTS)
    free = []
    for pool in (dispatch, reserve):
        free += rng.sample(pool, min(free_count - len(free), len(pool)))
    rows = [(char_id, 0, 0) for char_id in free]
    for char_id in rng.sample(regular, min(EMPLOY_OFFERS - len(free), len(regular))):
        ratios = [ratio for prob, ratio in discounts if rng.random() < prob]
        rows.append((char_id, int(EMPLOY_PRICE * min(ratios)) if ratios else EMPLOY_PRICE, EMPLOY_PRICE))
    return rows


def employable_ids(theme):
    """Employ-shop operators the account template can instantiate."""
    template = player_data_template["troop"]["chars"]
    return {
        item_id for item_id, item in theme["items"]
        if item["type"] == "CHARACTER" and str(get_char_num_id(item_id)) in template
    }


def _employ_slots(weather, zone_index, node):
    if not weather or weather.get("version") != 2:
        return EMPLOY_OFFERS
    # An opened shelf keeps its original limit through refreshes, even after the eye is cleared.
    key = f"{zone_index}:{node['index']}"
    shops = weather["shops"]
    if key not in shops:
        effect = blackflow_weather_effect(
            weather["floors"].get(str(zone_index)), zone_index=zone_index,
            node_id=node["index"], zone_end="zone_end" in node,
        )
        if effect is None:
            return EMPLOY_OFFERS
        shops[key] = {"removedSlots": effect["removedSlots"]}
    return EMPLOY_OFFERS - shops[key]["removedSlots"]


def employ_goods(rows, gold_id):
    return [
        {
            "index": str(index), "itemId": char_id, "count": 1, "priceId": gold_id, "priceCount": price,
            "origCost": original, "displayPriceChg": price != original, "_retainDiscount": 1,
        }
        for index, (char_id, price, original) in enumerate(rows)
    ]


def employ_refresh_discount(theme, current):
    """Free-refresh amount of the held squad for EMPLOY nodes (squad 23: 99)."""
    band = blackflow_selected_band(current)
    return max(
        (-int(values["delta"]) for _, _, _, values in opening_squad_buffs(theme, (band,), (REFRESH_FREE_KEY,))
         if values["node"] == EMPLOY_KIND),
        default=0,
    )


def place_employ(zone, floor, node_index):
    """Add the node in a free second-column row, reachable from the first battle and leading where the shop leads."""
    nodes = zone["nodes"]
    parent, sibling = nodes.get(node_index(1, 0)), nodes.get(node_index(2, 0))
    row = next((y for y in (1, 2, 3) if node_index(2, y) not in nodes), None)
    if zone["id"] != f"zone_{floor}" or parent is None or sibling is None or not sibling["next"] or row is None:
        return None
    key = node_index(2, row)
    nodes[key] = {
        "index": key, "pos": {"x": 2, "y": row}, "next": [dict(pos) for pos in sibling["next"]], "type": EMPLOY,
    }
    parent["next"] = [*parent["next"], {"x": 2, "y": row}]
    return nodes[key]


class EmployNodes:
    """EMPLOY content for the node host: the contact-list node of Blackflow floors II-V.

    It is no scene node, so the scene engine never owns it and it is never retyped onto an existing node.
    """

    kind = EMPLOY_KIND
    bucket = "employNode"

    def available(self, route):
        if route.theme_id != "rogue_6" or not route.player_data.is_opening or not route.has_blackflow_route():
            return False
        game = route.player_data["rlv2"]["current"]["game"]
        return game["mode"] == "NORMAL" and game["predefined"] is None

    def owns(self, route, scene_id):
        return False

    def enter_scene(self, route, rng):
        return None

    def place(self, route, zone, floor):
        if not self.available(route) or floor not in EMPLOY_FLOORS:
            return []
        node = place_employ(zone, floor, route.get_node_idx)
        if node is None:
            return []
        if BLACKFLOW_FOG in route.player_data.extra_save.save_obj[RUN_PROGRESS]:
            node["visibility"] = VISIBLE
        return [node["index"]]

    def scene(self, route, scene_id, record):
        return None

    def chosen(self, route, record, scene_id, choice_id):
        return None


EMPLOY_NODES = EmployNodes()
register_node_content(EMPLOY_KIND, EMPLOY_NODES)


class EmployRoute(NodeHost):
    """EMPLOY node of a Blackflow manager: placement, the employ shelf, its refresh site, hiring and leaving."""

    def place_floor_nodes(self, zone, floor):
        if not self.allows_floor_nodes(zone, floor):
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        for node_id in NODE_CONTENT[EMPLOY_KIND].place(self, zone, floor):
            register_host(progress, zone["index"], node_id, EMPLOY_KIND)

    def employ_node_open(self, current):
        player = current["player"]
        return player["cursor"]["position"] is not None and self.hosted_kind(self.get_current_node()) == EMPLOY_KIND

    def employ_goods(self, current, generation):
        theme = opening_roguelike_theme(self.theme_id)
        node = self.get_current_node()
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone_index = current["player"]["cursor"]["zone"]
        floor = self.logical_floor(zone_index)
        seed_nodes = progress.get(BLACKFLOW_RULES, {}).get("employSeedNodes", {})
        seed_node = seed_nodes.get(str(zone_index), node["index"])
        rng = Random(f"{self.procedural_seed()}:employ:{floor}:{seed_node}:{generation}")
        discount_ids = [item["id"] for _, item in current["inventory"]["relic"]]
        if has_opening_blackflow_life_game_node(progress, BLACKFLOW_TONGUE):
            discount_ids.append(TONGUE_DISCOUNT)
        rows = employ_offer(
            theme, rng, owned={char["charId"] for _, char in current["troop"]["chars"]},
            discounts=employ_discounts(theme, discount_ids), available=employable_ids(theme),
        )
        limit = _employ_slots(progress.get(BLACKFLOW_WEATHER), zone_index, node)
        return employ_goods(rows[:limit], theme["gameConst"]["goldItemId"])

    def employ_limit_fields(self, current):
        """The hire cap the client shows: hires still allowed at this node."""
        return {"hasBuyLimit": True, "buyLimit": EMPLOY_HIRE_LIMIT - len(self.shop_bought_items(current))}

    def enter_employ_node(self):
        """Open the contact list on arrival at an unfinished EMPLOY node; False when the node is something else."""
        current = self.player_data["rlv2"]["current"]
        player = current["player"]
        if player["state"] != "WAIT_MOVE" or len(player["pending"]) or not self.employ_node_open(current):
            return False
        if self.blackflow_node_completed(self.get_current_node()):
            return False
        bank = {
            **opening_roguelike_shop_bank(self.player_data, self.theme_id),
            "open": False, "canPut": False, "canWithdraw": False,
        }
        player["state"] = "PENDING"
        player["pending"] = [{
            "index": "e_3", "type": "SHOP",
            "content": {"shop": {
                # `_done` keeps the shared bank hooks off this shelf.
                "bank": bank, "id": EMPLOY_SHOP_ID, "goods": self.employ_goods(current, 0), "_done": True,
                **self.employ_limit_fields(current),
            }},
        }]
        self.mark_refreshable_shop(current)
        return True

    def employ_refresh_site(self, current):
        player = current["player"]
        if (
            player["state"] != "PENDING" or opening_roguelike_pending(current, "SHOP") is None
            or not self.employ_node_open(current)
        ):
            return None
        theme = opening_roguelike_theme(self.theme_id)
        prop = player["property"]

        def pay(cost):
            prop["gold"] -= cost

        site = {
            "key": f"{player['cursor']['zone']}:{self.get_current_node()['index']}", "state_key": BLACKFLOW_REFRESH,
            "rule": {**BLACKFLOW_REFRESH_RULE, "surcharge": 0, "discount": employ_refresh_discount(theme, current)},
            "bought": self.shop_bought_items(current), "funds": lambda: prop["gold"], "pay": pay,
        }
        site["regenerate"] = lambda: self.employ_goods(current, self.refresh_state(site)["done"])
        return site

    def buy_opening_goods(self):
        current = self.player_data["rlv2"]["current"]
        pending = opening_roguelike_pending(current, "SHOP")
        if pending is None or not self.employ_node_open(current):
            return super().buy_opening_goods()
        self.hire_employed(current)

    def hire_operator(self, current, char_id):
        """Add an employed operator to the squad and return its instance id."""
        inst_id = self.get_next_char_inst_id()
        char = self.run_recruit_option(
            player_data_template["troop"]["chars"][str(get_char_num_id(char_id))].copy(), inst_id, limited=False,
        )
        char.update(type=EMPLOY_CHAR_TYPE, troopInstId=inst_id)
        current["troop"]["chars"][inst_id] = char
        return inst_id

    def grant_zone_employed(self, current):
        """Hire the operators the held relics grant on entering the current zone, once per zone."""
        if not self.has_blackflow_route():
            return
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        zone_key = str(current["player"]["cursor"]["zone"])
        if zone_key in progress.get(ZONE_GRANTS, ()):
            return
        theme = opening_roguelike_theme(self.theme_id)
        count = employ_zone_grant(
            theme, (item["id"] for _, item in current["inventory"]["relic"]), current["map"]["zones"][zone_key]["id"],
        )
        if not count:
            return
        pool = employ_grant_pool(
            theme, owned={char["charId"] for _, char in current["troop"]["chars"]}, available=employable_ids(theme),
        )
        rng = Random(f"{self.procedural_seed()}:employ_grant:{zone_key}")
        picked = rng.sample(pool, min(count, len(pool)))
        if not picked:
            return
        if ZONE_GRANTS not in progress:
            progress[ZONE_GRANTS] = {}
        insts = []
        for char_id in picked:
            inst_id = self.hire_operator(current, char_id)
            insts.append(inst_id)
            self.record_node_fact("employ_hire", charId=char_id, charInstId=inst_id, source=ZONE_GRANT_KEY)
        progress[ZONE_GRANTS][zone_key] = insts

    @staticmethod
    def arrival_index(facts):
        """Index of the latest fact that is not a payout of entering a zone."""
        for index in range(len(facts) - 1, -1, -1):
            fact = facts[index]
            if "source" not in fact or (fact["kind"], fact["source"]) not in ZONE_ENTRY_PAYOUTS:
                return index
        return 0

    def replay_zone_employed(self, current, delta):
        """Add the operators granted on entering the current zone to a replayed arrival."""
        troop = current["troop"]["chars"]
        insts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get(ZONE_GRANTS, {}).get(
            str(current["player"]["cursor"]["zone"]), (),
        )
        chars = {inst_id: copy_mission_state(troop[inst_id]) for inst_id in insts if inst_id in troop}
        if chars:
            delta["troop"] = {"chars": chars}

    def hire_employed(self, current):
        player = current["player"]
        pending = player["pending"].copy()
        shop = shop_content(pending[0])
        selected = {str(index) for index in self.request_json.get("buy", ())}
        goods = [
            good for good in shop["goods"]
            if good["index"] in selected and good["count"] > 0 and not good.get("_sold")
        ]
        if not goods:
            rows = {good["index"]: good for good in shop["goods"]}
            if selected and selected <= rows.keys() and all(rows[index].get("_sold") for index in selected):
                self.replay_delta = {"rlv2": {"current": {
                    "player": {"pending": pending, "property": copy_mission_state(player["property"])},
                    "troop": {"chars": copy_mission_state(current["troop"]["chars"])},
                }}}
            return
        owned = {char["charId"] for _, char in current["troop"]["chars"]}
        if len(self.shop_bought_items(current)) + len(goods) > EMPLOY_HIRE_LIMIT or any(
            good["itemId"] in owned for good in goods
        ):
            self.response.update(result=1, error="Unavailable employ")
            return
        prop = player["property"]
        if sum(good["priceCount"] for good in goods) > prop["gold"]:
            self.response.update(result=1, error="Not enough Originium Ingots")
            return
        for good in goods:
            inst_id = self.hire_operator(current, good["itemId"])
            prop["gold"] -= good["priceCount"]
            good["count"] = 0
            good["_sold"] = True
            self.record_node_fact(
                "shop_purchase", itemId=good["itemId"], count=1, goldCost=good["priceCount"],
            )
            self.record_node_fact("employ_hire", charId=good["itemId"], charInstId=inst_id)
        shop.update(self.employ_limit_fields(current))
        player["pending"] = pending

    def release_employed(self, journal):
        """Employed operators leave the squad after the first accepted battle they were deployed in."""
        if journal is None or "squad" not in journal:
            return
        troop = self.player_data["rlv2"]["current"]["troop"]["chars"]
        squad = {str(entry["charInstId"]) for entry in journal["squad"] if "charInstId" in entry}
        for inst_id in sorted(squad):
            if inst_id in troop and troop[inst_id]["type"] == EMPLOY_CHAR_TYPE:
                self.record_node_fact("employ_leave", charId=troop[inst_id]["charId"], charInstId=inst_id)
                del troop[inst_id]

    def rlv2_battleFinish(self):
        journal = battle_journal(self.request_json)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        reports = len(progress.get("acceptedBattleReports", ()))
        super().rlv2_battleFinish()
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if len(progress.get("acceptedBattleReports", ())) != reports:
            self.release_employed(journal)
