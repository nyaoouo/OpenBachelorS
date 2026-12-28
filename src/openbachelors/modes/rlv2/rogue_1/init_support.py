"""rogue_1 傀影与猩红孤钻: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import ALL, option


INIT_SUPPORT = InitSupport(
    scene="scene_startbuff_enter",
    options=(
        option("choice_startbuff_1", (("rogue_1_hp", 3),)),
        option("choice_startbuff_2", (("rogue_1_population", 2),)),
        option("choice_startbuff_3", (("rogue_1_gold", 5),)),
        option("choice_startbuff_4", (("pool_relic", 1),), (("rogue_1_gold", ALL),)),
        option("choice_startbuff_5", (("pool_relic", 1),), (("rogue_1_population", 1),)),
        option("choice_startbuff_6", (("rogue_1_relic_r01", 1),)),
    ),
)
