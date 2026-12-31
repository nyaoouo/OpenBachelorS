"""rogue_5 岁时: battle rows by wrathData id, including the profession variants of 戌绘."""
from ..rogue_1.buffs import ALL_ENEMIES, PROFESSIONS, battle_buffs, global_row


# 戌绘's actual rolls, in table order within each level. Its archive has one entry per level.
PROFESSIONS_DRAWN = {
    "rogue_5_wrath_1_a_1": "warrior", "rogue_5_wrath_1_a_2": "sniper", "rogue_5_wrath_1_a_3": "support",
    "rogue_5_wrath_1_a_4": "caster", "rogue_5_wrath_1_a_5": "special", "rogue_5_wrath_1_a_6": "pioneer",
    "rogue_5_wrath_1_b_1": "warrior|support", "rogue_5_wrath_1_b_2": "special|sniper",
    "rogue_5_wrath_1_b_3": "caster|pioneer",
    "rogue_5_wrath_1_c_1": "warrior|support|special", "rogue_5_wrath_1_c_2": "pioneer|sniper|caster",
}
TALISMAN = "enemy_2101_dyspll"
ANIMATED = {"selector.tag": "animated"}
HOLDER = "rogue_5_character_in_candle_holder_common_buff"
SLEEP = global_row("rogue_5_enemy_take_damage_random_sleep", prob=0.01, sleep=5, **ALL_ENEMIES)
# 辰■: black shapes, as no prefab only hides an operator. The client's prefab is spelled like this; the official
# server's choice is not known.
HIDDEN = ("char_ability_new", {"key": "rogue_3_SetSpineColorBalck"})


def _fed(key, interval):
    """亥食: `key` gives one SP for each operator of 岁 every `interval` seconds."""
    return global_row(key, sp_value=1, cnt=0, interval=interval, **PROFESSIONS)


def _rows():
    # The four incoming damage types follow legacy_17/18/19 and return_3.
    rows = {
        "rogue_5_wrath_1_d": (global_row("periodic_damage[enemy]", damage=1, **ANIMATED),),
        # CardBuff.LifeType 5 ends across the whole hand on the next deployment.
        "rogue_5_wrath_2_d": (("deck_card_buff", {**PROFESSIONS, "card_buff_life_type": 5, "value": -6}),),
        "rogue_5_wrath_4_d": (("level_life_point_add", {"value": 1}),),
        "rogue_5_wrath_5_d": (("char_skill_cost_mul", {**PROFESSIONS, "scale": 0.95}),),
        "rogue_5_wrath_6_d": (global_row(HOLDER, max_hp=0.1),),
        "rogue_5_wrath_7_d": (global_row(HOLDER, atk=0.1),),
        "rogue_5_wrath_8_d": (global_row("enemy_atk_down", atk=-0.05, **ANIMATED),),
        "rogue_5_wrath_9_d": (global_row("rogue_5_first_attack_with_stun", stun=1, **PROFESSIONS),),
        "rogue_5_wrath_10_d": (
            SLEEP,
            *(("global_buff_stack_base_one", {"key": f"enemy_damage_scale[{kind}]", "damage_scale": 1.05})
              for kind in ("phy", "mag", "pure")),
            global_row("enemy_damage_scale[ep]", ep_damage_scale=1.05),
        ),
        "rogue_5_wrath_11_d": (HIDDEN, ("level_init_cost_add", {"value": 3})),
        # Awake it feeds every operator, not the ones of 岁 alone.
        "rogue_5_wrath_12_d": (_fed("rogue_5_sp_recovery_with_tag[exclude_self]", 3),),
    }
    for i, suffix in enumerate(("a", "b", "c")):
        scale = (1.1, 1.2, 1.3)[i]
        rows[f"rogue_5_wrath_2_{suffix}"] = (("char_attribute_add", {**PROFESSIONS, "cost": (2, 3, 4)[i]}),)
        rows[f"rogue_5_wrath_5_{suffix}"] = (
            global_row("rogue_5_character_deploy_lose_sp", prob=1, sp=(0.1, 0.2, 0.3)[i], **PROFESSIONS),
        )
        rows[f"rogue_5_wrath_6_{suffix}"] = (
            global_row(
                "rogue_5_character_deploy_attribute_down", prob=(0.1, 0.1, 0.15)[i],
                max_hp=(-0.2, -0.3, -0.4)[i], atk=0, **PROFESSIONS,
            ),
        )
        # 寅诗 needs the damage filter alone, without the template's independent enemy HP roll.
        rows[f"rogue_5_wrath_7_{suffix}"] = (
            global_row("rogue_5_enemy_speg_weather", prob=0, damage_scale=(1.1, 1.15, 1.25)[i], **ALL_ENEMIES),
        )
        rows[f"rogue_5_wrath_8_{suffix}"] = (
            global_row("enemy_max_hp_down", max_hp=scale, **ANIMATED), global_row("enemy_atk_down", atk=scale, **ANIMATED),
        )
        rows[f"rogue_5_wrath_9_{suffix}"] = (
            global_row(
                "rogue_5_character_random_add_stun", prob=(0.005, 0.01, 0.01)[i], stun=(0.5, 0.5, 1)[i],
                **{"selector.side": "ally"},
            ),
        )
        rows[f"rogue_5_wrath_10_{suffix}"] = (SLEEP,)
        rows[f"rogue_5_wrath_11_{suffix}"] = (HIDDEN,)
        rows[f"rogue_5_wrath_12_{suffix}"] = (_fed("rogue_5_sp_recovery_with_tag", (4, 3, 2)[i]),)
    return rows


BATTLE_ROWS = _rows()


def wrath_buffs(held):
    rows = [row for item in held for row in BATTLE_ROWS.get(item, ())]
    professions = [PROFESSIONS_DRAWN[item] for item in held if item in PROFESSIONS_DRAWN]
    if professions:
        # Multiple variants share one enemy definition and one first-deployment flag per operator.
        rows.extend((
            ("level_add_enemy_data", {"enemy_key": TALISMAN, "level": 0}),
            global_row(
                "rogue_5_character_first_deploy_with_enemy", enemy_key=TALISMAN,
                **{"selector.profession": "|".join(professions)},
            ),
        ))
    return battle_buffs(rows)
