"""rogue_1 傀影与猩红孤钻, module CAPSULE: 剧目, one held at a time, for the floor it was found on.

Table: details.rogue_1.capsuleDict (maskType: the node it acts on), with capsuleProb and redCapsuleProb of each
stage. No route: the client claims one as a battle reward. Waiting medals: medal_rogue_1_05 and the set 01.
"""
from random import Random

from ....util.faketime import faketime
from ....util.helper import get_char_num_id
from ....util.player_data import player_data_template
from ..base import ThemeModule
from ..battle_report import report_events
from ..game import RUN_PROGRESS, roguelike_theme
from ..medals import record_archive_item
from ..relics import BATTLE_NODES
from ..shop import shop_content
from .buffs import NON_LEADERS, battle_buffs, global_row
from .chests import CHEST_GOLD, chest_groups, chest_places, kept_chests
from .relics import relic_candidates


KIND = "CAPSULE"
ORDINARY = range(1, 14)
RED = range(14, 27)
# NORMAL grade from which the drop is a 猩红 one.
RED_GRADE = 6
# Chance that 猩红《初晓》 or 《金羽兽》 pays; ours.
RED_INCIDENT_CHANCE = 0.5
# Ingots which 猩红《湖中至宝》 adds to each 无主的财富 kept.
MORE_CHEST_GOLD = 5
# 罗德岛精英干员, as the table lists them for the squad rogue_5_band_23_5.
ELITE_OPERATORS = (
    "char_508_aguard", "char_509_acast", "char_510_amedic", "char_511_asnipe", "char_513_apionr",
)
# What entering a 幕间余兴 pays under 猩红《欢欣鼓舞》.
ENTERTAINMENT_PAY = (("hp", 3), ("population", 3), ("gold", 3))
REFUND_CHANCE = 0.5
# 《梦中奇缘》 gives one of these, the 猩红 one a `_red` ticket (6 星 for sure).
TICKETS = tuple(f"rogue_1_recruit_ticket_{name}" for name in (
    "pioneer", "warrior", "tank", "sniper", "caster", "support", "medic", "special",
))
RED_TICKETS = tuple(f"rogue_1_recruit_ticket_{name}_red" for name in (
    "pioneer", "warrior", "tank", "sniper", "caster", "support", "medic", "redecial",
))
# The tables below are keyed by the number of the 剧目.
BUFFS = {
    1: (("level_life_point_add", {"value": 5.0}),),
    6: (("char_attribute_mul", {"atk": 0.15, "max_hp": 0.15}),),
    8: (global_row("enemy_move_speed_down", move_speed=-0.5, **NON_LEADERS),),
    15: (global_row(
        "rogue_1_encore_vultres_kill", value=-1.0,
        **{"selector.char": "trap_051_vultres", "selector.profession": "trap"},
    ),),
    19: (("char_attribute_mul", {"atk": 0.3, "max_hp": -0.3}),),
    20: (("level_hidden_group_enable", {"key": "extra"}),),
    21: (
        global_row("enemy_max_hp_down", max_hp=2.0, **NON_LEADERS),
        global_row("enemy_move_speed_down", move_speed=-0.75, **NON_LEADERS),
    ),
}
# factors on the (experience, ingots) of a won battle
EARNING = {2: (1, 1.5), 3: (2, 1)}
# what a 不期而遇 pays on entry: (resource, count); the 猩红 ones by chance, None = a random relic
INCIDENT_PAY = {9: ("hp", 1), 10: ("gold", 3)}
RED_INCIDENT_PAY = {22: None, 23: ("gold", 10)}
# purchases of one shop before the gift, and the rarity of the gift
SHOP_GIFTS = {4: (1, None), 17: (2, "SUPER_RARE")}
# factor on the rewards of a 安全的角落
REST_TIMES = {12: 2, 25: 3}


def _item_id(number):
    return f"rogue_1_capsule_{number}"


def _acts_on(mask, node_type):
    return node_type in BATTLE_NODES.values() if mask == "BATTLES" else node_type == mask


def capsule_price(number, good, rng):
    """What a good of the shelf costs under 《狂野之金》 (11: half) or its 猩红 one (24: anew each time)."""
    if number == 11:
        return int(good["priceCount"] * 0.5)
    return int(good["origCost"] * rng.uniform(0.1, 1.5))


class CapsuleRoute:
    """Drop, use and end of the 剧目."""

    capsule_life_lost = False

    def held_capsule(self, current):
        buff = current["buff"]
        return buff["capsule"] if "capsule" in buff else None

    def capsule_number(self, current):
        """The number of the held 剧目 while it acts on the node under the cursor, else None."""
        capsule = self.held_capsule(current)
        if not capsule or not capsule["active"]:
            return None
        return int(capsule["id"].rpartition("_")[2])

    def drop_capsule(self, current):
        current["buff"]["capsule"] = None

    def enter_capsule(self, current, node_type):
        """Start the held 剧目 if it acts on this node; its number, once per node."""
        capsule = self.held_capsule(current)
        if not capsule or capsule["active"]:
            return None
        mask = roguelike_theme(self.theme_id)["capsuleDict"][capsule["id"]]["maskType"]
        if not _acts_on(mask, node_type):
            return None
        current["buff"]["capsule"]["active"] = True
        return self.capsule_number(current)

    def capsule_rng(self, current, purpose):
        cursor = current["player"]["cursor"]
        return Random(f"{self.procedural_seed()}:{purpose}:{cursor['zone']}:{self.get_current_node()['index']}")

    def give_capsule_relic(self, current, rng, *, rarity=None, troop=None):
        if pool := relic_candidates(self.theme_id, current, rarity=rarity, troop=troop):
            self.give_relic(rng.choice(pool))

    def pay_capsule_cost(self, current, kind, count):
        item_id = f"{self.theme_id}_{kind.lower()}"
        self.pay_node_cost(current, {"id": item_id, "type": kind, "count": count})

    def node_types_ahead(self, current):
        """The type names of the nodes which can still be reached on this floor."""
        nodes = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]["nodes"]
        queue, seen, types = [self.get_current_node()], set(), set()
        while queue:
            for pos in queue.pop()["next"].copy():
                key = self.get_node_idx(pos["x"], pos["y"])
                if key in nodes and key not in seen:
                    seen.add(key)
                    queue.append(nodes[key])
                    types.add(self.node_type_name(nodes[key]))
        return types

    def draw_capsule(self, current, stage_id):
        theme = roguelike_theme(self.theme_id)
        stage, game = theme["stages"][stage_id], current["game"]
        red = game["mode"] == "NORMAL" and game["modeGrade"] >= RED_GRADE
        rng = self.capsule_rng(current, f"capsule:{stage_id}")
        if rng.random() >= stage["redCapsuleProb" if red else "capsuleProb"]:
            return None
        ahead = self.node_types_ahead(current)
        pool = [
            item_id for item_id in map(_item_id, RED if red else ORDINARY)
            if any(_acts_on(theme["capsuleDict"][item_id]["maskType"], node_type) for node_type in ahead)
        ]
        return rng.choice(pool) if pool else None

    def take_battle_item(self, current, kind, item_id, count):
        if kind != KIND:
            return super().take_battle_item(current, kind, item_id, count)
        current["buff"]["capsule"] = {"id": item_id, "ts": int(faketime()), "active": False}
        record_archive_item(self.player_data["rlv2"]["outer"][self.theme_id]["collect"], "capsule", item_id)
        self.record_node_fact("capsule_gain", itemId=item_id)

    def battle_drops(self, current, stage_id):
        rows = list(super().battle_drops(current, stage_id))
        number = self.capsule_number(current)
        if number == 20 or number == 16 and self.capsule_life_lost:
            if pool := relic_candidates(self.theme_id, current, troop=current["troop"]):
                rows.append([self.capsule_rng(current, "capsule-relic").choice(pool)])
        if capsule_id := self.draw_capsule(current, stage_id):
            rows.append([capsule_id])
        return rows

    def start_battle_pending(self, *, bound_stage_id=None):
        if self.player_data.is_opening:
            current = self.player_data["rlv2"]["current"]
            stage = roguelike_theme(self.theme_id)["stages"][self.node_stage(self.get_current_node())]
            node_type = "BATTLE_BOSS" if stage["isBoss"] else "BATTLE_ELITE" if stage["isElite"] else "BATTLE_NORMAL"
            if self.enter_capsule(current, node_type) == 14:
                self.pay_capsule_cost(current, "HP", 5)
        super().start_battle_pending(bound_stage_id=bound_stage_id)
        if self.player_data.is_opening:
            self.prepare_capsule_battle(current, stage)

    def prepare_capsule_battle(self, current, stage):
        """What the held 剧目 changes in the battle which has just been opened, besides its buffs."""
        number = self.capsule_number(current)
        if number not in (7, 15):
            return
        pending = current["player"]["pending"].copy()
        battle = pending[0]["content"]["battle"]
        if number == 7:
            battle["tmpChar"] = self.supporting_operators(current)
        else:
            battle["goldTrapCnt"] = chest_places(stage)
        current["player"]["pending"] = pending

    def supporting_operators(self, current):
        """One 精英干员 who is not in the squad, for this battle only; none when all are."""
        held = {char["charId"] for _, char in current["troop"]["chars"]}
        pool = [char_id for char_id in ELITE_OPERATORS if char_id not in held]
        if not pool:
            return []
        char_id = self.capsule_rng(current, "capsule-operator").choice(pool)
        inst_id = self.get_next_char_inst_id()
        char = self.run_recruit_option(
            player_data_template["troop"]["chars"][str(get_char_num_id(char_id))].copy(), inst_id, limited=False,
        )
        char.update(type="FREE", troopInstId=inst_id)
        return [char]

    def accepted_battle_route_reward(self, current, stage_id, result, reward):
        if result[0] and self.capsule_number(current) == 15:
            theme = roguelike_theme(self.theme_id)
            events = report_events(self.player_data, self.request_json, stage_id, True)
            kept = kept_chests(theme, chest_places(theme["stages"][stage_id]), events)
            gold = self.floor_gain(current, "GOLD", CHEST_GOLD + MORE_CHEST_GOLD)
            reward["rewards"].extend(chest_groups(theme, kept, gold, len(reward["rewards"])))
        return super().accepted_battle_route_reward(current, stage_id, result, reward)

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        if not self.player_data.is_opening:
            return buffs
        return buffs + battle_buffs(BUFFS.get(self.capsule_number(self.player_data["rlv2"]["current"]), ()))

    def capsule_earning(self, current, experience, gold):
        more_experience, more_gold = EARNING.get(self.capsule_number(current), (1, 1))
        return experience * more_experience, int(gold * more_gold + 0.5)

    def apply_route_battle_life(self, current, won, hp, remaining_hp):
        super().apply_route_battle_life(current, won, hp, remaining_hp)
        self.capsule_life_lost = remaining_hp is not None and remaining_hp < hp["current"]

    def pay_squad_battle(self, current, progress, earn):
        super().pay_squad_battle(current, progress, earn)
        number = self.capsule_number(current)
        if number is None:
            return
        if number == 14:
            hp = current["player"]["property"]["hp"]
            life = hp["current"]
            self.pay_capsule_gain(current, "hp", 10)
            earn["hp"] += hp["current"] - life
        self.drop_capsule(current)

    def pay_relic_node_rewards(self, theme, current, node_type):
        super().pay_relic_node_rewards(theme, current, node_type)
        # A battle starts its 剧目 with the battle itself.
        if node_type in BATTLE_NODES.values():
            return
        number = self.enter_capsule(current, node_type)
        if number in INCIDENT_PAY:
            self.pay_capsule_gain(current, *INCIDENT_PAY[number])
            self.drop_capsule(current)
        elif number in RED_INCIDENT_PAY:
            self.red_incident_capsule(current, RED_INCIDENT_PAY[number])
        elif number == 18:
            self.pay_capsule_cost(current, "HP", 2)
            self.add_run_ticket(self.capsule_rng(current, "capsule-ticket").choice(RED_TICKETS), "scene")
        elif number == 26:
            for resource, count in ENTERTAINMENT_PAY:
                self.pay_capsule_gain(current, resource, count)
        elif number == 25:
            prop = current["player"]["property"]
            self.pay_capsule_cost(current, "HP", prop["hp"]["current"] // 2)
            self.pay_capsule_cost(current, "GOLD", prop["gold"] // 2)

    def pay_capsule_gain(self, current, resource, count):
        self.pay_relic_items(current, [(f"{self.theme_id}_{resource}", count)])

    def waives_entertainment_cost(self):
        return self.capsule_number(self.player_data["rlv2"]["current"]) == 13

    def use_entertainment_waiver(self):
        self.drop_capsule(self.player_data["rlv2"]["current"])

    def refunds_entertainment(self):
        current = self.player_data["rlv2"]["current"]
        return (
            self.capsule_number(current) == 26
            and self.capsule_rng(current, "capsule-refund").random() < REFUND_CHANCE
        )

    def red_incident_capsule(self, current, pay):
        rng = self.capsule_rng(current, "capsule-incident")
        if rng.random() >= RED_INCIDENT_CHANCE:
            self.pay_capsule_cost(current, "HP", 1)
            # It is kept for the next 不期而遇.
            current["buff"]["capsule"]["active"] = False
            return
        if pay is None:
            self.give_capsule_relic(current, rng)
        else:
            self.pay_capsule_gain(current, *pay)
        self.drop_capsule(current)

    def rlv2_moveTo(self):
        known = self.recruit_slots()
        result = super().rlv2_moveTo()
        if self.recruit_slots() != known:
            self.surface_new_tickets(known, "SCENE")
        return result

    def scale_node_gain(self, current, node, item_id, count):
        count = super().scale_node_gain(current, node, item_id, count)
        return count * REST_TIMES.get(self.capsule_number(current), 1)

    def select_hosted_scene(self, content, scene_id):
        super().select_hosted_scene(content, scene_id)
        current = self.player_data["rlv2"]["current"]
        if (
            content.kind != "REST" or scene_id != "scene_rest_enter" or self.response.get("result") == 1
            or self.capsule_number(current) != 5
        ):
            return
        known = self.recruit_slots()
        self.add_run_ticket(self.capsule_rng(current, "capsule-ticket").choice(TICKETS), "scene")
        self.surface_new_tickets(known, "SCENE")
        self.drop_capsule(current)

    def move_to_shop(self):
        super().move_to_shop()
        if not self.player_data.is_opening:
            return
        current = self.player_data["rlv2"]["current"]
        if self.capsule_number(current) in (11, 24):
            pending = current["player"]["pending"].copy()
            self.reprice_shop(current, shop_content(pending[0])["goods"], 0)
            current["player"]["pending"] = pending

    def reprice_shop(self, current, goods, bought):
        number = self.capsule_number(current)
        rng = self.capsule_rng(current, f"capsule-price:{bought}")
        for good in goods:
            if good["count"] > 0:
                good["priceCount"] = capsule_price(number, good, rng)
                good["displayPriceChg"] = good["priceCount"] != good["origCost"]

    def save_shop(self, current, event, shop):
        super().save_shop(current, event, shop)
        number = self.capsule_number(current)
        if number not in (4, 17, 24):
            return
        zone, node_id = current["player"]["cursor"]["zone"], self.get_current_node()["index"]
        bought = sum(
            fact["kind"] == "shop_purchase" and fact.get("zoneIndex") == zone and fact["nodeId"] == node_id
            for fact in self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        )
        if number == 24:
            self.reprice_shop(current, shop["goods"], bought)
        elif bought >= SHOP_GIFTS[number][0]:
            rng, rarity = self.capsule_rng(current, "capsule-shop"), SHOP_GIFTS[number][1]
            self.give_capsule_relic(current, rng, rarity=rarity, troop=current["troop"])
            self.drop_capsule(current)

    def node_left(self, current, node):
        super().node_left(current, node)
        if self.capsule_number(current) is not None:
            self.drop_capsule(current)

    def floor_entered(self, current):
        super().floor_entered(current)
        if self.held_capsule(current):
            self.drop_capsule(current)


ENTRY = ThemeModule(id=KIND)
