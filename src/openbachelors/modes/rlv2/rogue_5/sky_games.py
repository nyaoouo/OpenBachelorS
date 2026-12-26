"""rogue_5 岁的界园志异, module SKY: 常乐, the games 三缺一, 种因得果 and 掷地有声."""
from functools import partial

from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..incident_events import option
from .copper import DIVINATION_KIT, coin_levels, draw_event
from .relics import SKY_CANDLE
from .sky import RANDOM_RELIC, RARER_RELIC, SKY_SCENES, module_zone
from .sky_events import Outcomes, odds
from .sky_nodes import SkyNode


GOLD, SHIELD, HOPE = "rogue_5_gold", "rogue_5_shield", "rogue_5_population"
LIFE, LIFE_LIMIT = "rogue_5_hp", "rogue_5_hpmax"
POT, BAMBOO = "rogue_5_relic_farmer_3", "rogue_5_relic_farmer_4"  # 母鼎, 嫰竹
RELIC_LAYERS = 10  # of either [T layer_select_choice]
WHEEL = "rogue_5_relic_explore_9"  # 申铸轮
# sceneSubType of the node -> its first scene [T subTypeData]; which one is even [LOCAL].
GAMES = {1: "scene_ro5_ent2_enter", 2: "scene_ro5_ent3_enter", 3: "scene_ro5_ent1_enter"}

# A round: the choices which pay it, its price, the scenes of its results, their choices (the special relic has one to
# take it and one to raise it) and the scene which offers the next round. The weights of the results are rows.
# Results of 三缺一: 源石锭, 护盾, 希望, 收藏品, 母鼎, loss. The price rises with every round.
MAHJONG = (
    ((1,), 3, (1, 3, 2, 5, 10, 6), (3, 4, 8, 2, 11, 12, 5), 18),
    ((13,), 4, (12, 14, 13, 15, 20, 19), (14, 16, 15, 17, 19, 20, 18), 16),
    ((21,), 5, (21, 25, 24, 26, 28, 27), (22, 24, 23, 25, 27, 28, 26), 23),
    ((29,), 6, (29, 32, 31, 33, 35, 34), (30, 32, 31, 33, 35, 36, 34), 30),
)
MAHJONG_PRIZES = (((GOLD, 3),), ((SHIELD, 2),), ((HOPE, 2),), ((RANDOM_RELIC, 1),))
# Results of 种因得果: 源石锭, 护盾, 希望, 收藏品, 嫰竹, nothing.
FARMING = (
    ((2,), 1, (7, 6, 4, 2, 12, 8), (9, 8, 6, 4, 13, 14, 10), 3),
    ((1, 37), 2, (14, 11, 10, 9, 16, 15), (17, 16, 12, 11, 19, 20, 18), 31),
    ((15,), 3, (20, 19, 18, 17, 24, 21), (24, 23, 22, 21, 26, 27, 25), 22),
    ((29,), 4, (28, 27, 26, 25, 30, 29), (33, 32, 31, 30, 35, 36, 34), 23),
)
FARMING_PRIZES = (((GOLD, 7),), ((SHIELD, 3),), ((HOPE, 4),), ((RARER_RELIC, 1),))
# With 申铸轮: also 票券 and 丰收 before the last two, and the price stays.
WHEEL_FARMING = (
    ((41, 50), 2, (40, 39, 38, 37, 36, 35, 42, 41), (46, 45, 44, 43, 51, 42, 47, 48, 49), 43),
)
WHEEL_PRIZES = (
    *FARMING_PRIZES, ((DIVINATION_KIT, 3),),
    ((GOLD, 5), (SHIELD, 2), (RANDOM_RELIC, 1), (DIVINATION_KIT, 2)),
)
# 掷地有声 by the ingots held: from, up to, price, the choices which pay it, the scene of the guess, its choices, the
# scene and the options of a won guess, the scene and the choices of a lost one (leave, throw again with 申铸轮), the
# scene of another round and its way out, and the copperEve of the first guess; a loss is always the number after.
TOSSES = (
    (0, 19, 10, (1, 8), 2, (3, 4, 5), (
        (3, ((6, GOLD, 15),)),
        (5, ((10, RANDOM_RELIC, 2), (11, DIVINATION_KIT, 4), (12, SKY_CANDLE, 2))),
        (6, ((13, RANDOM_RELIC, 2),)),
    ), 4, (7, 38), 9, 9, 18, 96),
    (20, 49, 20, (14, 20), 10, (15, 16, 17), (
        (11, ((18, GOLD, 30),)),
        (15, ((22, RANDOM_RELIC, 3), (23, DIVINATION_KIT, 6), (24, SKY_CANDLE, 3))),
        (16, ((25, RANDOM_RELIC, 3),)),
    ), 12, (19, 40), 14, 21, 40, 98),
    (50, None, 50, (26, 32), 17, (27, 28, 29), (
        (18, ((30, GOLD, 65),)),
        (20, ((35, RANDOM_RELIC, 6), (34, DIVINATION_KIT, 12), (36, SKY_CANDLE, 6))),
        (21, ((37, RANDOM_RELIC, 6),)),
    ), 19, (31, 41), 23, 33, 46, 100),
)
# What each guess needs: 衡钱, 厉钱, 花钱 [T].
GUESSES = (("MID", 1), ("LOW", 2), ("HIGH", 2))
WHEEL_GUESS = ("MID", 2)


def _scene(game, number):
    return f"scene_ro5_ent{game}_{number}"


def _choice(game, number):
    return f"choice_ro5_ent{game}_{number}"


def _row(scenes, outcomes, effects):
    return {"floors": (), "bespoke": True, "scenes": scenes, "outcomes": outcomes, "effects": effects}


def _mahjong_weights(number):
    """The results of a round of 三缺一, and 年急了, which pays all prizes and ends the visit."""
    weights, upset = economy("sky.mahjong_weights")[number], economy("sky.upset_chance")
    return *(weight * (1 - upset) for weight in weights), sum(weights) * upset


def _farming_weights(number):
    return economy("sky.farming_weights")[number]


def _wheel_weights(number):
    return economy("sky.wheel_weights")


def _play(game, rounds, weights, prizes, relic, stake, way_out, loss=(), more=()):
    """The scenes and drawn results of rounds which follow each other; the last one repeats.

    weights: (number of the round) -> one for each result and for each scene of `more`.
    """
    scenes, outcomes = {}, {}
    for number, (row, (onward, price, *_)) in enumerate(zip(rounds, (*rounds[1:], rounds[-1]))):
        pays, _, results, choices, again = row
        drawn = Outcomes([_scene(game, scene) for scene in (*results, *more)], partial(weights, number))
        outcomes.update((_choice(game, pay), drawn) for pay in pays)
        *plain, take, lift, lost = (_choice(game, number) for number in choices)
        options = [*((option(choice, prize),) for choice, prize in zip(plain, prizes)), (
            option(take, ((relic, 1),), gate=("at_most", relic, 0)), option(lift, gate=("relic", relic)),
        ), (option(lost, (), loss),)]
        scenes.update((_scene(game, scene), row) for scene, row in zip(results, options))
        outcomes.update((choice, ((1, {"next": _scene(game, again)}),)) for choice in (*plain, take, lift, lost))
        scenes[_scene(game, again)] = (
            option(_choice(game, onward[-1]), costs=((stake, price),)), option(_choice(game, way_out)),
        )
    return scenes, outcomes


def _mahjong():
    loss = ((LIFE, 1), (LIFE_LIMIT, 1))
    scenes, outcomes = _play(1, MAHJONG, _mahjong_weights, MAHJONG_PRIZES, POT, GOLD, 6, loss, (9,))
    scenes[_scene(1, "enter")] = option(_choice(1, 1), costs=((GOLD, MAHJONG[0][1]),)), option(_choice(1, 6))
    escape = _choice(1, 9)
    for *_, results, _, _ in MAHJONG:
        scenes[_scene(1, results[-1])] += (option(escape),)
    scenes[_scene(1, 9)] = option(_choice(1, 10), tuple(item for prize in MAHJONG_PRIZES for item in prize)),
    lifts = {_choice(1, choices[-2]): "raise_pot" for *_, choices, _ in MAHJONG}
    return _row(scenes, outcomes, {**lifts, escape: "half_shield"})


def _farming():
    scenes, outcomes = _play(2, FARMING, _farming_weights, FARMING_PRIZES, BAMBOO, HOPE, 38)
    wheel_scenes, wheel_outcomes = _play(2, WHEEL_FARMING, _wheel_weights, WHEEL_PRIZES, BAMBOO, HOPE, 40)
    scenes[_scene(2, "enter")] = (
        option(_choice(2, 1), costs=((HOPE, 2),)), option(_choice(2, 2), costs=((HOPE, 1),)),
        option(_choice(2, 41), costs=((HOPE, 2),), gate=("relic", WHEEL)), option(_choice(2, 3)),
    )
    lifts = {_choice(2, choices[-2]): "raise_bamboo" for *_, choices, _ in (*FARMING, *WHEEL_FARMING)}
    return _row({**scenes, **wheel_scenes}, {**outcomes, **wheel_outcomes}, lifts)


def _tosses():
    """掷地有声 and its throws: choice -> (level, coins needed, copperEve, scene won, scene lost)."""
    enter, scenes, outcomes, throws = [], {}, {}, {}
    over = _scene(3, 24)
    for toss in TOSSES:
        least, most, price, (pay, repay), guess, guesses, won, lost, (leave, retry), again, way_out, eve, wheel = toss
        held = ("at_least", GOLD, least) if most is None else (
            "all", ("at_least", GOLD, least), ("at_most", GOLD, most),
        )
        enter.append(option(_choice(3, pay), costs=((GOLD, price),), gate=held))
        scenes[_scene(3, guess)] = tuple(option(_choice(3, number)) for number in guesses)
        for number, (need, (scene, prizes)) in enumerate(zip(GUESSES, won)):
            throws[_choice(3, guesses[number])] = (*need, eve + 2 * number, _scene(3, scene), _scene(3, lost))
            scenes[_scene(3, scene)] = tuple(
                option(_choice(3, choice), ((item_id, count),)) for choice, item_id, count in prizes
            )
        scenes[_scene(3, lost)] = option(_choice(3, leave)), option(_choice(3, retry), gate=("relic", WHEEL))
        # PRTS leaves open which scene a throw won with 申铸轮 shows; its prize is that of the 花钱 guess.
        throws[_choice(3, retry)] = (*WHEEL_GUESS, wheel, _scene(3, won[-1][0]), over)
        outcomes[_choice(3, leave)] = Outcomes(
            (_scene(3, again), _scene(3, 1)), lambda: odds(economy("sky.toss_again_chance")),
        )
        scenes[_scene(3, again)] = option(_choice(3, repay), costs=((GOLD, price),)), option(_choice(3, way_out))
    scenes[_scene(3, "enter")] = (*enter, option(_choice(3, 2)))
    scenes[over] = option(_choice(3, 39)),
    return _row(scenes, outcomes, {choice: choice for choice in throws}), throws


def throw_guess(need, route, key):
    """Throw the coins of a guess; the page of the throw opens above the scene and leads on from there."""
    from .nodes import HOSTED_DRAW

    level, least, eve, won, lost = need
    current, record = route.player_data["rlv2"]["current"], route.node_record(SKY_SCENES)
    record["throws"] = record.get("throws", 0) + 1
    event = draw_event(current, f"{key}:throw:{record['throws']}")
    draw, bag = event["content"]["drawCopper"], current["module"]["copper"]["bag"]
    wins = sum(level in coin_levels(bag[coin]["id"]) for coin in draw["copper"]) >= least
    draw["divineEventId"] = f"rogue_5_copperEve_{eve if wins else eve + 1}"
    route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DRAW] = {
        "kind": "ENTERTAINMENT", "scene": None, "next": won if wins else lost,
    }
    return event


def raise_relic(item_id, route, key):
    """A further level of 母鼎 or 嫰竹, which the client reads as its layer."""
    for _, held in route.player_data["rlv2"]["current"]["inventory"]["relic"]:
        if held["id"] == item_id:
            held["layer"] = min(held["layer"] + 1, RELIC_LAYERS)


def lose_half_shield(route, key):
    prop = route.player_data["rlv2"]["current"]["player"]["property"]
    prop["shield"] //= 2


def drawn_game(rng, zone_id, grade, taken):
    return {"sceneSubType": rng.choice(list(GAMES))}, {}


def open_game(route, current, node_id, record):
    route.show_story_scene(GAMES[module_zone(current)["nodes"][node_id]["sceneSubType"]])


TOSS_ROW, THROWS = _tosses()
NODES = (SkyNode(
    id="ENTERTAINMENT", type=128, opened=open_game, drawn=drawn_game,
    scenes={GAMES[3]: _mahjong(), GAMES[1]: _farming(), GAMES[2]: TOSS_ROW},
    effects={
        "raise_pot": partial(raise_relic, POT), "raise_bamboo": partial(raise_relic, BAMBOO),
        "half_shield": lose_half_shield, **{choice: partial(throw_guess, need) for choice, need in THROWS.items()},
    },
),)
