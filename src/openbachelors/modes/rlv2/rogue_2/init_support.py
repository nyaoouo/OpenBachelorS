"""rogue_2 水月与深蓝之树: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import ALL, option


INIT_SUPPORT = InitSupport(
    scene="scene_ro2_startbuff_enter",
    options=(
        option("choice_ro2_startbuff_1", (("rogue_2_shield", 3),)),
        option("choice_ro2_startbuff_2", (("rogue_2_population", 2),)),
        option("choice_ro2_startbuff_3", (("rogue_2_gold", 5),)),
        option("choice_ro2_startbuff_4", (("pool_relic", 1),), (("rogue_2_gold", ALL),)),
        option("choice_ro2_startbuff_5", (("pool_relic", 1),), (("rogue_2_population", 1),)),
        option("choice_ro2_startbuff_6", (("rogue_2_relic_grace_21", 1),)),
        option("choice_ro2_startbuff_7", (("rogue_2_key", 1),)),
        option("choice_ro2_startbuff_8", (("rogue_2_dice", 2),)),
    ),
)
