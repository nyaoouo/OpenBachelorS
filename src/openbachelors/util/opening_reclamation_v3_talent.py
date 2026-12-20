_TALENT_TECH_RUNES = {
    "sandbox_2_tech_explore_1": "sandbox_v3_talent_3_lv1",
    "sandbox_2_tech_explore_2": "sandbox_v3_talent_4_lv1",
    "sandbox_2_tech_explore_3": "sandbox_v3_talent_1",
    "sandbox_2_tech_explore_5": "sandbox_v3_talent_6_lv1",
    "sandbox_2_tech_explore_6": "sandbox_v3_talent_5_lv1",
    "sandbox_2_tech_explore_7": "sandbox_v3_talent_3_lv2",
    "sandbox_2_tech_explore_8": "sandbox_v3_talent_2_lv1",
    "sandbox_2_tech_explore_9": "sandbox_v3_talent_7_lv1",
    "sandbox_2_tech_explore_10": "sandbox_v3_talent_5_lv2",
    "sandbox_2_tech_explore_11": "sandbox_v3_talent_4_lv2",
    "sandbox_2_tech_explore_13": "sandbox_v3_talent_2_lv2",
    "sandbox_2_tech_explore_14": "sandbox_v3_talent_6_lv2",
    "sandbox_2_tech_explore_16": "sandbox_v3_talent_7_lv2",
    "sandbox_2_tech_explore_18": "sandbox_v3_talent_8",
}


def talent_tech_runes(unlocked_tech, runes):
    return [
        rune for tech_id, rune in _TALENT_TECH_RUNES.items()
        if tech_id in unlocked_tech and rune not in runes
    ]
