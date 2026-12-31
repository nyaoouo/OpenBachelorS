"""act12d6 刻俄柏的灰蕈迷境: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import ALL, option


INIT_SUPPORT = InitSupport(
    scene="scene_startbuff_enter",
    options=(
        option("choice_startbuff_1", (("act12d6_hp", 3),)),
        option("choice_startbuff_2", (("act12d6_population", 2),)),
        option("choice_startbuff_3", (("act12d6_gold", 5),)),
        option("choice_startbuff_4", (("pool_relic", 1),), (("act12d6_gold", ALL),)),
        option("choice_startbuff_5", (("pool_relic", 1),), (("act12d6_population", 1),)),
        option("choice_startbuff_6", (("act12d6_relic_177", 1),)),
    ),
)
