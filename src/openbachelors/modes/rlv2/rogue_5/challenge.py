"""rogue_5 岁的界园志异 investigation presets."""
from ..base import Investigation


YAN_COPPERS = "rogue_5_challenge_02"
KEPT_CANDLES = "rogue_5_challenge_09"  # 园外有天: leaving 岁兽残识 keeps the candles
# What its text changes in 是非境; LOCAL: the 35 nodes to find are a map whose outer columns are full.
SKY_SHAPES = {YAN_COPPERS: {"without": ("SACRIFICE",)}, KEPT_CANDLES: {"full": True}}
# LOCAL: "the structure of the garden has changed", not known how: here a gate on each floor, floor -> (portalN, gates).
SKY_GATES = {KEPT_CANDLES: {1: (1, 1), 2: (2, 1), 3: (3, 1), 4: (4, 2)}}


INVESTIGATIONS = {
    YAN_COPPERS: Investigation(starting_relics=()),
    KEPT_CANDLES: Investigation(
        starting_relics=("rogue_5_relic_explore_1", "rogue_5_relic_explore_3"),
        # Officially any of 秋游 (06 to 08); LOCAL: while none of them is built, 炽吾通宝 opens it too.
        prerequisites=(*(f"rogue_5_challenge_{number:02}" for number in (6, 7, 8)), YAN_COPPERS),
    ),
}
