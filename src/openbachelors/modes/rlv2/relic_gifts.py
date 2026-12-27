"""What held relics give apart from battles: on a purchase, a sacrifice, a scout's return, a new floor or on pickup."""
from random import Random

from . import theme_of
from .effects import RelicEffect
from .game import roguelike_theme
from .items import available_run_relics
from .relics import relic_fields
from .shop import on_sale


BOUGHT, SACRIFICED = "gift_on_buy", "gift_on_sacrifice"
SCOUT_RETURNED = "expedition_extra_random_reward"
FLOOR_ENTERED = "zone_into_reward"


def gifts(theme, inventory, key):
    """(item id, count) of every held row of this effect."""
    for fields in relic_fields(theme, inventory, key):
        yield fields["id"]["valueStr"], int(fields["count"]["value"])


def zone_rows(theme, inventory, key, zone_id, **options):
    """(item id, count) of the held rows of a `zone_into_*` effect for this zone; options as for relic_fields."""
    for fields in relic_fields(theme, inventory, key, **options):
        if fields["zone"]["valueStr"] == zone_id:
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def pickup_pools(theme, item_id, pools):
    """The ids of `pools` a relic draws from when it is gained, one entry per item."""
    if theme["items"][item_id]["type"] != "RELIC" or item_id not in theme["relics"]:
        return
    for _, buff in theme["relics"][item_id]["buffs"]:
        fields = {field["key"]: field for _, field in buff["blackboard"]}
        if buff["key"] == "immediate_reward" and fields["id"]["valueStr"] in pools:
            yield from [fields["id"]["valueStr"]] * int(fields["count"]["value"])


def small_relic(run, rng):
    """Local: the table does not define 小玩意; read as an ordinary relic the run may still get and no open shop sells."""
    current = run.player_data["rlv2"]["current"]
    theme = roguelike_theme(run.theme_id)
    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    shelf = on_sale(current)
    pool = [item_id for item_id, rarity in relics if rarity == "NORMAL" and item_id not in shelf]
    return rng.choice(pool) if pool else None


class RelicGifts:
    """The moments of a run which pays these gifts; a theme lists it before NodeSceneRoute.

    Its pools stand in Theme.gift_pools; the theme calls pay_floor_gifts when it enters a floor.
    """

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening:
            pools = theme_of(self.theme_id).gift_pools
            for number, pool_id in enumerate(pickup_pools(roguelike_theme(self.theme_id), item_id, pools)):
                rng = Random(f"{self.procedural_seed()}:relic-pool:{item_id}:{number}")
                if (drawn := pools[pool_id](self, rng)) is not None:
                    self.pay_relic_items(self.player_data["rlv2"]["current"], [(drawn, 1)])
        return slot

    def shop_good_bought(self, current, item_id, order):
        super().shop_good_bought(current, item_id, order)
        self.pay_relic_items(current, list(gifts(roguelike_theme(self.theme_id), current["inventory"], BOUGHT)))

    def relic_sacrificed(self, current, item_id):
        super().relic_sacrificed(current, item_id)
        self.pay_relic_items(current, list(gifts(roguelike_theme(self.theme_id), current["inventory"], SACRIFICED)))

    def scout_extras(self, current, floor, inst_id):
        rng = Random(f"{self.procedural_seed()}:expedition-extra:{floor}:{inst_id}")
        return [
            *super().scout_extras(current, floor, inst_id),
            *([fields["id"]["valueStr"], rng.randint(int(fields["min"]["value"]), int(fields["max"]["value"]))]
              for fields in relic_fields(roguelike_theme(self.theme_id), current["inventory"], SCOUT_RETURNED)),
        ]

    def pay_floor_gifts(self, current, zone_id):
        """Pay what the relics give on entering the zone; returns the credited rewards."""
        rows = zone_rows(roguelike_theme(self.theme_id), current["inventory"], FLOOR_ENTERED, zone_id)
        return self.pay_relic_items(current, list(rows))


def _paid_here(theme, fields, troop):
    theme_id = theme["gameConst"]["goldItemId"].removesuffix("_gold")
    return issubclass(theme_of(theme_id).manager, RelicGifts)


EFFECTS = tuple(
    RelicEffect(id=key, droppable=_paid_here) for key in (BOUGHT, SACRIFICED, SCOUT_RETURNED, FLOOR_ENTERED)
)
