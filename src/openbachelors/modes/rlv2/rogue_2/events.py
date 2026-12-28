"""rogue_2 水月与深蓝之树: its 不期而遇 events as rows, and the pools they draw from.

Amounts and chances follow the choice table, floors and stages PRTS 事件一览. See incident_events.py for the form of a
row; incidents.py serves three more keys: "when" is the gate of the whole event as a floor is built, "offers" maps a
scene to (least, most, the choices always there) of its options shown on a visit, and "checks" maps a choice whose die
the dice table names to its (passed, failed) results of "next" and "rewards". Two more gates: ("any", gate, ...) and
("unpromoted", whether an operator of the run still has a promotion to come).
"""
from ....util.run_random import Random
from ...run_economy import economy
from ..game import roguelike_theme
from ..incident_events import option
from ..items import available_run_relics
from ..relic_draw import draw_relics
from .curses import curse_candidates
from .ending_2 import GRACE83
from .ending_4 import HEART
from .scene import WATER_HEART_SCENE


LAMP = "rogue_2_san"
RELIC_POOL = "pool_ro2_relic"
CURSE_POOL = "pool_ro2_curse"
# 海嗣学者 hands out a relic which "may not be a good one".
SCHOLAR_POOL = "pool_ro2_scholar"
# 是非黑白: relics for battles and for the way, by the kind in their id.
BATTLE_POOL, TRAVEL_POOL = "pool_ro2_battle_relic", "pool_ro2_travel_relic"
KING_POOL = "pool_ro2_king_relic"
# What a passed and a failed check of 信念 and 医者之志 finds.
GOOD_POOL, POOR_POOL = "pool_ro2_good_relic", "pool_ro2_poor_relic"
KING_MARK = "rogue_2_relic_mark[king_suit]"
KINDS = {BATTLE_POOL: "_relic_fight_", TRAVEL_POOL: "_relic_grace_"}
RELIC_POOLS = (RELIC_POOL, *KINDS, KING_POOL, GOOD_POOL, POOR_POOL)
# Pools of fixed candidates.
POOL_ROWS = {
    # The four two-profession tickets.
    "pool_ro2_double_ticket": tuple(f"rogue_2_recruit_ticket_double_{number}" for number in range(1, 5)),
    # PRTS 最后的观潮者: one of 涡旋座 and 海程.
    "pool_ro2_gauge": ("rogue_2_relic_fight_38", "rogue_2_relic_fight_39"),
    # PRTS 海边的歌者: one of 漆黑的舞鞋 and 洁白的舞鞋.
    "pool_ro2_shoes": ("rogue_2_relic_fight_43", "rogue_2_relic_fight_44"),
}
SPEND_ALL_GOLD = "ro2_spend_all_gold"
# What taking 深蓝之心 does beside giving it.
TAKE_HEART = "ro2_take_heart"
GARDEN = "choice_ro2_bossb2_6"
# 瞥视, the event of 误入奇境: the key, and the way it opens
CRADLE_ENTER, CRADLE_PAID = "scene_ro2_teleport_enter", "scene_ro2_teleport_1"
KEY_CHOICE, CRADLE_CHOICE = "choice_ro2_teleport_1", "choice_ro2_teleport_3"


def _king_relic(theme, item_id):
    return any(
        row["valueStr"] == KING_MARK for _, buff in theme["relics"][item_id]["buffs"] for _, row in buff["blackboard"]
    )


def _relic_weights(pool_id):
    if pool_id == GOOD_POOL:
        return economy("incident.good_relic_rarity")
    return economy("incident.poor_relic_rarity") if pool_id == POOR_POOL else economy("event.relic_rarity")


def draw_event_pool(route, pool_id, key):
    """One item of a pool of these events; None for any other pool."""
    if pool_id not in (*RELIC_POOLS, CURSE_POOL, SCHOLAR_POOL, *POOL_ROWS):
        return None
    current = route.player_data["rlv2"]["current"]
    theme = roguelike_theme(route.theme_id)
    rng = Random(key)
    if pool_id == SCHOLAR_POOL:
        pool_id = CURSE_POOL if rng.random() < economy("incident.scholar_curse_chance") else RELIC_POOL
    if pool_id == CURSE_POOL:
        return rng.choice(curse_candidates(theme, current))
    if pool_id in RELIC_POOLS:
        pool = available_run_relics(
            theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
        )
        if pool_id in KINDS:
            pool = [relic for relic in pool if KINDS[pool_id] in relic[0]] or pool
        elif pool_id == KING_POOL:
            pool = [relic for relic in pool if _king_relic(theme, relic[0])] or pool
        return draw_relics(rng, pool, weights=_relic_weights(pool_id))[0][0]
    held = {relic["id"] for _, relic in current["inventory"]["relic"]}
    return rng.choice([item_id for item_id in POOL_ROWS[pool_id] if item_id not in held] or POOL_ROWS[pool_id])


def apply_event_effect(route, effect):
    """Whether the effect is one of these events, which it then applies."""
    current = route.player_data["rlv2"]["current"]
    if effect == TAKE_HEART:
        route.story_relic_received(current, HEART)
        return True
    if effect != SPEND_ALL_GOLD:
        return False
    prop = current["player"]["property"]
    route.record_node_fact("item_spend", itemId="rogue_2_gold", count=prop["gold"], source="scene")
    prop["gold"] = 0
    return True


def _event(stem, floors, *options, scenes=None, **more):
    """An event row; `scenes` maps the number of a later scene to its options."""
    enter = f"scene_ro2_{stem}_enter"
    later = {f"scene_ro2_{stem}_{number}": entries for number, entries in (scenes or {}).items()}
    return enter, {"floors": floors, "scenes": {enter: options, **later}, **more}


def _battle_event(stem, floors, stages):
    """An event whose first option leads to a battle on one of these stages, its second one away."""
    choice = f"choice_ro2_{stem}"
    return _event(
        stem, floors, option(f"{choice}_1"), option(f"{choice}_2"),
        scenes={1: (option(f"{choice}_3"),)}, battle={f"{choice}_3": stages},
    )


def _relic(name):
    return (f"rogue_2_relic_{name}", 1)


def _gold(count):
    return ("rogue_2_gold", count)


def _life(count):
    return ("rogue_2_hp", count)


# LOCAL: the light PRTS calls high or low; the sanRanges of the table part there too.
_BRIGHT, _DIM = ("lamp>=", 50), ("lamp<", 50)
_SCRIPTURE, _HERB = "grace_60", "grace_81"
_HOLDS_SCRIPTURE, _HOLDS_HERB = (("relic", _relic(name)[0]) for name in (_SCRIPTURE, _HERB))
# LOCAL: PRTS names no gift of a passed check of 信念 but "保存完好的物件", 物件 being a random relic after a failed one.
_FOUND = {"next": "scene_ro2_9_3", "rewards": ((GOOD_POOL, 1),)}
_CROWNED = {"next": "scene_ro2_king_2", "rewards": ((KING_POOL, 1),)}
_UNCROWNED = {"next": "scene_ro2_king_1"}
_LATER_TASK = option("choice_ro2_7_6")


EVENTS = dict((
    # 悬高之葬
    _event("dice", (1, 2, 3, 4, 5), option("choice_ro2_dice_1", (("rogue_2_dice", 1), ("rogue_2_gold", 4)))),
    # 继承
    _event(
        "grace", (1, 2),
        option("choice_ro2_grace_1", ((RELIC_POOL, 1),)),
        option("choice_ro2_grace_2"),
    ),
    # 重返家园. LOCAL: the help of a priest who is won over is the ticket which 2 ingots buy.
    _event(
        "recruit1", (2,),
        option("choice_ro2_recruit1_1", (("pool_ro2_double_ticket", 1),), (("rogue_2_gold", 2),)),
        option("choice_ro2_recruit1_2", (("rogue_2_recruit_ticket_all", 1),), (("rogue_2_gold", 5),)),
        option("choice_ro2_recruit1_3"),
        checks={"choice_ro2_recruit1_3": (
            {"next": "scene_ro2_recruit1_3", "rewards": (("pool_ro2_double_ticket", 1),)},
            {"next": "scene_ro2_recruit1_3"},
        )},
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
        "trade3", (1, 2, 3),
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
        "key", (1, 2, 3, 4, 5),
        option("choice_ro2_key_1", (("rogue_2_key", 1),)),
        option("choice_ro2_key_2", (("rogue_2_key", 2),), (("rogue_2_gold", 6),)),
    ),
    # 阴云如聚
    _event("dice2", (1, 2, 3, 4, 5), option("choice_ro2_dice2_1", (("rogue_2_dice", 2),))),
    # 大海的遗产
    _event(
        "11", (2, 3, 4, 5),
        option("choice_ro2_11_1", ((RELIC_POOL, 1), (CURSE_POOL, 1))),
        option("choice_ro2_11_2", ((RELIC_POOL, 1),)),
    ),
    # 海边的歌者
    _event(
        "2", (3, 4),
        option("choice_ro2_2_1", (("pool_ro2_shoes", 1),), (_gold(3),)),
        option("choice_ro2_2_2"),
    ),
    # 无知是福
    _event(
        "6", (3, 4),
        option("choice_ro2_6_1", costs=(_gold(4),)), option("choice_ro2_6_10"),
        scenes={
            1: tuple(option(f"choice_ro2_6_{number}") for number in range(2, 6)),
            2: (option("choice_ro2_6_6", (_relic("grace_77"),)),),
            3: (option("choice_ro2_6_7", (_relic("fight_45"),)),),
            4: (option("choice_ro2_6_8", (_relic("fight_46"),)),),
            5: (option("choice_ro2_6_9", ((LAMP, 5),)),),
        },
        offers={"scene_ro2_6_1": (2, 3, ())},
    ),
    # 孤行的老者
    _event(
        "suit", (4, 5),
        option("choice_ro2_suit_1", gate=("all", _BRIGHT, ("unpromoted", True))),
        option("choice_ro2_suit_2", gate=_DIM),
        option("choice_ro2_suit_3", gate=("all", _BRIGHT, ("unpromoted", False))),
        option("choice_ro2_suit_7"),
        scenes={
            1: (option("choice_ro2_suit_4", (("rogue_2_recruit_ticket_all", 1),)), option("choice_ro2_suit_7")),
            2: (option("choice_ro2_suit_5", ((LAMP, 15),)), option("choice_ro2_suit_7")),
            3: (
                option("choice_ro2_suit_6", (_gold(5), ("rogue_2_hpmax", 2), ("rogue_2_shield", 2))),
                option("choice_ro2_suit_7"),
            ),
        },
    ),
    # 为了生存
    _event(
        "trade4", (3, 4, 5),
        option("choice_ro2_trade4_1", (_gold(2),)), option("choice_ro2_trade4_4"),
        scenes={
            1: (option("choice_ro2_trade4_2", costs=(_gold(3),)), option("choice_ro2_trade4_4")),
            2: (option("choice_ro2_trade4_3", costs=(_gold(10),)), option("choice_ro2_trade4_4")),
        },
        outcomes={
            "choice_ro2_trade4_2": ((70, {"rewards": (_gold(8),)}), (30, {})),
            "choice_ro2_trade4_3": ((50, {"rewards": (_gold(25),)}), (50, {})),
        },
    ),
    # 苦路
    _event(
        "7", (2, 3, 4, 5),
        option("choice_ro2_7_1", (("rogue_2_population", 1),), (_life(2),)), option("choice_ro2_7_5"),
        scenes={
            1: (option("choice_ro2_7_2", (("rogue_2_hpmax", 1),), (_life(2),)), _LATER_TASK),
            2: (option("choice_ro2_7_3", (("rogue_2_key", 1),), (_life(2),)), _LATER_TASK),
            3: (option("choice_ro2_7_4", ((RELIC_POOL, 1),), (_life(2),)), _LATER_TASK),
        },
    ),
    # 设身处地
    _event(
        "8", (4, 5),
        option("choice_ro2_8_1", costs=(_life(2),)), option("choice_ro2_8_2"),
        scenes={
            1: (
                option("choice_ro2_8_4", ((LAMP, 10),)),
                option("choice_ro2_8_5", (("rogue_2_hpmax", 1),)),
                option("choice_ro2_8_6", (("rogue_2_key", 1),)),
                option("choice_ro2_8_7", (("pool_ro2_double_ticket", 1),)),
            ),
            2: (option("choice_ro2_8_3", costs=(_life(2),)), option("choice_ro2_8_2")),
        },
        offers={"scene_ro2_8_1": (3, 3, ())},
        outcomes={"choice_ro2_8_3": ((50, {"next": "scene_ro2_8_1"}), (50, {"next": "scene_ro2_8_4"}))},
    ),
    # 信念
    _event(
        "9", (2, 3, 4),
        option("choice_ro2_9_1", costs=(_gold(6),)), option("choice_ro2_9_2"),
        scenes={
            1: (
                option("choice_ro2_9_3", costs=(_gold(2),)), option("choice_ro2_9_6", costs=(("rogue_2_dice", 1),)),
                option("choice_ro2_9_9"), option("choice_ro2_9_12"),
            ),
            4: (option("choice_ro2_9_13", ((RELIC_POOL, 1),)),),
        },
        offers={"scene_ro2_9_1": (0, 2, ("choice_ro2_9_12",))},
        checks={
            "choice_ro2_9_1": (_FOUND, {"next": "scene_ro2_9_1"}),
            **{f"choice_ro2_9_{number}": (_FOUND, {"next": "scene_ro2_9_4"}) for number in (3, 6, 9, 12)},
        },
    ),
    # 是非黑白
    _event(
        "10", (4, 5),
        option("choice_ro2_10_1", gate=_BRIGHT), option("choice_ro2_10_2", gate=_DIM), option("choice_ro2_10_3"),
        scenes={
            1: (
                option("choice_ro2_10_4", ((BATTLE_POOL, 1),)), option("choice_ro2_10_5", ((TRAVEL_POOL, 1),)),
            ),
            2: (
                option("choice_ro2_10_6", ((CURSE_POOL, 1), ("rogue_2_dice", 3))),
                option("choice_ro2_10_7", ((CURSE_POOL, 1), ("rogue_2_key", 2))),
            ),
        },
    ),
    # 诸王不再
    _event(
        "king", (3, 4),
        option("choice_ro2_king_1"), option("choice_ro2_king_2", ((RELIC_POOL, 1),)),
        scenes={1: (option("choice_ro2_king_3", costs=(("rogue_2_dice", 1),)), option("choice_ro2_king_4"))},
        checks=dict.fromkeys(("choice_ro2_king_1", "choice_ro2_king_3"), (_CROWNED, _UNCROWNED)),
    ),
    # 医者之志
    _event(
        "liar1", (2, 3, 4, 5),
        option("choice_ro2_liar1_1"), option("choice_ro2_liar1_2", (_relic(_HERB),)),
        checks={"choice_ro2_liar1_1": tuple(
            {"next": "scene_ro2_liar1_1", "rewards": (_relic(_SCRIPTURE), (pool, 1))} for pool in (GOOD_POOL, POOR_POOL)
        )},
    ),
    # 愚者之心: only what 医者之志 gave opens an option of it.
    _event(
        "liar2", (4, 5),
        option("choice_ro2_liar2_1", gate=_HOLDS_SCRIPTURE), option("choice_ro2_liar2_2", gate=_HOLDS_HERB),
        scenes={
            1: (option("choice_ro2_liar2_3"),),
            2: (option("choice_ro2_liar2_4", (_relic("grace_82"),)), option("choice_ro2_liar2_5", (_gold(30),))),
        },
        when=("any", _HOLDS_SCRIPTURE, _HOLDS_HERB),
        battle={"choice_ro2_liar2_3": "ro2_ev_1"},
    ),
    # 敬奉火焰
    _event(
        "san1", (4, 5),
        option("choice_ro2_san1_1", (_relic("grace_80"),)), option("choice_ro2_san1_2", gate=("lamp>=", 50)),
        option("choice_ro2_san1_3", ((LAMP, 15),)),
        scenes={2: (option("choice_ro2_san1_4"),)},
        battle={"choice_ro2_san1_4": "ro2_ev_2"},
    ),
    # 藏宝港湾, 宝箱之舞, 狗眼婆娑, 鸭力测试, 打发时间, 工作热情？, 商业帝国？
    _battle_event("bat1", (2,), tuple(f"ro2_e_1_{number}" for number in range(1, 5))),
    _battle_event("bat2", (4, 5), "ro2_ev_3"),
    _battle_event("t1", (1, 2), "ro2_t_1"),
    _battle_event("t2", (3,), "ro2_t_2"),
    _battle_event("t3", (4,), "ro2_t_3"),
    _battle_event("t4", (5,), "ro2_t_4"),
    _battle_event("t5", (5,), "ro2_t_5"),
    # 骑士仍在, while the knight is at the side of the run
    _event(
        "bossa2", (2, 3, 4),
        option("choice_ro2_bossa2_1", (_relic("grace_85"),), (_life(2),)),
        option("choice_ro2_bossa2_2", (_relic("grace_86"),)),
        option("choice_ro2_bossa2_3"),
        when=("all", ("relic", GRACE83), ("at_most", "rogue_2_relic_grace_84", 0)),
    ),
    # 深蓝之心 of a floor built with its searches; older floors have the scene of scene.py.
    # LOCAL: the way out, not on PRTS, opens when no search can be paid; the table does not say where 8 stands.
    _event(
        "bossb2", (),
        option(GARDEN, ((HEART, 1),), gate=("lamp>=", 20)),
        option("choice_ro2_bossb2_1", (("rogue_2_population", 5),), ((LAMP, 20),)),
        option("choice_ro2_bossb2_2", ((RELIC_POOL, 1),), ((LAMP, 20),)),
        option("choice_ro2_bossb2_3", (_gold(13),), ((LAMP, 20),)),
        option("choice_ro2_bossb2_4", (("rogue_2_dice", 5),), ((LAMP, 20),)),
        option("choice_ro2_bossb2_5", (("rogue_2_hpmax", 6),), ((LAMP, 20),)),
        option("choice_leave", gate=("cannot_pay", ((LAMP, 20),))),
        scenes={1: (option("choice_ro2_bossb2_8"),)},
        offers={WATER_HEART_SCENE: (3, 3, (GARDEN, "choice_leave"))},
        effects={GARDEN: TAKE_HEART},
    ),
    # 瞥视: portal.py places it and leads into 绀碧摇篮
    _event(
        "teleport", (),
        option(KEY_CHOICE, costs=(("rogue_2_key", 1),)), option("choice_ro2_teleport_2", ((RELIC_POOL, 1),)),
        scenes={1: (option(CRADLE_CHOICE),)},
    ),
    # 赞歌: incidents.py puts it behind 深蓝之心
    _event("bossb3", (), option("choice_ro2_bossb3_1", (_relic("grace_87"),), gate=("relic", HEART))),
))
