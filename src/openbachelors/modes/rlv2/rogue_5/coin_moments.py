"""rogue_5 岁的界园志异: the moments of a run at which its 通宝 give, take, count and change."""
from collections import Counter

from ..game import RUN_PROGRESS, roguelike_theme
from ..expedition import merged_return_report, return_report_chars
from ..items import apply_run_resource
from ..battle_report import battle_journal, reported_counter
from ..relics import add_relic_layers, sync_relic_layers
from .coin_effects import (
    COIN_EFFECTS, COIN_POOLS, NO_EXPERIENCE, RELIC_POOLS, REST_MEAL, SKY_CANDLES, VERTICAL_PATH, draw_relics,
    exchange_coin, spendable,
)
from .coin_gain import exchanged_coins
from .copper import (
    DIVINATION_KIT, HIT_FROZEN, KEPT_COINS, REDRAW_UNAVAILABLE, active_coins, coin_rows, copper_effects, divination,
    draw_event, drawn_keys, grant_divination_kit, joining_odds, step_coin_layer, sync_owned_layers, throw_keys,
    throw_size, throw_zone,
)
from .nodes import REST_CORNER
from .refresh import reroll_node, show_refresh_nodes
from .relics import SKY_CANDLE, count_throw, joined_rewards, sky_candles, throw_rewards, thrown_experience
from .sky import gain_candles, in_sky
from .talents import open_vertical_paths


THEME = "rogue_5"
SOURCE = "yan_copper"
MEAL_CHOICE = "choice_ro5_rest1_2"
MEAL_ITEMS = (("rogue_5_hpmax", 3), ("rogue_5_hp", 5))
# Counters of the battle report: a 雕伥 broken, and an operator who came out of a candle trial alive.
EVIL_BROKEN = "trap_222_rgdysm,be_killed"
CANDLE_SURVIVOR = "survive_candle_battle"
BATTLE_KINDS = {(False, False): "BATTLE_NORMAL", (True, False): "BATTLE_ELITE"}


class CoinMoments:
    def coin_place(self, current, moment, key):
        """The seed of what a coin draws at this moment of the run."""
        player = current["player"]
        zone = player["cursor"]["zone"]
        return f"{self.procedural_seed()}:coin:{moment}:{zone}:{len(player['trace'])}:{self.redraw_done(zone)}:{key}"

    def coin_bonus(self, current, item_id):
        """己任重: what each gain of this item brings on top."""
        return sum(
            int(fields["add"]["value"]) for _, fields in active_coins(current, "extra_gain_on_gain_add")
            if fields["id1"]["valueStr"] == item_id
        )

    def gain_from_coin(self, current, item_id, count, place):
        """Credit what a coin gives; returns the items gained, which the caller records."""
        if count <= 0:
            return []
        if item_id in RELIC_POOLS:
            return [self.item_entry(relic, 1) for relic in draw_relics(self, current, item_id, count, place)]
        reward = self.item_entry(item_id, count + self.coin_bonus(current, item_id))
        if item_id == DIVINATION_KIT:
            grant_divination_kit(current, count)
        elif item_id == SKY_CANDLE:
            route = self.route_state()
            if route is None and not in_sky(current):
                return []
            gain_candles(route, current, count)
        else:
            apply_run_resource(current["player"]["property"], reward["type"], reward["count"])
        return [reward]

    def spend_for_coin(self, current, item_id, count):
        """Take what a coin costs, as far as the run has it."""
        count = min(count, spendable(current, item_id))
        if count <= 0:
            return
        prop = current["player"]["property"]
        kind = roguelike_theme(THEME)["items"][item_id]["type"]
        if kind == "HPMAX":
            # Only the limit falls: life goes down with it no further than to the new limit.
            prop["hp"]["max"] -= count
            prop["hp"]["current"] = min(prop["hp"]["current"], prop["hp"]["max"])
        else:
            apply_run_resource(prop, kind, -count)
        if kind == "HP":
            self.count_life_loss(current)
        self.record_item("item_spend", item_id, count, SOURCE)

    def pay_coin(self, current, key, coin, trigger, zone="NORMAL"):
        """Apply the rows of one coin for a trigger; returns the items gained."""
        gained = []
        for number, (kind, fields) in enumerate(list(coin_rows(coin["id"], trigger, zone))):
            effect = COIN_EFFECTS.get(kind)
            if effect is not None and effect.paid is not None:
                place = self.coin_place(current, trigger, f"{key}:{number}")
                gained += effect.paid(self, current, coin, fields, place)
        return gained

    def pay_coins_in_force(self, current, kind):
        """Give the items of every row with this key now in force, and record them."""
        gained = []
        for number, (_, fields) in enumerate(list(active_coins(current, kind))):
            place = self.coin_place(current, kind, number)
            gained += self.gain_from_coin(
                current, fields["id"]["valueStr"], int(fields["count"]["value"]), place,
            )
        self.record_coin_gains(gained)
        return gained

    def record_coin_gains(self, gained):
        for reward in gained:
            self.record_item("item_gain", reward["id"], reward["count"], SOURCE)

    def cast_coins(self, current, keys, zone="NORMAL"):
        """Throw these coins of the box and apply what they do; returns the items gained."""
        bag = current["module"]["copper"]["bag"]
        for key in keys:
            bag[key]["isDrawn"] = True
            step_coin_layer(bag[key], "TAKE_OUT")
        gained = []
        for key in keys:
            gained += self.pay_coin(current, key, bag[key], "TAKE_OUT", zone)
        for item_id, count in throw_rewards(current, keys, divine=True):
            gained += self.gain_from_coin(current, item_id, count, "")
        count_throw(current, keys)
        self.box_changed(current)
        show_refresh_nodes(self, current)
        return gained

    def rlv2_rerollNode(self):
        current = self.player_data["rlv2"]["current"]
        if not reroll_node(self, current, self.request_json["nodeIndex"]):
            self.unavailable_theme_action()

    def box_changed(self, current):
        sync_owned_layers(current)
        sync_relic_layers(roguelike_theme(THEME), current)

    def replace_coin(self, coin, coin_id):
        """A coin of the box turns into another one."""
        self.record_node_fact("copper_exchange", lostId=coin["id"], coinId=coin_id)
        exchange_coin(coin, coin_id)

    def put_coins_back(self, current, keep=()):
        """Return the thrown coins but `keep` to the box; returns the coins which changed, as exchangeInfo."""
        copper = current["module"]["copper"]
        bag = copper["bag"]
        returned = [key for key in drawn_keys(bag) if key not in keep]
        rest = next((
            fields["id"]["valueStr"] for key in returned
            for fields in copper_effects(bag[key]["id"], "copper_exchange_cond", "PUT_BACK")
        ), None)
        targets = {}
        for key in returned:
            coin = bag[key]
            coin["isDrawn"] = False
            if next(copper_effects(coin["id"], "copper_clear_count_down", "PUT_BACK"), None) is not None:
                coin["countDown"] = 0
            # PRTS: a coin which changes by its own row is not changed by another coin as well.
            target = next((
                fields["id"]["valueStr"] for fields in copper_effects(coin["id"], "copper_exchange", "PUT_BACK")
            ), rest)
            if target is not None and coin["id"] not in KEPT_COINS:
                targets[key] = target
        levels = {key: COIN_POOLS[target] for key, target in targets.items() if target in COIN_POOLS}
        targets.update(exchanged_coins(bag, levels, self.coin_place(current, "PUT_BACK", "")))
        exchanged = [{"cost": bag[key]["id"], "gain": target} for key, target in targets.items()]
        for key, target in targets.items():
            self.replace_coin(bag[key], target)
        if not keep:
            copper["redrawCost"] = REDRAW_UNAVAILABLE
        self.box_changed(current)
        return exchanged

    def redraw_coins(self, current, rng_key, frozen):
        """Put back the drawn coins not frozen and throw again from the rest of the box.

        Returns the items granted and the reply's copper, divineEventId, hitReason and exchangeInfo.
        """
        bag = current["module"]["copper"]["bag"]
        count = max(0, min(len(drawn_keys(bag)), throw_size(current)) - len(frozen))
        exchanged = self.put_coins_back(current, frozen)
        pool = [key for key, _ in bag if key not in frozen]
        reasons = throw_keys(bag, rng_key, pool, count, pop_out=True, joining=joining_odds(current))
        gained = self.cast_coins(current, list(reasons), throw_zone(self.route_state()))
        drawn = drawn_keys(bag)
        return gained, {
            "copper": drawn, "divineEventId": divination(bag, drawn),
            "hitReason": {**reasons, **dict.fromkeys(frozen, HIT_FROZEN)}, "exchangeInfo": exchanged,
        }

    def sky_throw(self, current, rng_key):
        """The throw on entering the Sky: the coins of the floor go back to the box first."""
        self.put_coins_back(current)
        return draw_event(current, rng_key, pop_out=True)

    def enter_sky(self, current, route):
        candles = self.stash_state().pop(SKY_CANDLES, 0) + sky_candles(current)
        route["embers"] += candles
        super().enter_sky(current, route)
        if candles:
            self.response["items"] = [*self.response["items"], self.item_entry(SKY_CANDLE, candles)]
            self.record_item("item_gain", SKY_CANDLE, candles, "yan_sky")

    def coin_swapped(self, current, lost, new_key):
        """A coin of the box was given for another one; returns the items gained."""
        bag = current["module"]["copper"]["bag"]
        for key, coin in bag:
            if key != new_key and coin["isDrawn"]:
                step_coin_layer(coin, "COPPER_CHANGE")
        zone = throw_zone(self.route_state())
        gained = self.pay_coin(current, new_key, lost, "COST", zone)
        gained += self.pay_coin(current, new_key, bag[new_key], "GAIN", zone)
        for item_id, count in joined_rewards(current, bag[new_key]["id"]):
            gained += self.gain_from_coin(current, item_id, count, "")
        self.box_changed(current)
        self.record_coin_gains(gained)
        return gained

    def leave_node(self, *, advance_floor=False):
        current = self.player_data["rlv2"]["current"]
        zone = current["player"]["cursor"]["zone"]
        away = current["troop"]["expedition"].copy()
        if self.takes_coins(current):
            self.finish_node_coins(current)
        super().leave_node(advance_floor=advance_floor)
        if away and zone != current["player"]["cursor"]["zone"]:
            self.coin_scout_returns(current, away)

    def coin_scout_returns(self, current, away):
        """界园行: both regular and candle expeditions put their extra tickets in the return report."""
        troop = current["troop"]
        report = troop["expeditionReturn"]
        if report is None:
            return
        rewards = []
        for _, fields in active_coins(current, "expedition_extra_pool_reward"):
            for char in return_report_chars(report).copy():
                kind = "CANDLE" if char["isCandle"] else "NORMAL"
                if char["instId"] in away and fields["exped_type"]["valueStr"] == kind:
                    item_id, count, _ = fields["pool"]["valueStr"].split(",")
                    grant_divination_kit(current, int(count))
                    rewards.append({"id": item_id, "count": int(count), "instId": char["instId"]})
                    self.record_item("item_gain", item_id, int(count), "expedition")
        if rewards:
            troop["expeditionReturn"] = merged_return_report(report, [], rewards)

    def finish_node_coins(self, current):
        """What the coins do for the node being left, battle or not."""
        node = self.get_current_node()
        battle = self.node_requires_battle(node)
        for _, coin in current["module"]["copper"]["bag"]:
            step_coin_layer(coin, "NODE_FINISH", battle)
        if not battle:
            self.pay_coins_in_force(current, "node_finish_reward")
            for _, fields in list(active_coins(current, "node_finish_cost")):
                self.spend_for_coin(current, fields["id"]["valueStr"], int(fields["count"]["value"]))
        if not in_sky(current) and self.coin_system_open(current, VERTICAL_PATH):
            open_vertical_paths(self, current["map"]["zones"][str(current["player"]["cursor"]["zone"])], node)

    def coin_system_open(self, current, system):
        return any(fields["type"]["valueStr"] == system for _, fields in active_coins(current, "unlock_system"))

    def battle_terms(self, current, stage_id):
        """The coins change the experience before the rest of the route does."""
        terms = super().battle_terms(current, stage_id)
        stage = roguelike_theme(THEME)["stages"][stage_id]
        kind = BATTLE_KINDS.get((bool(stage["isElite"]), bool(stage["isBoss"])), "BATTLE_BOSS")
        factor = thrown_experience(current)
        for _, fields in active_coins(current, "node_extra_exp"):
            if kind in fields["node"]["valueStr"].split(","):
                factor *= 1 + fields["ratio"]["value"]
        if self.coin_system_open(current, NO_EXPERIENCE):
            factor = 0
        if factor == 1:
            return terms
        inner = terms.get("prepare_earn")

        def prepare_earn(game, inventory, stage_id):
            adjust = inner(game, inventory, stage_id) if inner is not None else None

            def earn(experience, gold):
                experience = int(experience * factor + 1e-4)
                return (experience, gold) if adjust is None else adjust(experience, gold)
            return earn
        return {**terms, "prepare_earn": prepare_earn}

    def extra_drop_rows(self, current):
        rows = [*super().extra_drop_rows(current)]
        rows += [fields for _, fields in active_coins(current, "battle_extra_drop")]
        if evil := [fields for _, fields in active_coins(current, "battle_event_drop_extra")]:
            rows += evil * reported_counter(self.player_data, self.request_json, EVIL_BROKEN)
        return rows

    def pay_squad_battle(self, current, progress, earn):
        super().pay_squad_battle(current, progress, earn)
        self.light_survivors(current)
        prop = current["player"]["property"]
        life, shield = prop["hp"]["current"], prop["shield"]
        for _, fields in list(active_coins(current, "battle_extra_reward")):
            item_id, count = fields["id"]["valueStr"], int(fields["count"]["value"])
            if count < 0:
                self.spend_for_coin(current, item_id, -count)
            else:
                self.record_coin_gains(self.gain_from_coin(current, item_id, count, ""))
        earn["hp"] += prop["hp"]["current"] - life
        earn["shield"] += prop["shield"] - shield

    def light_survivors(self, current):
        """The operators the battle report names as survivors of a candle trial become 伺烛客."""
        if not reported_counter(self.player_data, self.request_json, CANDLE_SURVIVOR):
            return
        # A form of 阿米娅 fights under the tmplId of its squad slot.
        squad = (battle_journal(self.request_json) or {}).get("squad", ())
        forms = {str(slot["charInstId"]): slot.get("tmplId") for slot in squad}
        lit = Counter()
        for inst_id, char in list(current["troop"]["chars"]):
            if forms and inst_id not in forms:
                continue
            char_id = char["charId"]
            survivors = max(
                reported_counter(self.player_data, self.request_json, f"{name},{CANDLE_SURVIVOR}")
                for name in (char_id, forms.get(inst_id)) if name
            )
            # Several 预备干员 of one id may fight side by side.
            lit[char_id] += 1
            if lit[char_id] <= survivors and self.light_candle(current, inst_id, "battle") is not None:
                add_relic_layers(roguelike_theme(THEME), current, "layer_battle_get_candle")

    def take_battle_item(self, current, kind, item_id, count):
        if item_id == DIVINATION_KIT:
            return grant_divination_kit(current, count)
        super().take_battle_item(current, kind, item_id, count + self.coin_bonus(current, item_id))

    def credit_node_reward(self, current, reward, source):
        if reward["count"] > 0:
            reward["count"] += self.coin_bonus(current, reward["id"])
        super().credit_node_reward(current, reward, source)

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        current, theme = self.player_data["rlv2"]["current"], roguelike_theme(THEME)
        for _, buff in theme["relics"][item_id]["buffs"] if item_id in theme["relics"] else ():
            if buff["key"] != "immediate_reward":
                continue
            resource = next(field["valueStr"] for _, field in buff["blackboard"] if field["key"] == "id")
            if bonus := self.coin_bonus(current, resource):
                apply_run_resource(current["player"]["property"], theme["items"][resource]["type"], bonus)
        return slot

    def shop_good_bought(self, current, item_id, order):
        super().shop_good_bought(current, item_id, order)
        self.pay_coins_in_force(current, "gift_on_buy")

    def relics_handed_over(self):
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        return sum(fact["kind"] == "sacrifice" for fact in facts)

    def rlv2_sacrificeChoice(self):
        before = self.relics_handed_over()
        result = super().rlv2_sacrificeChoice()
        if self.relics_handed_over() > before:
            current = self.player_data["rlv2"]["current"]
            if gained := self.pay_coins_in_force(current, "gift_on_sacrifice"):
                self.response["items"] = [*self.response.get("items", ()), *gained]
        return result

    def meal_served(self, current):
        """庆丰收 in force opens one more option of the first scene of 安全的角落."""
        return any(
            fields["key"]["valueStr"] == REST_MEAL for _, fields in active_coins(current, "set_choice_dynamic_param")
        )

    def hosted_scene(self, content, scene_id):
        pending = super().hosted_scene(content, scene_id)
        if scene_id == REST_CORNER["enter"] and self.meal_served(self.player_data["rlv2"]["current"]):
            scene = pending["content"]["scene"]
            scene["choices"][MEAL_CHOICE] = 1
            scene["choiceAdditional"][MEAL_CHOICE] = {
                "costs": [], "rewards": [self.item_entry(*item) for item in MEAL_ITEMS],
            }
        return pending

    def select_hosted_scene(self, content, scene_id):
        result = super().select_hosted_scene(content, scene_id)
        if self.request_json.get("choice") == MEAL_CHOICE and self.response.get("result") != 1:
            current = self.player_data["rlv2"]["current"]
            gained = [entry for item in MEAL_ITEMS for entry in self.gain_from_coin(current, *item, "")]
            self.response["items"] = gained
            self.record_coin_gains(gained)
        return result
