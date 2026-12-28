"""rogue_3 探索者的银凇止境: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import ALL, option


INIT_SUPPORT = InitSupport(
    scene="scene_ro3_startbuff_enter",
    options=(
        option("choice_ro3_startbuff_1", (("rogue_3_shield", 3),)),
        option("choice_ro3_startbuff_2", (("rogue_3_population", 2),)),
        option("choice_ro3_startbuff_3", (("rogue_3_gold", 5),)),
        option("choice_ro3_startbuff_4", (("pool_relic", 1),), (("rogue_3_gold", ALL),)),
        option("choice_ro3_startbuff_5", (("pool_relic", 1),), (("rogue_3_population", 1),)),
        option("choice_ro3_startbuff_6", (("rogue_3_relic_legacy_30", 1),)),
    ),
)
