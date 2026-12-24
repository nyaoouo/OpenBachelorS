"""rogue_2 水月与深蓝之树: regular route scene choices."""
from ..base import SceneChoices


WATER_RESEARCH_SCENE = "scene_ro2_bossb1_enter"
WATER_HEART_SCENE = "scene_ro2_bossb2_enter"

SCENES = SceneChoices(
    choices={
        WATER_RESEARCH_SCENE: ("choice_ro2_bossb1_1", "choice_ro2_bossb1_2", "choice_ro2_bossb1_4"),
        "scene_ro2_bossb1_1": ("choice_leave",),
        "scene_ro2_bossb1_2": ("choice_leave",),
        WATER_HEART_SCENE: ("choice_ro2_bossb2_6", "choice_leave"),
        "scene_ro2_bossb2_1": ("choice_leave",),
    },
    rewards={"choice_ro2_bossb1_1": 1, "choice_ro2_bossb1_2": 3, "choice_ro2_bossb2_6": 1},
    lamp_thresholds={"choice_ro2_bossb2_6": 20},
)
