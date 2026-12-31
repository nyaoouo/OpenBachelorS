"""rogue_1 傀影与猩红孤钻: story scene choices and the legacy finale."""
from ..base import SceneChoices


INVITATION = "rogue_1_relic_m19"
STAND_IN = "rogue_1_relic_m20"
DANCE = "rogue_1_relic_n01"
FIRST_ACT = "rogue_1_relic_n02"
INSIGHT = "rogue_1_relic_m21"
PHANTOM_FINALE = "phantomFinale"
# Run progress: the floor whose end shows 残破的玩偶; without it floor IV, as in older runs.
DOLL_FLOOR = "phantomDollFloor"
DOLL, SCISSORS = "rogue_1_relic_m16", "rogue_1_relic_m17"
PHANTOM_DEFAULT_STAGE = "ro1_b_6"
PHANTOM_DOLL_STAGE = "ro1_b_7"
DOLL_SCENE = "scene_side1_enter"
DOLL_CHOICE = "choice_side1_3"
PHANTOM_INVITATION_SCENE = "scene_hidden1_enter"
PHANTOM_FOLLOWERS_SCENE = "scene_hidden2_enter"

SCENES = SceneChoices(
    choices={
        DOLL_SCENE: ("choice_side1_1", "choice_side1_2"),
        "scene_side1_1": (DOLL_CHOICE,),
        "scene_side1_2": ("choice_leave",),
        "scene_side1_3": ("choice_leave",),
        PHANTOM_INVITATION_SCENE: ("choice_hidden1_1", "choice_hidden1_2"),
        "scene_hidden1_1": ("choice_leave",),
        "scene_hidden1_2": ("choice_leave",),
        PHANTOM_FOLLOWERS_SCENE: ("choice_hidden2_1", "choice_hidden2_2"),
        "scene_hidden2_1": ("choice_leave",),
        "scene_hidden2_2": ("choice_leave",),
    },
    rewards={"choice_side1_2": 1, DOLL_CHOICE: 1, "choice_hidden1_1": 1, "choice_hidden1_2": 2, "choice_hidden2_1": 1},
    hope_costs={"choice_side1_1": ("rogue_1_population", 1)},
)
