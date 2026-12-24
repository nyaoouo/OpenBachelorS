"""rogue_5 岁的界园志异: its relics with play of their own, and the layer its coppers give."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..effects import Relic, RelicEffect
from .memory import YAN_SCOPE


def _coins_owned(theme, current, fields):
    if "copper" not in current["module"]:
        return 0
    coins = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"][current["game"]["theme"]]["copper"]["copperData"]
    level = fields["lucky_level"]["valueStr"]
    return sum(coins[coin["id"]]["luckyLevel"] == level for _, coin in current["module"]["copper"]["bag"])


EFFECTS = (RelicEffect(id="layer_copper_owned", owned_layer=_coins_owned),)

RELICS = (
    Relic(id=YAN_SCOPE, own_route=True),
    Relic(id="rogue_5_relic_richg_1", handed_out=True),
    # PRTS: these eight 典训 and the permission card lie only on the shelf of the first floor.
    *(Relic(id=f"rogue_5_relic_legacy_{number}", first_floor=True) for number in range(1, 10)),
)
