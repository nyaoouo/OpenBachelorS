"""act12d6 刻俄柏的灰蕈迷境: what its relic unlock texts do not say, from the 2020 `unlockCondParams`."""
from ..base import RelicUnlocks


def _relic(number):
    return f"act12d6_relic_{number}"


# leader named by a text -> (its enemy, {relic number: kills asked})
LEADERS = {
    "迷路的巨像": ("enemy_2003_rockman", {123: 1, 126: 2, 127: 4}),
    "喷气人": ("enemy_2004_balloon", {130: 1, 132: 2, 133: 4}),
    "“遗弃者”": ("enemy_2005_axetro", {136: 1, 138: 2, 139: 4}),
    "锈锤战士": ("enemy_2006_flsnip", {142: 1, 144: 3, 145: 6}),
}

RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        _relic(3): ("event_streak", "源石虫赛跑", 10),
        # 欢乐云游 opens nothing, so the stage records of the account, which count it, are not asked
        _relic(47): ("wins_counted", "", 10),
        _relic(48): ("wins_counted", "", 50),
        _relic(53): ("life_lost", "", 50),
        _relic(54): ("life_lost", "", 125),
        _relic(150): ("event_tosses", "源石虫赛跑", 15),
        _relic(151): ("event_tosses", "源石虫赛跑", 50),
        _relic(88): ("ending", "ro_ending_2", 1),
        _relic(91): ("ending", "ro_ending_3", 1),
        **{_relic(number): ("ending", "ro_ending_2", 1) for number in (168, 169, 170)},
        # 152 to 159: 茫然行者 with the squad of the same order
        **{
            _relic(151 + number): ("squad_ending_of", f"act12d6_band_{number}:ro_ending_2", 1)
            for number in range(1, 9)
        },
        **{
            _relic(number): ("kills", name, need)
            for name, (_, asked) in LEADERS.items() for number, need in asked.items()
        },
    },
    enemies={name: (enemy_id,) for name, (enemy_id, _) in LEADERS.items()},
)
