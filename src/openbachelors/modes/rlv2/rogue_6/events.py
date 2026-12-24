from random import Random

from ..game import (
    RUN_PROGRESS,
    opening_roguelike_pending,
    opening_roguelike_theme,
    record_opening_roguelike_fact,
)
from .rules import (
    BLACKFLOW_ALPHA, BLACKFLOW_DEFAULT_STAGE, BLACKFLOW_DOOR, BLACKFLOW_EVACUATE, BLACKFLOW_EXPEDITION,
    BLACKFLOW_FINAL, BLACKFLOW_LIGHT, BLACKFLOW_RULES, BLACKFLOW_SCENE, BLACKFLOW_SCOUT, BLACKFLOW_STORY,
    BLACKFLOW_STORY_HIDDEN, has_blackflow_beta,
)
from .duel import DUEL_NODE, duel_scene
from .employ import EMPLOY, EMPLOY_NODES
from .exits import EVACUATE_SCENES
from .expedition import EXPEDITION_FLOORS
from .goods_scrap import GOODS
from .incidents import (
    ANY_RELIC, BLACKFLOW_INCIDENTS, GOLD, INCIDENT_TRADES, LIFE, PRECIOUS_RELIC, draw_incidents,
    incident_price,
)
from .grid_zone import BLACKFLOW_LAYOUTS, build_blackflow_floor
from .portal import PORTAL_NODE, PORTAL_TALENT, portal_scene
from .scrap import (
    PART_KINDS, add_blackflow_scrap, blackflow_scrap_progress, blackflow_weights, scrap_catalogue, scrap_enrolled,
    walk_blackflow_vehicle,
)
from .seeds import BLACKFLOW_SCRAP_SHOP
from .ending_4 import BLACKFLOW_SUN, blackflow_sun_floor, blackflow_sun_incidents
from .ending_3 import (
    AUTOPSY_MARK, AUTOPSY_STAGE, CULTURE_MARK, CULTURE_RELIC, CULTURE_SCENE, GODDESS_RELIC, LIGHT_RELIC,
    VILLAGE_MARK, VILLAGE_SCENE, missing_tuning_relics,
)
from .weather import BLACKFLOW_WEATHER
from ..items import apply_run_resource
from .talents import has_opening_blackflow_life_game_node
from ..map import GRID_EMPTY, INCIDENT, available_stages, stage_choices
from ..nodes import NODE_KINDS, node_scene
from ..rogue_5.stash import STASH_KEY, yan_stash_use_event
from ....util.run_random import weighted_sample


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
SIT_DOWN = 1
CALL_HELP = "choice_ro6_rest_7"
BLACKFLOW_VESSEL = "rogue_6_outbuff_59"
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
# (result scene, claim choice) for a delivered NORMAL, RARE, SUPER_RARE part and for one with an exchange of its own.
SCRAP_RESULTS = ((11, 12), (12, 13), (18, 18), (20, 20))
SCRAP_AGAIN_RESULTS = ((14, 15), (15, 16), (19, 19), (21, 21))
# RARE parts that only a SUPER_RARE part brings.
SCRAP_HIGH_PAYOUTS = {f"rogue_6_scrap_{part}" for part in ("M_08", "P_04", "P_05", "P_06", "P_08")}
RESTORE_CULTURE, TAKE_CULTURE = "choice_ro6_sacrifice2_20", "choice_ro6_sacrifice2_21"
CULTURE_GOODS = 2
# 回滚文明 repeats the ids of the ordinary 失与得, except for the two results of 薄葬草.
CULTURE_NUMBERS = {"20": "22", "21": "23"}
BLACKFLOW_VOICE = "rogue_6_outbuff_8"
BLACKFLOW_PALM = "rogue_6_outbuff_32"
REFRESH = "choice_ro6_wish_3"
INFORMANT_SCENE, INFORMANT_MET = "scene_ro6_bomb1_enter", "informantMet"


def _event(kind, scene, mark=None):
    """A wanted row that puts a scene on a node of `kind`."""
    row = {"kind": kind, "realContent": {"scene": scene}}
    if mark is not None:
        row["attach"] = [mark]
    return row


def _exchange_of_its_own(item_id):
    """The parts 失与得 gives for this one in place of those of its rarity; empty for most parts."""
    good = GOODS.get(item_id)
    return good.exchanged_for if good is not None else ()


def culture_id(ordinary_id):
    head, _, number = ordinary_id.rpartition("_")
    return f"{head.replace('_sacrifice1', '_sacrifice2')}_{CULTURE_NUMBERS.get(number, number)}"


ORDINARY_CHOICES = {
    culture_id(choice): choice for choice in (f"choice_ro6_sacrifice1_{number}" for number in range(1, 22))
}


class BlackflowEventMixin:
    def ordinary_blackflow_run(self):
        return self.has_blackflow_route() and self.player_data["rlv2"]["current"]["game"]["mode"] == "NORMAL"

    def blackflow_wanted(self, floor):
        """The special contents of a new floor, in the order they are placed."""
        if not self.ordinary_blackflow_run():
            return []
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        rules, seed = progress[BLACKFLOW_RULES], self.procedural_seed()
        relics = [item["id"] for _, item in current["inventory"]["relic"]]
        has_alpha = BLACKFLOW_ALPHA in relics
        expedition = progress.get(BLACKFLOW_EXPEDITION)
        rows = []
        if rules.get("betaUnlocked") and not has_alpha and not rules.get(INFORMANT_MET):
            drawn = Random(f"{seed}:informant").choice((2, 3, 4))
            # A floor built before the layouts already held the only informant of its run.
            drawn_zone = str(self.get_zone_idx(drawn - 1))
            if floor == drawn or drawn < floor <= 4 and drawn_zone in progress.get(BLACKFLOW_LAYOUTS, {}):
                rows.append(_event("incident", INFORMANT_SCENE, "rogue_6_bubble_02"))
        if rules.get("betaUnlocked") and floor == 5 and (has_alpha or has_blackflow_beta(current["inventory"])):
            truth = Random(f"{seed}:sandboxes").choice((1, 2, 3))
            rows += [
                {**_event("story", BLACKFLOW_SCENE), "type": BLACKFLOW_STORY_HIDDEN} if place == truth
                else _event("story", "scene_ro6_end1_enter")
                for place in (1, 2, 3)
            ]
        if (
            floor in EXPEDITION_FLOORS and expedition is not None and expedition["phase"] == "offered"
            and not self.has_sun_prayer(current)
        ):
            rows.append(_event("scout", BLACKFLOW_SCOUT))
        missing = missing_tuning_relics(expedition, relics, floor=floor)
        if GODDESS_RELIC in missing:
            rows.append(_event("incident", VILLAGE_SCENE, VILLAGE_MARK))
        if LIGHT_RELIC in missing:
            rows.append({"kind": "battle", "stage": AUTOPSY_STAGE, "attach": [AUTOPSY_MARK]})
        if CULTURE_RELIC in missing:
            rows.append(_event("sacrifice", CULTURE_SCENE, CULTURE_MARK))
        rows += [
            _event("incident", scene) for scene in blackflow_sun_incidents(
                progress.get(BLACKFLOW_SUN), floor=floor, relic_ids=relics,
            )
        ]
        if BLACKFLOW_WEATHER in progress:
            if floor == 2:
                rows.append(_event("incident", "scene_ro6_normal1_enter"))
            elif rules.get("houseSeen") and floor == Random(f"{seed}:red-moss").choice((3, 4)):
                rows.append(_event("incident", "scene_ro6_normal3_enter"))
        return rows

    def blackflow_kinds(self, wanted):
        """The node kinds a new floor can play; only ordinary runs have their events answered."""
        kinds = {"battle", "elite", "shop"}
        if self.ordinary_blackflow_run():
            kinds |= {
                "incident", "rest", "wish", "sacrifice", "light", "scrap_shop", "story", "evacuate", "door", "duel",
            }
            if EMPLOY_NODES.available(self):
                kinds.add("employ")
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            if has_opening_blackflow_life_game_node(progress, PORTAL_TALENT):
                kinds.add("portal")
        # A scout without its wanted row would have no scene.
        if any(row["kind"] == "scout" for row in wanted):
            kinds.add("scout")
        return kinds

    def build_blackflow_layout(self, index, floor, seed, types, *, destination=None):
        """A floor on one of its recorded layouts; the layout record goes into the run."""
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        battles, middle, _ = stage_choices(self.theme_id)
        zone_id, boss = f"zone_{floor}", None
        if destination is not None:
            zone_id, boss = destination["zoneId"], destination["stageId"]
        elif floor == 3:
            boss = Random(f"{seed}:{floor}:boss").choice(middle)
        elif floor == 5:
            boss = BLACKFLOW_DEFAULT_STAGE
        island = blackflow_sun_floor(
            progress.get(BLACKFLOW_SUN), floor=floor, middle_stage_id=boss,
            stages=[stage_id for stage_id, _ in opening_roguelike_theme(self.theme_id)["stages"]],
            relic_ids=[item["id"] for _, item in self.player_data["rlv2"]["current"]["inventory"]["relic"]],
        )
        if island is not None and floor == 3:
            boss = island["bossStageId"]
        # The two endings share floor VI but have their own stages, numbered like the zone.
        pool = int(zone_id.removeprefix("zone_"))
        wanted = self.blackflow_wanted(floor)
        zone, record = build_blackflow_floor(
            floor, seed, index=index, zone_id=zone_id, node_index=self.get_node_idx,
            types={
                "empty": GRID_EMPTY, "incident": INCIDENT, "story": BLACKFLOW_STORY, "scout": BLACKFLOW_STORY,
                "light": BLACKFLOW_LIGHT, "scrap_shop": BLACKFLOW_SCRAP_SHOP, "employ": EMPLOY,
                "rest": NODE_KINDS["REST"], "wish": NODE_KINDS["WISH"], "sacrifice": NODE_KINDS["SACRIFICE"],
                "evacuate": BLACKFLOW_EVACUATE, "door": BLACKFLOW_DOOR, "duel": DUEL_NODE, "portal": PORTAL_NODE,
                **types,
            },
            kinds=self.blackflow_kinds(wanted), wanted=wanted, boss=boss,
            stages={kind: available_stages(battles, pool, kind) for kind in ("n", "e")}, island=island,
            incidents=lambda count, key: draw_incidents(floor, count, progress.get(BLACKFLOW_INCIDENTS, ()), key),
        )
        # Points are turned into hope on leaving a floor which has this mark.
        progress.setdefault(BLACKFLOW_LAYOUTS, {})[str(index)] = {**record, "hope": True}
        if self.ordinary_blackflow_run():
            self.open_blackflow_stash(self.player_data["rlv2"]["current"])
            for node in zone["nodes"].values():
                if node["type"] == BLACKFLOW_EVACUATE:
                    node["realContent"] = {"scene": Random(f"{seed}:{floor}:evacuate").choice(EVACUATE_SCENES)}
                elif node["type"] == DUEL_NODE:
                    node["realContent"] = {"scene": duel_scene(floor, f"{seed}:{floor}:{node['index']}:duel")}
                elif node["type"] == PORTAL_NODE:
                    node["realContent"] = {"scene": portal_scene(floor, seed)}
                elif boss is None and "zone_end" in node:
                    node["type"] = BLACKFLOW_FINAL
        self.set_blackflow_entry_scenes(zone)
        return zone

    def set_blackflow_entry_scenes(self, zone):
        """安全的角落, 得偿所愿 and 失与得 open on their entry scenes."""
        entries = {NODE_KINDS[kind]: scene for scene, kind in ENTRIES.items() if scene != CULTURE_SCENE}
        for node in zone["nodes"].values():
            if node["type"] in entries and "realContent" not in node:
                node["realContent"] = {"scene": entries[node["type"]]}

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

    def blackflow_draw_name(self, key):
        """The part of a draw seed that names an event node."""
        zone = key.split(":", 1)[0]
        # The small map had one rest and one wish node per floor and drew them under a fixed number.
        return key if self.layout_start(zone) is not None else f"{zone}:199"

    def blackflow_wish_offers(self, current, key, refreshed):
        pool = sorted(self.blackflow_relic_candidates(current))
        rng = Random(f"{self.procedural_seed()}:{self.blackflow_draw_name(key)}:wish:{refreshed}")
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
            rng = Random(f"{self.procedural_seed()}:{self.blackflow_draw_name(key)}:rest")
            # PRTS: two of the other five, then 坐下休息, then the call for help of 血管.
            numbers = [*rng.sample([number for number in REST_REWARDS if number != SIT_DOWN], 2), SIT_DOWN]
            rewards = {f"choice_ro6_rest_{number}": [REST_REWARDS[number]] for number in numbers}
            record["rewards"] = rewards
            progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
            inventory = current["inventory"]
            help_choice = (
                (CALL_HELP,) if STASH_KEY in inventory
                and has_opening_blackflow_life_game_node(progress, BLACKFLOW_VESSEL) else ()
            )
            self.show_blackflow_event(
                current, scene, (*rewards, *help_choice), rewards,
                locked=() if help_choice and len(inventory[STASH_KEY]) else help_choice,
            )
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
        if not (pool := _exchange_of_its_own(item_id)):
            rarity = items[item_id]["rarity"]
            pool = [
                key for key, _ in scrap_catalogue()["scrapItemToType"]
                if ("SUPER_RARE" if key in SCRAP_HIGH_PAYOUTS else items[key]["rarity"]) == rarity
            ]
        start = current["game"]["start"]
        unpaid = {good.id for good in GOODS if good.never_exchanged}
        return [key for key in sorted(set(pool) - unpaid) if scrap_enrolled(key, start)]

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
        prop = current["player"]["property"]
        for choice in choices:
            if (price := incident_price(choice, prop)) is None:
                continue
            item, count = price
            payable = 0 < count < prop["hp"]["current"] if item == LIFE else count <= prop["gold"]
            _, goods = INCIDENT_TRADES[choice]
            if (
                not payable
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
                drawn = [(weighted_sample(rng, blackflow_weights(item, current["game"]["start"]))[0], count)]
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
            if choice_id == CALL_HELP:
                event = yan_stash_use_event(len(current["inventory"][STASH_KEY]), 0)
                player["pending"] = [event, *player["pending"].copy()]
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
        tier = len(RARITIES) if _exchange_of_its_own(item) else RARITIES.index(rarity)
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
