"""rogue_2 水月与深蓝之树: the 不期而遇 events of plain rewards, as rows, and the pools they draw from.

Amounts follow the choice table, floors PRTS 事件一览. See incident_events.py for the form of a row.
"""
from ....util.run_random import Random
from ...run_economy import economy
from ..game import roguelike_theme
from ..incident_events import option
from ..items import available_run_relics
from ..relic_draw import draw_relics
from .curses import curse_candidates


LAMP = "rogue_2_san"
RELIC_POOL = "pool_ro2_relic"
CURSE_POOL = "pool_ro2_curse"
# 海嗣学者 hands out a relic which "may not be a good one".
SCHOLAR_POOL = "pool_ro2_scholar"
# Pools of fixed candidates.
POOL_ROWS = {
    # The four two-profession tickets.
    "pool_ro2_double_ticket": tuple(f"rogue_2_recruit_ticket_double_{number}" for number in range(1, 5)),
    # PRTS 最后的观潮者: one of 涡旋座 and 海程.
    "pool_ro2_gauge": ("rogue_2_relic_fight_38", "rogue_2_relic_fight_39"),
}
SPEND_ALL_GOLD = "ro2_spend_all_gold"


def draw_event_pool(route, pool_id, key):
    """One item of a pool of these events; None for any other pool."""
    if pool_id not in (RELIC_POOL, CURSE_POOL, SCHOLAR_POOL, *POOL_ROWS):
        return None
    current = route.player_data["rlv2"]["current"]
    theme = roguelike_theme(route.theme_id)
    rng = Random(key)
    if pool_id == SCHOLAR_POOL:
        pool_id = CURSE_POOL if rng.random() < economy("incident.scholar_curse_chance") else RELIC_POOL
    if pool_id == CURSE_POOL:
        return rng.choice(curse_candidates(theme, current))
    if pool_id == RELIC_POOL:
        pool = available_run_relics(
            theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
        )
        return draw_relics(rng, pool, weights=economy("event.relic_rarity"))[0][0]
    held = {relic["id"] for _, relic in current["inventory"]["relic"]}
    return rng.choice([item_id for item_id in POOL_ROWS[pool_id] if item_id not in held] or POOL_ROWS[pool_id])


def apply_event_effect(route, effect):
    """Whether the effect is one of these events, which it then applies."""
    if effect != SPEND_ALL_GOLD:
        return False
    prop = route.player_data["rlv2"]["current"]["player"]["property"]
    route.record_node_fact("item_spend", itemId="rogue_2_gold", count=prop["gold"], source="scene")
    prop["gold"] = 0
    return True


def _event(stem, floors, *options, **more):
    enter = f"scene_ro2_{stem}_enter"
    return enter, {"floors": floors, "scenes": {enter: options}, **more}


EVENTS = dict((
    # 悬高之葬
    _event("dice", (2, 3, 4, 5), option("choice_ro2_dice_1", (("rogue_2_dice", 1), ("rogue_2_gold", 4)))),
    # 继承
    _event(
        "grace", (2,),
        option("choice_ro2_grace_1", ((RELIC_POOL, 1),)),
        option("choice_ro2_grace_2"),
    ),
    # 重返家园. Missing: the die of choice_ro2_recruit1_3, which is the free way out.
    _event(
        "recruit1", (2,),
        option("choice_ro2_recruit1_1", (("pool_ro2_double_ticket", 1),), (("rogue_2_gold", 2),)),
        option("choice_ro2_recruit1_2", (("rogue_2_recruit_ticket_all", 1),), (("rogue_2_gold", 5),)),
        option("choice_ro2_recruit1_3"),
    ),
    # 引火之木
    _event(
        "recruit2", (3,),
        option("choice_ro2_recruit2_1", (("pool_ro2_double_ticket", 1),)),
        option("choice_ro2_recruit2_2", (("rogue_2_recruit_ticket_all_premium", 1),), ((LAMP, 10),)),
    ),
    # 先遣小队
    _event("up1", (2,), option("choice_ro2_up1_1", (("rogue_2_upgrade_ticket_5star", 1),))),
    # 灯塔看守人
    _event("up2", (4, 5), option("choice_ro2_up2_1", (("rogue_2_upgrade_ticket_all", 1),))),
    # 海嗣学者
    _event(
        "trade3", (2, 3),
        option("choice_ro2_trade3_1", ((SCHOLAR_POOL, 1),)),
        option("choice_ro2_trade3_2"),
    ),
    # 传统技术
    _event(
        "4", (2, 3, 4, 5),
        option("choice_ro2_4_1", (("rogue_2_relic_fight_40", 1),)),
        option("choice_ro2_4_2", (("rogue_2_relic_fight_41", 1),)),
        option("choice_ro2_4_3"),
    ),
    # 最后的观潮者
    _event(
        "1", (2, 3, 4),
        option("choice_ro2_1_1", (("pool_ro2_gauge", 1),), (("rogue_2_hp", 1),)),
        option("choice_ro2_1_2", (("rogue_2_hpmax", 1),)),
        option("choice_ro2_1_3"),
    ),
    # 变卖身家
    _event(
        "5", (4, 5),
        option("choice_ro2_5_1", (("rogue_2_relic_fight_42", 1),)),
        option("choice_ro2_5_2", (("rogue_2_relic_fight_42", 1),), (("rogue_2_hp", 5),)),
        option("choice_ro2_5_3"),
        effects={"choice_ro2_5_1": SPEND_ALL_GOLD},
    ),
    # 点滴星火
    _event(
        "blood1", (3, 4, 5),
        option("choice_ro2_blood1_1", (("rogue_2_relic_grace_76", 1),), (("rogue_2_hp", 3),)),
        option("choice_ro2_blood1_2", (("rogue_2_gold", 5),)),
    ),
    # 天灾信使
    _event(
        "key", (2, 3, 4, 5),
        option("choice_ro2_key_1", (("rogue_2_key", 1),)),
        option("choice_ro2_key_2", (("rogue_2_key", 2),), (("rogue_2_gold", 6),)),
    ),
    # 阴云如聚
    _event("dice2", (2, 3, 4, 5), option("choice_ro2_dice2_1", (("rogue_2_dice", 2),))),
    # 大海的遗产
    _event(
        "11", (2, 3, 4, 5),
        option("choice_ro2_11_1", ((RELIC_POOL, 1), (CURSE_POOL, 1))),
        option("choice_ro2_11_2", ((RELIC_POOL, 1),)),
    ),
))
