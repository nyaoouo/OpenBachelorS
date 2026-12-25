"""rogue_1 傀影与猩红孤钻: the battle buffs its features send, as rows of (buff key, blackboard)."""

PROFESSIONS = {"selector.profession": "warrior|sniper|tank|medic|support|caster|special|pioneer"}
NON_LEADERS = {"selector.enemy_level_type": "NORMAL|ELITE"}
ALL_ENEMIES = {"selector.enemy_level_type": "NORMAL|ELITE|BOSS"}


def global_row(key, **blackboard):
    return "global_buff_normal", {"key": key, **blackboard}


def battle_buffs(rows):
    """The rows in the form of `unKeepBuff`, built anew for each battle."""
    return [
        {"key": key, "blackboard": [
            {"key": name, "valueStr" if isinstance(value, str) else "value": value}
            for name, value in blackboard.items()
        ]}
        for key, blackboard in rows
    ]
