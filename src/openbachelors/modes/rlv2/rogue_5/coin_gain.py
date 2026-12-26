"""rogue_5 岁的界园志异: 通宝 won in battles and sold by 诡意行商, taken through the swap screen."""
from random import Random

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util import run_random
from ....util.const_json_loader import const_json_loader
from ....resource.stock_base import log_unsupported
from ..game import roguelike_theme
from ..meta import roguelike_talent_ids
from .coin_effects import copper_supported
from .copper import coin_name, copper_data


THEME = "rogue_5"
# PRTS: base price in ingots by rarity; coins of other rarities are never won or bought.
COIN_PRICES = {"NORMAL": 4, "RARE": 8, "SUPER_RARE": 12}
ANY_RARITY = tuple(COIN_PRICES)
# PRTS: a change into any 厉钱 can also give the two coins without a rarity.
LOW_RARITIES = (*ANY_RARITY, "NONE")
# PRTS: the coins the box starts with, and those which only an event or a 筹谋 upgrade gives.
NOT_WON = frozenset(
    f"rogue_5_copper_{name}" for name in (
        *(f"B_{number:02}" for number in range(1, 11)), "R_06", "S_4", "U_2", "U_3", "U_4", "U_6", "U_8", "U_9",
    )
)
# PRTS: dropped, but not on a shelf.
NOT_SOLD = frozenset(("rogue_5_copper_R_08", "rogue_5_copper_R_09"))
# LOCAL: the rates of a drop, of a 品相 per 难度, and how many coins a shop offers.
DROP_RATE = 0.4
GILD_RATE_PER_GRADE = 0.03
SHOP_COINS = (1, 2)
# PRTS: ordinary battles of the first floors drop 普通 coins only; emergency battles always drop one.
PLAIN_FLOORS = 2
EXTRA_DROP_TALENT = "rogue_5_outbuff_56"
EXTRA_DROP_RATE = 0.25
CHOICE_TALENT = "rogue_5_outbuff_27"


def coin_pool(rarities, excluded=frozenset()):
    """The coins without 品相 of these rarities which can be won, kept to the ones whose effects work."""
    items = roguelike_theme(THEME)["items"]
    pool = []
    for coin_id, row in copper_data():
        name = coin_name(coin_id)
        if (
            row["gildTypeId"] is not None or not coin_id.endswith("_a") or "_change_copper_" in coin_id
            or name in NOT_WON or name in excluded or items[coin_id]["rarity"] not in rarities
        ):
            continue
        if copper_supported(coin_id):
            pool.append(coin_id)
        else:
            log_unsupported(coin_id, "通宝效果尚未实现，不掉落也不出售")
    return pool


def unlike_held(pool, held):
    """The coins of a pool the box may take beside the ones it holds: PRTS, no two of one name or upgrade group.

    An upgraded coin with a 品相 no longer counts. The coins which may repeat are in no pool.
    """
    data = copper_data()
    groups = {
        data[coin_id]["groupId"] for coin_id in held
        if data[coin_id]["gildTypeId"] is None or coin_name(coin_id) not in NOT_WON
    }
    return [coin_id for coin_id in pool if data[coin_id]["groupId"] not in groups]


def exchanged_coins(bag, levels, place, locked=()):
    """{box key: random coin} for {box key: its lucky level or None}; these coins leave the box before the draw.

    locked: coins which count as held, those on the shelves of 易与.
    """
    data, rng = copper_data(), Random(place)
    held = [*locked, *(coin["id"] for key, coin in bag if key not in levels)]
    drawn = {}
    for key, level in levels.items():
        pool = [
            coin_id for coin_id in coin_pool(LOW_RARITIES if level == "LOW" else ANY_RARITY)
            if level in (None, data[coin_id]["luckyLevel"])
        ]
        drawn[key] = rng.choice(unlike_held(pool, held) or pool)
        held.append(drawn[key])
    return drawn


def gilded_coins(coin_id):
    """The 品相 forms of a coin whose effects work."""
    name = coin_name(coin_id)
    forms = []
    for other, row in copper_data():
        if coin_name(other) != name or row["gildTypeId"] is None:
            continue
        if copper_supported(other):
            forms.append(other)
        else:
            log_unsupported(row["gildTypeId"], "品相效果尚未实现，不掉落")
    return forms


def offered_coin(coin_id, grade, rng):
    """The change item which offers the coin, at times with a 品相."""
    if rng.random() < GILD_RATE_PER_GRADE * grade and (forms := gilded_coins(coin_id)):
        coin_id = rng.choice(forms)
    change_map = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][THEME]["copper"]["changeCopperMap"]
    return next(change for change, target in change_map if target == coin_id)


def coin_drops(grade, *, elite, floor, talents, rng, held=()):
    """The reward rows of a won battle, each a list of change items to pick one from."""
    count = int(elite or rng.random() < DROP_RATE)
    if EXTRA_DROP_TALENT in talents:
        count += rng.random() < EXTRA_DROP_RATE
    if not count:
        return []
    pool = unlike_held(coin_pool(COIN_PRICES if elite or floor > PLAIN_FLOORS else ("NORMAL",)), held)
    choices = 2 if CHOICE_TALENT in talents else 1
    return [[offered_coin(coin_id, grade, rng) for coin_id in rng.sample(pool, choices)] for _ in range(count)]


def shop_coins(grade, held):
    """(change item, price) of the coins a shelf offers."""
    items = roguelike_theme(THEME)["items"]
    pool = unlike_held(coin_pool(COIN_PRICES, NOT_SOLD), held)
    picked = run_random.sample(pool, run_random.randint(*SHOP_COINS))
    offered = [offered_coin(coin_id, grade, run_random) for coin_id in picked]
    return [(change, COIN_PRICES[items[change]["rarity"]]) for change in offered]


class CoinRoute:
    # The coins this request won or bought, which still wait for their swap screen.
    yan_won_coins = ()

    def takes_coins(self, current):
        return self.procedural_seed() is not None and "copper" in current["module"]

    def held_coins(self, current):
        return [coin["id"] for _, coin in current["module"]["copper"]["bag"]]

    def battle_drops(self, current, stage_id):
        drops = super().battle_drops(current, stage_id)
        if not self.takes_coins(current):
            return drops
        cursor = current["player"]["cursor"]
        rng = Random(f"{self.procedural_seed()}:yan-coin:{cursor['zone']}:{self.get_current_node()['index']}")
        coins = coin_drops(
            current["game"]["modeGrade"], elite=roguelike_theme(THEME)["stages"][stage_id]["isElite"],
            floor=self.logical_floor(cursor["zone"]), rng=rng,
            talents=roguelike_talent_ids(self.player_data, THEME, current["game"]), held=self.held_coins(current),
        )
        return (*drops, *coins)

    def take_battle_item(self, current, kind, item_id, count):
        if kind != "COPPER":
            return super().take_battle_item(current, kind, item_id, count)
        self.yan_won_coins = (*self.yan_won_coins, item_id)

    def rlv2_chooseBattleReward(self):
        super().rlv2_chooseBattleReward()
        self.offer_coins()

    def add_shop_offers(self, current, offers):
        sold = super().add_shop_offers(current, offers)
        if self.takes_coins(current):
            offers += shop_coins(current["game"]["modeGrade"], self.held_coins(current))
        return sold

    def shop_good_bought(self, current, item_id, order):
        super().shop_good_bought(current, item_id, order)
        if roguelike_theme(THEME)["items"][item_id]["type"] == "COPPER":
            self.yan_won_coins = (*self.yan_won_coins, item_id)

    def buy_goods(self):
        super().buy_goods()
        self.offer_coins()

    def offer_coins(self):
        """Show the swap screen of each coin just taken, over the page it came from: the box holds no more."""
        if not self.yan_won_coins:
            return
        player = self.player_data["rlv2"]["current"]["player"]
        screens = [
            {"index": "e_8", "type": "CHANGE_COPPER", "content": {"changeCopper": {"newCopper": coin}}}
            for coin in self.yan_won_coins
        ]
        self.yan_won_coins = ()
        player["pending"] = [*screens, *player["pending"].copy()]
