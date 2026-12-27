"""rogue_5 岁的界园志异, module SKY: 筹谋, where 通宝 are swapped for life (掷钱) and get a 品相 for ingots (置钱)."""
from functools import cache
from random import Random

from ....util.faketime import faketime
from ...run_economy import economy
from ..game import roguelike_pending, roguelike_theme
from ..incident import LEAVE, next_scene
from ..nodes import node_scene
from .coin_effects import copper_supported
from .coin_gain import coin_pool, unlike_held
from .copper import coin_name, first_layer, gild_target, next_coin_key
from .relics import SKY_CANDLE
from .sky import SCENES, SKY_SCENES, in_sky
from .sky_nodes import SkyNode
from .sky_shop import shelf_coins
from .squads import squad_fields


THEME = "rogue_5"
SCENE, CHOICE, COIN = "scene_ro5_", "choice_ro5_", "rogue_5_copper_"
LIFE, INGOTS = "rogue_5_hp", "rogue_5_gold"
# The option and the life of each swap of a visit; the last one stays. 花团锦簇分队 takes its own from the third on.
SWAPS = (("swpp_1", 1), ("swpp_6", 1), ("swpp_13", 2), ("swpp_16", 2), ("swpp_19", 3))
FLAT_SWAP = ("swpp_122", 1)
FLAT_BUFF, FLAT_KEY = "set_choice_dynamic_param", "ro5_swpp_band"
# The options which take a drawn coin, by swap, and their scene: for a coin of the highest rarity and for the others.
TAKE_SUPER = ("swpp_3", ("swpp_3", "swpp_12", "swpp_15", "swpp_18", "swpp_21"))
TAKE = ("swpp_2", ("swpp_2", "swpp_11", "swpp_14", "swpp_17", "swpp_20"))
# The scene of a coin with an upgrade, and what it becomes with the 品相 it had.
UPGRADES = {
    "U_1": ("swpp_4", ("U_2",)), "U_3": ("swpp_7", ("U_4",)), "U_5": ("swpp_8", ("U_6",)),
    "U_7": ("swpp_9", ("U_8", "U_9")),
}
RESULTS = ("swpp_2", "swpp_3", "swpp_4", "swpp_7", "swpp_8", "swpp_9")
# PRTS 藏钱木盒, 通宝交换规则: a coin is swapped for one of its rarity, but for these.
SWAPPED_AS_SUPER = ("R_09", "R_15")
NOT_BY_RARITY = frozenset(f"{COIN}{name}" for name in ("F_09", "F_10", "F_11", "F_12", "F_13", "F_14", "R_09"))
REPEATED = ("B_06", "B_07", "B_08", "B_09", "B_10")
ALSO = {
    "NORMAL": REPEATED, "RARE": ("F_09", "F_12", "F_13", "F_14", "R_10"),
    "SUPER_RARE": ("F_10", "F_11", "R_09", "R_14", "R_15"),
}
# The options which swap the whole box, with the lucky level they draw from.
SWAP_BOX = {"swpp_124": None, "swpp_125": "HIGH", "swpp_126": "LOW"}
SWAP_BOX_LIFE = 5
# The 品相 (rogue_5_gild_*) of the three options of each round, by scene family, in the order of the table.
GILD_ROUNDS = {
    1: ((4, 7, 6), (4, 6, 7), (4, 6, 7)), 2: ((7, 8, 6), (7, 6, 8), (7, 6, 8)), 3: ((7, 9, 6), (7, 6, 9), (7, 6, 9)),
    4: ((7, 10, 8), (7, 8, 10), (7, 8, 10)), 5: ((4, 9, 8), (4, 8, 9), (4, 8, 9)),
    6: ((8, 9, 10), (8, 10, 9), (8, 10, 9)), 7: ((4, 6, 10), (4, 10, 6), (4, 10, 6)),
}
GILD_PRICES = (3, 6, 10)
GILDS = {
    f"gild{family}_{1 + 4 * number + slot}": (f"rogue_5_gild_{gild}", GILD_PRICES[number])
    for family, rounds in GILD_ROUNDS.items() for number, row in enumerate(rounds) for slot, gild in enumerate(row)
}
GILD_BOX = {
    f"gild8_{option}": f"rogue_5_gild_{gild}"
    for option, gild in ((1, 4), (6, 5), (7, 6), (8, 7), (9, 8), (10, 9), (11, 10))
}
GILD_BOX_ANY = "gild8_2"
LIGHT = "rogue_5_gild_4"  # 引光, a candle when the coin joins the box
PRICES = {**{name: (LIFE, count) for name, count in (*SWAPS, FLAT_SWAP)},
          **{name: (INGOTS, price) for name, (_, price) in GILDS.items()}}


@cache
def upgrade_options():
    """{upgraded coin: the option of each swap of a visit which takes it}."""
    options = {}
    for choice_id, row in roguelike_theme(THEME)["choices"]:
        if choice_id.startswith(f"{CHOICE}swpp_") and (coin_id := row["displayData"]["itemId"]) is not None:
            options.setdefault(coin_id, []).append(choice_id)
    return options


def swapped_coin(given, held, shelved, rng):
    """(whether it is one of the highest rarity, the coin drawn for a given one)."""
    name = coin_name(given).removeprefix(COIN)
    rarity = "SUPER_RARE" if name in SWAPPED_AS_SUPER else roguelike_theme(THEME)["items"][given]["rarity"]
    also = [coin_id for other in ALSO[rarity] if copper_supported(coin_id := f"{COIN}{other}_a")]
    pool = [*dict.fromkeys((*coin_pool((rarity,), NOT_BY_RARITY), *also))]
    repeated = [coin_id for coin_id in also if coin_name(coin_id).removeprefix(COIN) in REPEATED]
    free = dict.fromkeys((*unlike_held(pool, [*held, *shelved]), *repeated))
    return rarity == "SUPER_RARE", rng.choice([*free] or pool)


def visit(route, current, node_id, record):
    record.update(visits=record.get("visits", 0) + 1, swaps=0)
    route.show_story_scene(f"{SCENE}swpp_enter")


NODES = (SkyNode(id="SACRIFICE", type=64, opened=visit),)


class SwapScenes:
    """天圆地方 and the scenes of 置钱 behind it, by the coins given in this visit."""

    kind = SCENES

    def options(self, route, scene_id, record):
        name = scene_id.removeprefix(SCENE)
        family, _, number = name.partition("_")
        if family == "gild8":
            return [record["gildBox"], GILD_BOX_ANY, "gild8_3"] if number == "3" else ["gild8_5"]
        if family != "swpp":
            if number not in ("enter", "2", "3"):
                return []
            first = {"enter": 1, "2": 5, "3": 9}[number]
            whole = ["gild8_4"] if first == 1 and route.whole_box_offered("gild") else []
            return [*(f"{family}_{first + slot}" for slot in range(3)), *whole, f"{family}_{4 if first == 1 else 8}"]
        if name in RESULTS:
            return [choice.removeprefix(CHOICE) for choice in record["offer"]]
        if number == "117":
            return [*SWAP_BOX, "swpp_5"]
        if number in ("5", "118", "119", "120"):
            return []
        # 置钱 is offered before the first swap of a visit, and once by a node.
        gild = ["swpp_127"] if number == "enter" and "gild" not in record else []
        whole = ["swpp_123"] if route.whole_box_offered("swap") else []
        return [route.next_swap()[0], *gild, *whole, "swpp_5"]

    def scene(self, route, scene_id, record):
        names = self.options(route, scene_id, record)
        choices = [f"{CHOICE}{name}" for name in names] or [LEAVE]
        offer = record.get("offer", {})
        pending = node_scene(
            THEME, scene_id, choices, {choice: [(offer[choice], 1)] for choice in choices if choice in offer},
            {choice: self.costs(route, scene_id, choice, record) for choice in choices},
        )
        current = route.player_data["rlv2"]["current"]
        for name in names:
            if name in PRICES and not route.can_pay(current, route.item_entry(*PRICES[name])):
                pending["content"]["scene"]["choices"][f"{CHOICE}{name}"] = 0
        return pending

    def rewards(self, route, scene_id, choice_id, record):
        return []

    def costs(self, route, scene_id, choice_id, record):
        """What an option takes at once; a swap and a 品相 are paid when the coin is picked."""
        name = choice_id.removeprefix(CHOICE)
        if name == "swpp_125":
            return [(INGOTS, route.player_data["rlv2"]["current"]["player"]["property"]["gold"])]
        return [(LIFE, SWAP_BOX_LIFE)] if name == "swpp_126" else []

    def chosen(self, route, record, scene_id, choice_id):
        name = choice_id.removeprefix(CHOICE)
        current = route.player_data["rlv2"]["current"]
        if name in GILDS:
            gild, price = GILDS[name]
            record["gilding"] = choice_id
            content = {"gildCopper": {"type": gild, "cost": price, "priceId": INGOTS}}
            return {"index": "e_8", "type": "GILD_COPPER", "content": content}
        if name in PRICES:
            content = {"type": "COPPER", "cost": PRICES[name][1], "priceId": LIFE, "_choiceId": choice_id}
            return {"index": "e_8", "type": "SACRIFICE", "content": {"sacrifice": content}}
        rng = Random(f"{route.swap_place()}:{name}")
        if name == "swpp_127":
            record["gild"] = rng.choice([*GILD_ROUNDS])
            return next_scene(f"{SCENE}gild{record['gild']}_enter")
        if name == "gild8_4":
            record["gildBox"] = rng.choice([*GILD_BOX])
            return next_scene(f"{SCENE}gild8_3")
        if name in GILD_BOX or name == GILD_BOX_ANY:
            route.gild_box(current, GILD_BOX.get(name), rng)
        elif name in SWAP_BOX:
            route.agent_reroll_coins(
                current, SWAP_BOX[name], f"{route.swap_place()}:{name}", locked=shelf_coins(route.sky_progress()),
            )
        elif choice_id in record.get("offer", {}):
            route.take_swapped_coin(current, record, choice_id)
        return None


SWAP_SCENES = SwapScenes()


class SkySwapRoute:
    """筹谋 on a run of rogue_5."""

    # Set within a request: what the coins of the option taken gave.
    swap_gains = ()

    def hosted_content(self, scene_id):
        if (
            self.player_data.is_opening and scene_id.startswith((f"{SCENE}swpp_", f"{SCENE}gild"))
            and in_sky(self.player_data["rlv2"]["current"])
        ):
            return SWAP_SCENES
        return super().hosted_content(scene_id)

    def node_record(self, content, *, create=False):
        return super().node_record(SKY_SCENES if content is SWAP_SCENES else content, create=create)

    def select_hosted_scene(self, content, scene_id):
        super().select_hosted_scene(content, scene_id)
        if self.swap_gains:
            self.response["items"] = [*self.swap_gains, *self.response.get("items", ())]

    def swap_place(self):
        """The seed of what is drawn between two swaps of a visit."""
        record, zone = self.node_record(SWAP_SCENES), self.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
        node_id = self.get_current_node()["index"]
        return f"{self.procedural_seed()}:sky-swap:{zone}:{node_id}:{record['visits']}:{record['swaps']}"

    def whole_box_offered(self, what):
        return Random(f"{self.swap_place()}:whole-{what}").random() < economy("sky.whole_box_chance")

    def next_swap(self):
        """(option, life) of the next swap of this visit."""
        swaps = self.node_record(SWAP_SCENES)["swaps"]
        flat = any(
            fields["key"]["valueStr"] == FLAT_KEY
            for fields in squad_fields(self.player_data["rlv2"]["current"], FLAT_BUFF)
        )
        return FLAT_SWAP if flat and swaps >= 2 else SWAPS[min(swaps, len(SWAPS) - 1)]

    def rlv2_sacrificeChoice(self):
        current = self.player_data["rlv2"]["current"]
        if not in_sky(current):
            return super().rlv2_sacrificeChoice()
        key = self.request_json.get("choice")
        leave = bool(self.request_json.get("leave")) or key in (None, "")
        spent = self.stash_state().setdefault("copperChanged", [])
        pending = roguelike_pending(current, "SACRIFICE")
        if pending is None:
            if roguelike_pending(current, "SCENE") is None or not leave and key not in spent:
                return self.refuse_node_choice()
            # The reply was lost.
            self.replay_state(current, grants=True)
            gone = {} if leave else {"rlv2": {"current": {"module": {"copper": {"bag": [key]}}}}}
            return self.movement_response(deleted=gone)
        if leave:
            current["player"]["pending"] = current["player"]["pending"].copy()[1:]
            return None
        bag = current["module"]["copper"]["bag"]
        if key not in bag or not roguelike_theme(THEME)["items"][bag[key]["id"]]["canSacrifice"]:
            return self.refuse_node_choice()
        price = pending["content"]["sacrifice"]["cost"]
        self.pay_node_cost(current, self.item_entry(LIFE, price))
        self.record_item("item_spend", LIFE, price, "yan_swap")
        lost = bag[key].copy()
        del bag[key]
        spent.append(key)
        scene, offer = self.swap_offer(current, lost["id"])
        self.node_record(SWAP_SCENES).update(lost={"key": key, "coin": lost}, offer=offer)
        self.show_story_scene(f"{SCENE}{scene}")
        return None

    def swap_offer(self, current, given):
        """(scene, {option: coin}) for a coin which was given."""
        number = min(self.node_record(SWAP_SCENES)["swaps"], len(SWAPS) - 1)
        name, form = coin_name(given).removeprefix(COIN), given.rpartition("_")[2]
        if name in UPGRADES:
            scene, names = UPGRADES[name]
            coins = [f"{COIN}{other}_{form}" for other in names]
            return scene, {upgrade_options()[coin_id][number]: coin_id for coin_id in coins}
        highest, coin_id = swapped_coin(
            given, self.held_coins(current), shelf_coins(self.sky_progress()), Random(f"{self.swap_place()}:{given}"),
        )
        scene, options = TAKE_SUPER if highest else TAKE
        return scene, {f"{CHOICE}{options[number]}": coin_id}

    def take_swapped_coin(self, current, record, choice_id):
        """The new coin joins the box in place of the one given."""
        bag, lost = current["module"]["copper"]["bag"], record.pop("lost")
        coin_id = record.pop("offer")[choice_id]
        record["swaps"] += 1
        new_key = next_coin_key(bag, self.stash_state()["copperChanged"])
        bag[new_key] = {
            "id": coin_id, "isDrawn": False, "layer": first_layer(coin_id), "countDown": 0, "ts": int(faketime()),
        }
        gained = self.coin_swapped(current, lost["coin"], new_key)
        for fields in squad_fields(current, "copper_change_reward"):
            for reward in self.gain_from_coin(current, fields["id"]["valueStr"], int(fields["count"]["value"]), ""):
                gained.append(reward)
                self.record_item("item_gain", reward["id"], reward["count"], "yan_copper_change")
        self.sync_redraw_cost(current)
        self.record_node_fact(
            "copper_change", coinKey=lost["key"], newKey=new_key, coinId=coin_id, lostId=lost["coin"]["id"],
        )
        self.swap_gains = gained

    def light_coins(self, current, count):
        """LOCAL: a coin which gets 引光 in the box counts as joining it, else the option would give nothing."""
        self.swap_gains = self.gain_from_coin(current, SKY_CANDLE, count, "")
        self.record_coin_gains(self.swap_gains)

    def gild_box(self, current, gild, rng):
        """Give every coin this 品相, or each a random one, in place of what it had; no coin stays thrown."""
        lit = 0
        for key, coin in current["module"]["copper"]["bag"]:
            kind = gild or rng.choice([*GILD_BOX.values()])
            coin["isDrawn"] = False
            if (target := gild_target(coin["id"], kind)) is None:
                continue
            plain, coin["id"] = coin["id"], target
            lit += kind == LIGHT
            self.record_node_fact("copper_gild", coinKey=key, coinId=target, plainId=plain, gildType=kind)
        self.box_changed(current)
        self.sync_redraw_cost(current)
        self.light_coins(current, lit)

    def rlv2_gildYanCopper(self):
        current = self.player_data["rlv2"]["current"]
        if in_sky(current):
            bag, key = current["module"]["copper"]["bag"], str(self.request_json.get("choice"))
            # PRTS: a coin which 筹谋 does not take gets no 品相 here either.
            if key in bag and not roguelike_theme(THEME)["items"][bag[key]["id"]]["canSacrifice"]:
                return self.denied_copper()
        return super().rlv2_gildYanCopper()

    def close_gild_event(self, current, left):
        if not in_sky(current):
            return super().close_gild_event(current, left)
        page, *below = current["player"]["pending"].copy()
        if left:
            current["player"]["pending"] = below
            return
        if page["content"]["gildCopper"]["type"] == LIGHT:
            self.light_coins(current, 1)
            self.response["items"] = self.swap_gains
        choice_id = self.node_record(SWAP_SCENES)["gilding"]
        self.show_story_scene(roguelike_theme(THEME)["choices"][choice_id]["nextSceneId"])
