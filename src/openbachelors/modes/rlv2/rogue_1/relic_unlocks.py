"""rogue_1 傀影与猩红孤钻: what its relic unlock texts do not say."""
from ..base import RelicUnlocks


RELIC_UNLOCKS = RelicUnlocks(
    hidden={
        # PRTS gives these four conditions; the other three are our own stand-in: any ending.
        "rogue_1_relic_m20": ("ending", "ro_ending_2", 1),
        "rogue_1_relic_n16": ("ending", "ro_ending_4", 1),
        "rogue_1_relic_sp07": ("ending", "ro_ending_3", 1),
        "rogue_1_relic_sp03": ("small_squad", "8:ro1_b_7", 1),
        "rogue_1_relic_m19": ("ending", "", 1),
        "rogue_1_relic_m21": ("ending", "", 1),
        "rogue_1_relic_q32": ("ending", "", 1),
    },
    # ro1_b_6 to 9 bring these leaders only in a hidden group from grade 12 on
    bosses={
        "“遗弃者”": ("ro1_b_3",),
        "“雪牝”": ("ro1_b_5",),
        "“霜牡”": ("ro1_b_5",),
        "喷气人": ("ro1_b_2",),
        "漂泊颂偶": ("ro1_b_4",),
        "迷路的巨像": ("ro1_b_1",),
    },
    # the tagged enemies of this theme's levels
    enemies={
        "萨卡兹": tuple(f"enemy_{name}" for name in (
            "1010_demon", "1010_demon_2", "1022_dmage", "1071_dftman", "1071_dftman_2", "1072_dlancer",
            "1072_dlancer_2", "1073_dscout", "1074_dbskar", "1074_dbskar_2", "1075_dmgswd", "1075_dmgswd_2",
            "1084_sotidm", "1090_mdsnpr", "1090_mdsnpr_2", "1091_mdhmmr_2", "1501_demonk", "1504_cqbw",
        )),
        "感染生物": tuple(f"enemy_{name}" for name in (
            "1000_gopro", "1000_gopro_2", "1000_gopro_3", "1004_mslime", "1007_slime", "1007_slime_2",
            "1007_slime_3", "1016_diaman", "1021_bslime", "1021_bslime_2", "1065_snwolf", "1067_snslime",
            "1077_sotihd", "1100_scorpn", "1131_sbeast", "1134_diamd_2", "1137_plasm",
        )),
    },
)
