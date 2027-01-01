"""act12d6 刻俄柏的灰蕈迷境: its record in THEMES."""
from ..base import RetainedTopic, ScoreRules, Theme
from .battle_pay import BATTLE_PAY
from .cooldown import mist_refusal
from .init_support import INIT_SUPPORT
from .nodes import NODES
from .relic_unlocks import RELIC_UNLOCKS
from .run import Rlv2Act12D6Manager, hide_bank

BANDS = tuple(f"act12d6_band_{number}" for number in range(1, 9))

# The client keeps no page of its own for it: the package holds those of rogue_1 with the pictures of 2020.
RETAINED = RetainedTopic(
    rows="data/retained_topics/act12d6_topic.json",
    setting="act12d6",
    package="act12d6_maps",
    aliases={
        # the frames of the archive (图鉴); its pages are in the package
        "arts/ui/actarchiveskin/[uc]act12d6/act12d6_": "arts/ui/actarchiveskin/[uc]rogue_1/rogue_1_",
        "config/guidebooktriggers/[uc]roguelike/act12d6/act12d6_": "config/guidebooktriggers/[uc]roguelike/rogue_1/rogue_1_",
        # the pictures of its events, under the names today's scenes ask for
        "avg/images/rl_": "arts/ui/roguelike/dialogbgpic/rl_",
    },
    hub_keys={
        "arts/ui/rogueliketopic/itemtinypic/item_tiny_icons": {
            "act12d6_gold": "arts/ui/rogueliketopic/itemtinypic/rogue_1_gold",
        },
    },
    # The banks of 2020 are still in the sound table, under names which only the old page asked for.
    music={
        f"sys.{signal}.act12d6": f"sys.ON_ROGUELIKE_STATE_CHANGED.{bank}" for signal, bank in {
            "ON_ROGUELIKE_LOADED": "DEFAULT", "ON_ROGUELIKE_MAP": "DEFAULT", "ON_ROGUELIKE_SECRET_MAP": "DEFAULT",
            "ON_ROGUELIKE_SETTLE": "DEFAULT", "ON_ROGUELIKE_SHOP": "SHOP", "ON_ROGUELIKE_EVENT": "SHOP",
            "ON_ROGUELIKE_SECRET_EVENT": "TREASURE",
        }.items()
    },
    item_hub="arts/ui/rogueliketopic/itempic/relic_icons",
)

ENTRY = Theme(
    id="act12d6",
    manager=Rlv2Act12D6Manager,
    retained=RETAINED,
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    node_types={"BATTLE": 1, "ELITE_BATTLE": 2, "BOSS_BATTLE": 4, "SHOP": 8},
    boss_endings={"boss_csphtm": "ro_ending_1", "boss_csdoll": "ro_ending_2", "boss_cshost": "ro_ending_3"},
    direct_recruit_cost_bands=BANDS[4:],
    # the 2020 constTable of roguelike_table
    score_rules=ScoreRules(
        floors=(0, 50, 140, 230, 340, 450, 600), step=1, battle=10, elite=20, boss=40, recruit=3, relic=5,
    ),
    start_refused=mist_refusal,
    pause_from_end=True,
    easy_unlocks_nothing=True,
    init_support=INIT_SUPPORT,
    relic_unlocks=RELIC_UNLOCKS,
    # PRTS: 每解锁一个收藏品可获得额外10个蜜饼
    unlock_points=10,
    # activity.ROGUELIKE.outerBuffTokenRatio = 0.1, roguelike_table.constTable.recruitPopulationTable
    talents_from_level=True,
    talent_point_ratio=10,
    recruit_costs=(0, 0, 0, 2, 4, 6),
    refreshed=hide_bank,
)
