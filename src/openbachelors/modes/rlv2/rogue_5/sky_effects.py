"""rogue_5 岁的界园志异, module SKY: what relics, coins and squads do in 岁兽残识 and on the ways into it."""
from random import Random

from ....push_message import message, push
from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from ..items import immediate_reward_tickets
from ..recruit import candle_recruit_delta, squad_buffs
from ..relic_draw import draw_relics
from ..relics import add_relic_layers
from ..shop import is_shop_event, shop_content
from .coin_effects import SKY_OPENERS
from .nodes import REST_BURNING, REST_CANDLE, REST_CORNER, REST_LIGHT, REST_LIT
from .relics import SKY_CANDLE
from .sky import (
    BATTLES, SKY, THEME, gain_candles, has_sky, in_sky, module_zone, sky_kind, sky_kind_matches,
)
from .sky_map import CLOSE, FINISH, LOCK, UNLOCK
from .squads import squad_fields
from .stash import stash_use_event
from .wrath import pacify_wrath


# Effect keys of the table.
ONCE = "secret_into_reward_once"  # paid by the next way into the zone
OPENS = "spzone_node_rand_unlock"
ALL_PASSED = "node_finish_all_reward"
SUPPORT = "spzone_battle_temp_char"
BATTLE_LAYER = "layer_pass_sky_battle"
TELEPORT = "portal_teleport"
SYSTEM, FREE_REFRESH = "unlock_system", "SPECIAL_ZONE_SHOP_REFRESH_FREE_ON_EMPTY"
REST_PARAM = "ro5_rest_band"  # of set_choice_dynamic_param, on the forms of 天师府分队
ELITE_BAND = "rogue_5_band_23_5"  # the squad which lists the 罗德岛精英干员
WHISTLE = "rogue_5_relic_explore_13"  # 镇陵哨
# pool_boss of 天师府分队: what 险路恶敌 can drop [PRTS 珍玩集册 457489, bossdrop].
BOSS_RELICS = frozenset(f"rogue_5_relic_{name}" for name in (
    "blockg_2", "explore_3", "speg_1", "speg_2", "speg_3", "speg_6", "cardg_4", "raidian_1", "return_1", "return_7",
    "return_9", "return_12", "return_18", "legacy_152", "legacy_162", "legacy_167",
))


def elite_operators():
    """The 罗德岛精英干员 of the table."""
    (_, _, _, values), = squad_buffs(roguelike_theme(THEME), (ELITE_BAND,), ("immediate_recruit",))
    return values["char_list"].split(",")


def sky_relic_pool(run_progress):
    """The relics marked on_route drop only in a run with a Sky."""
    return frozenset(), has_sky(run_progress)


def item_rows(item_id):
    """(effect key, fields) of an item of the relic table."""
    relics = roguelike_theme(THEME)["relics"]
    for _, buff in relics[item_id]["buffs"] if item_id in relics else ():
        yield buff["key"], {field["key"]: field for _, field in buff["blackboard"]}


def held_rows(current, key):
    """(mark, item id, fields) of the rows with this key of what the run holds, features named by its squad too."""
    items = roguelike_theme(THEME)["items"]
    for slot, held in list(current["inventory"]["relic"]):
        ids = [held["id"]]
        if held["id"] in items and items[held["id"]]["type"] == "BAND":
            given = (fields["id"]["valueStr"] for kind, fields in item_rows(held["id"]) if kind == "immediate_reward")
            ids += [item_id for item_id in given if items[item_id]["type"] == "FEATURE"]
        for item_id in ids:
            for kind, fields in item_rows(item_id):
                if kind == key:
                    yield f"{key}:{slot}:{item_id}", item_id, fields


def _named(kind, fields):
    return sky_kind_matches(kind, fields["node_sky"]["valueStr"])


def all_passed(current, fields):
    """Whether the zone has nodes of the kinds a row names and every one of them is passed."""
    states = [
        node["state"] for node in module_zone(current)["nodes"].copy().values()
        if _named(sky_kind(node).id, fields)
    ]
    return bool(states) and all(state in (FINISH, CLOSE) for state in states)


class SkyEffectRoute:
    """The effects around 岁兽残识 on a run of rogue_5; before its other routes, whose requests it completes."""

    def run_has_sky(self):
        return self.player_data.is_opening and has_sky(self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}))

    def light_once(self, current):
        """What waited for this way in: opens nodes and returns the candles lit."""
        done, theme = self.sky_progress()["done"], roguelike_theme(THEME)
        due = [row for row in held_rows(current, ONCE) if row[0] not in done]
        ids = [(fields["id"]["valueStr"], int(fields["count"]["value"])) for _, _, fields in due]
        done += dict.fromkeys(mark for mark, *_ in due)
        for slot, held in list(current["inventory"]["relic"]):
            item_id = held["id"]
            if item_id in theme["items"] and theme["items"][item_id]["type"] == "FEATURE":
                rows = [kind for kind, _ in item_rows(item_id)]
                # The candles of a gate are gone with it, and the next gate may bring the same item.
                if rows and all(kind == ONCE for kind in rows):
                    del current["inventory"]["relic"][slot]
                    done.remove(f"{ONCE}:{slot}:{item_id}")
        lit = sum(count for item_id, count in ids if item_id == SKY_CANDLE)
        gain_candles(None, current, lit)
        opened = [item_id for item_id, _ in ids if item_id != SKY_CANDLE]
        self.open_nodes(current, [*opened, *self.stash_state().pop(SKY_OPENERS, ())])
        return lit

    def open_nodes(self, current, item_ids):
        """Let the run step on locked nodes, as the rows of these items say."""
        zone, trace = module_zone(current), len(current["player"]["trace"])
        for number, item_id in enumerate(item_ids):
            for row, (kind, fields) in enumerate(item_rows(item_id)):
                if kind != OPENS or "zone" in fields and fields["zone"]["valueStr"] != zone["id"]:
                    continue
                locked = [
                    node_id for node_id, node in zone["nodes"].copy().items() if node["state"] == LOCK
                    and ("node_sky" not in fields or _named(sky_kind(node).id, fields))
                ]
                rng = Random(f"{self.procedural_seed()}:sky-open:{zone['id']}:{trace}:{number}:{row}")
                for node_id in rng.sample(locked, min(int(fields["count"]["value"]), len(locked))):
                    zone["nodes"][node_id]["state"] = UNLOCK
        self.record_explored(current)

    def record_explored(self, current):
        """Keep count of the nodes found, the origin among them, for the investigation which asks for them."""
        zones, sky = current["module"][SKY]["zones"].copy().values(), self.sky_progress()
        found = sum(node["state"] != LOCK for zone in zones for node in zone["nodes"].values())
        if found > sky.get("explored", 0):
            self.record_node_fact("spzone_node_unlock", count=found - sky.get("explored", 0))
            sky["explored"] = found

    def sky_node_passed(self, current, kind):
        """A node of the zone was passed: relics count battles, and the last node of a kind may pay."""
        if kind in BATTLES:
            add_relic_layers(roguelike_theme(THEME), current, BATTLE_LAYER)
        self.record_explored(current)
        done, gained = self.sky_progress()["done"], []
        for mark, item_id, fields in list(held_rows(current, ALL_PASSED)):
            if mark in done or not all_passed(current, fields):
                continue
            done.append(mark)
            reward_id, count = fields["id"]["valueStr"], int(fields["count"]["value"])
            if reward_id in roguelike_theme(THEME)["items"]:
                gained += self.gain_from_coin(current, reward_id, count, "")
            else:
                gained += self.draw_sky_relics(current, reward_id, count, f"{self.procedural_seed()}:{mark}")
            push(self.response, message("rlv2FinishRelicMission", {"relicId": item_id}))
        if gained:
            self.response["items"] = [*self.response.get("items", ()), *gained]
            for reward in gained:
                self.record_item("item_gain", reward["id"], reward["count"], "yan_sky")

    def draw_sky_relics(self, current, pool_id, count, place):
        """Take relics of a pool of 天师府分队; one which opens a ticket needs a scene and is left out."""
        theme = roguelike_theme(THEME)
        found = [relic for relic in self.sky_relics(current) if not immediate_reward_tickets(theme, relic[0])]
        first = [item_id for item_id, _ in found if pool_id == "pool_boss" and item_id in BOSS_RELICS]
        rng = Random(place)
        drawn = rng.sample(first, min(count, len(first)))
        # Any relic stands for the other pools and for a boss pool which is used up.
        rest = [relic for relic in found if relic[0] not in drawn]
        more = draw_relics(rng, rest, count - len(drawn), economy("free.relic_rarity"))
        drawn += [item_id for item_id, _ in more]
        for item_id in drawn:
            self.add_run_relic(item_id)
        return [self.item_entry(item_id, 1) for item_id in drawn]

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening and in_sky(current := self.player_data["rlv2"]["current"]):
            rows = list(item_rows(item_id))
            if any(kind == "wrath_pacify" for kind, _ in rows):
                pacify_wrath(self, current)
            opened = [
                fields["id"]["valueStr"] for kind, fields in rows
                if kind == "immediate_reward" and "zone_type" in fields
            ]
            if opened:
                # "The present or the next" zone: found here it opens its nodes now.
                self.sky_progress()["done"].append(f"{ONCE}:{slot}:{item_id}")
                self.open_nodes(current, opened)
        return slot

    def start_battle_pending(self, *, bound_stage_id=None):
        super().start_battle_pending(bound_stage_id=bound_stage_id)
        current = self.player_data["rlv2"]["current"]
        # The move into the zone's battle comes through here twice; only the inner call names the stage.
        if bound_stage_id is None or not self.player_data.is_opening or not in_sky(current):
            return
        limits = [int(fields["squad_limit"]["value"]) for _, _, fields in held_rows(current, SUPPORT)]
        if limits and len(self.squad_ids()) < limits[0]:
            events = current["player"]["pending"].copy()
            trace = len(current["player"]["trace"])
            rng = Random(f"{self.procedural_seed()}:sky-support:{bound_stage_id}:{trace}")
            events[0]["content"]["battle"]["tmpChar"] = self.elite_support(current, rng, elite_operators())
            current["player"]["pending"] = events

    def extra_drop_rows(self, current):
        rows = super().extra_drop_rows(current)
        if in_sky(current):
            # A row which names nodes of the floors only does not mean the zone.
            kind = sky_kind(module_zone(current)["nodes"][self.get_current_node()["index"]]).id
            return [
                fields for fields in rows
                if "node" not in fields or "node_sky" in fields and _named(kind, fields)
            ]
        zone = current["player"]["cursor"]["zone"]
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        if sum(fact["kind"] == "battle_finish" and fact.get("zoneIndex") == zone for fact in facts) != 1:
            return rows
        # Battles in the zone count for the floor it was entered from, but not as its first.
        return [{key: field for key, field in fields.items() if key != "per_zone"} for fields in rows]

    def add_shop_goods(self, current, theme, goods):
        """镇陵哨 lies on the first shelf behind the first floor and is gone with a refresh [PRTS]."""
        super().add_shop_goods(current, theme, goods)
        if not self.run_has_sky() or self.floor_number() < 2 or "whistle" in (sky := self.sky_progress()):
            return
        sky["whistle"] = True
        price = economy("sky.whistle_price")
        goods.append({
            "index": str(len(goods)), "itemId": WHISTLE, "count": 1, "priceId": theme["gameConst"]["goldItemId"],
            "priceCount": price, "origCost": price, "displayPriceChg": False, "_retainDiscount": 1,
        })

    def rlv2_shopAction(self):
        """Leaving a shop with 镇陵哨 leads into the zone."""
        if self.run_has_sky() and self.request_json["leave"]:
            current = self.player_data["rlv2"]["current"]
            shop, trip = roguelike_pending(current, "SHOP"), self.sky_trip()
            if shop is None and in_sky(current) and trip["last"] is None:
                return self.replay_floor_arrival(current)
            done = self.sky_progress()["done"]
            whistle = next((mark for mark, *_ in held_rows(current, TELEPORT) if mark not in done), None)
            if whistle is not None and shop is not None and not in_sky(current):
                done.append(whistle)
                current["player"]["pending"] = []
                return self.enter_sky_zone(current)
        return super().rlv2_shopAction()

    def shop_refresh_rule(self, current, rule):
        """午商梭: the refresh of a shelf sold out is free and on top of the others [PRTS]."""
        shop = shop_content(roguelike_pending(current, "SHOP"))
        free = not any(good["count"] for good in shop["goods"].copy()) and any(
            fields["type"]["valueStr"] == FREE_REFRESH for _, _, fields in held_rows(current, SYSTEM)
        )
        free_rule = {"base": 0, "step": 0, "surcharge": 0, "limit": rule["limit"] + 1, "free": True}
        return {**rule, **free_rule} if free else rule

    def show_refresh(self, current):
        """Write what the next refresh costs on the open shelf, which a page may cover."""
        events = current["player"]["pending"].copy()
        at = next((number for number, event in enumerate(events) if is_shop_event(event)), None)
        if at is None or "showRefresh" not in shop_content(events[at]):
            return
        current["player"]["pending"] = events[at:]
        self.mark_refreshable_shop(current)
        shown = current["player"]["pending"].copy()
        if in_sky(current):
            self.keep_sky_shelf(current, shop_content(shown[0]))
        current["player"]["pending"] = [*events[:at], *shown]

    def buy_goods(self):
        super().buy_goods()
        self.show_refresh(self.player_data["rlv2"]["current"])

    def rlv2_refreshShop(self):
        current = self.player_data["rlv2"]["current"]
        site = self.refresh_site(current) if self.player_data.is_opening else None
        super().rlv2_refreshShop()
        if site is not None and "free" in site["rule"] and self.response.get("result") != 1:
            nodes = self.player_data.extra_save.save_obj[RUN_PROGRESS][site["state_key"]]["nodes"]
            nodes[site["key"]] = {"done": nodes[site["key"]]["done"] - 1}
            self.show_refresh(current)

    def hosted_scene(self, content, scene_id):
        """A stored ticket enables 点燃蜡烛 in the draw and a separate 布下阵法 for 天师府分队."""
        pending = super().hosted_scene(content, scene_id)
        current = self.player_data["rlv2"]["current"]
        if scene_id != REST_CORNER["enter"] or not self.run_has_sky() or not self.ensure_stash():
            return pending
        if not self.stash_entries(current):
            return pending
        scene = pending["content"]["scene"]
        # Give the new option the same chance as each old one without changing an already open offer.
        opened = roguelike_pending(current, "SCENE")
        stored = opened["content"]["scene"] if opened is not None else None
        rng = Random(f"{self.procedural_seed()}:rest-candle:{self.node_record_key()}")
        replaced = rng.choice([*REST_CORNER["first"], REST_CANDLE])
        if replaced in scene["choices"] and (
            stored is None or stored["id"] != scene_id or REST_CANDLE in stored["choices"]
        ):
            del scene["choices"][replaced], scene["choiceAdditional"][replaced]
            scene["choices"][REST_CANDLE] = 1
            scene["choiceAdditional"][REST_CANDLE] = {"costs": [], "rewards": []}
        if any(fields["key"]["valueStr"] == REST_PARAM for fields in squad_fields(current, "set_choice_dynamic_param")):
            scene["choices"][REST_LIGHT] = 1
            scene["choiceAdditional"][REST_LIGHT] = {"costs": [], "rewards": []}
        return pending

    def select_hosted_scene(self, content, scene_id):
        result = super().select_hosted_scene(content, scene_id)
        if self.request_json.get("choice") in (REST_CANDLE, REST_LIGHT) and self.response.get("result") != 1:
            current = self.player_data["rlv2"]["current"]
            event = stash_use_event(1, candle_recruit_delta(current, self.stash_entries(current)[0]))
            current["player"]["pending"] = [event, *current["player"]["pending"].copy()]
        return result

    def dismiss_gate_ticket(self):
        current = self.player_data["rlv2"]["current"]
        events = current["player"]["pending"].copy()
        if (
            len(events) < 2 or events[0]["type"] != "USE_STASHED_TICKET" or events[1]["type"] != "SCENE"
            or events[1]["content"]["scene"]["id"] not in (REST_BURNING, REST_LIT)
        ):
            return super().dismiss_gate_ticket()
        self.show_story_scene(REST_CORNER["enter"])
        return True
