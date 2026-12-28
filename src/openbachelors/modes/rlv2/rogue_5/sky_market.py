"""rogue_5 岁的界园志异, module SKY: 故肆, the trades of 点睛 in both zones."""
from random import Random

from ...run_economy import economy
from ..incident_events import option
from ..items import apply_run_resource
from .copper import DIVINATION_KIT
from .memory import YAN_MOJI, YAN_SCOPE
from .relics import SKY_CANDLE
from .sky import RANDOM_RELIC, RARER_RELIC, candles
from .sky_map import ZONE_INDEXES
from .sky_nodes import SkyNode
from .wrath import can_pacify, pacify_wrath


GOLD, LIFE, HOPE = "rogue_5_gold", "rogue_5_hp", "rogue_5_population"
SHIELD, LIFE_LIMIT = "rogue_5_shield", "rogue_5_hpmax"
RULER = "rogue_5_relic_explore_12"  # 未建尺
MERCILESS = "rogue_5_relic_final_9"  # 不赦
RULER_STEPS = "ruler"  # in the progress of the Sky: how many of the ways of 未建尺 the run has taken
MARKET = "scene_ro5_market_enter"
# Costs and gains by the texts of the choices. A trade: its choice, the scene after it, the choice which repeats it,
# the way out, cost, gain.
TRADES = (
    (1, 1, 8, 9, (GOLD, 10), (LIFE, 6)),
    (2, 3, 10, 9, (GOLD, 8), (RANDOM_RELIC, 1)),
    (3, 4, 11, 9, (GOLD, 10), (SHIELD, 5)),
    (4, 5, 12, 9, (HOPE, 3), (RANDOM_RELIC, 1)),
    (5, 6, 13, 9, (LIFE, 5), (SHIELD, 6)),
    (6, 7, 14, 15, (LIFE, 5), (GOLD, 15)),
)
# The ways of 未建尺, each once a run: its choice at the counter, the one which follows the way before it at once and
# its candles, the scene after it, the way out there. A visit goes on where the last one stopped (PRTS 进度继承).
RULER_WAYS = (
    (16, None, 0, 14, 23), (17, 21, 1, 15, 24), (18, 22, 1, 16, 25), (19, 26, 1, 17, 28), (20, 27, 0, 18, None),
)
RULER_GAINS = ((GOLD, 12), (LIFE_LIMIT, 6), (SHIELD, 10), (HOPE, 6), (RARER_RELIC, 2))
SCOPE_WAY = "choice_ro5_market_31"  # 点墨生器, the first step of 结局五
# 今昔境 sells candles only: the choice, cost and candles of each trade, once a run (PRTS); then the one which follows
# the trade for ingots and comes again and again, and the ways of 未建尺 as above, whose progress both zones share.
PAST_MARKET = "scene_ro5_marketsp_enter"
CANDLE_TRADES = ((1, (DIVINATION_KIT, 6), 3), (2, (GOLD, 30), 3), (3, (LIFE, 10), 3), (4, (SHIELD, 10), 3))
CANDLES_AGAIN = (20, (GOLD, 30), 2)
CANDLES_SOLD = "candlesSold"  # in the progress of the Sky: the numbers of the trades taken
PAST_RULER_WAYS = (
    (6, None, 0, 2, 13), (7, 11, 1, 3, 14), (8, 12, 1, 4, 15), (9, 16, 1, 5, 18), (10, 17, 0, 6, None),
)


def _scene(number, family="market"):
    return f"scene_ro5_{family}_{number}"


def _option(number, reward=None, cost=None, *, family="market", **gate):
    return option(f"choice_ro5_{family}_{number}", (reward,) if reward else (), (cost,) if cost else (), **gate)


def _ruler_scenes(ways, family):
    """The scene behind each way of 未建尺, which offers the next one, and the effects of the ways."""
    scenes = {
        _scene(after, family): (
            _option(onward, gain, (SKY_CANDLE, price) if price else None, family=family),
            _option(way_out, family=family),
        ) for (*_, after, way_out), (_, onward, price, *_), gain in zip(ways, ways[1:], RULER_GAINS[1:])
    }
    numbers = [number for way in ways for number in way[:2] if number is not None]
    return scenes, {f"choice_ro5_{family}_{number}": "ruler" for number in numbers}


def _gold_exchange(route):
    current = route.player_data["rlv2"]["current"]
    return can_pacify(current) and current["player"]["property"]["gold"] > 0


def _candle_exchange(route):
    current = route.player_data["rlv2"]["current"]
    return can_pacify(current) and candles(current) > 2


def _market():
    scenes = {
        MARKET: (
            _option(43), _option(39), _option(36), _option(31),
            _option(30, gate=("all", ("relic", YAN_MOJI), ("at_most", MERCILESS, 0))), _option(34),
        ),
        _scene(26): (
            *(_option(number, gain, cost) for number, _, _, _, cost, gain in TRADES),
            *(_option(way[0], gain, gate=("relic", RULER)) for way, gain in zip(RULER_WAYS, RULER_GAINS)),
            _option(7),
        ),
        _scene(19): (_option(32, (YAN_SCOPE, 1), (LIFE_LIMIT, 5)), _option(34)),
        _scene(20): (_option(33),),
        _scene(21): (_option(35), _option(40)),
        _scene(23): (_option(37, (MERCILESS, 1)), _option(38)),
        _scene(25): (_option(41, cost=(SKY_CANDLE, 2)), _option(42)),
    }
    for _, after, again, way_out, cost, gain in TRADES:
        scenes[_scene(after)] = _option(again, gain, cost), _option(way_out)
    ruler, effects = _ruler_scenes(RULER_WAYS, "market")
    scenes.update(ruler)
    effects.update({
        "choice_ro5_market_32": "scope", "choice_ro5_market_35": "wrath_gold", "choice_ro5_market_41": "wrath_candles",
    })
    conditions = {
        "choice_ro5_market_36": _gold_exchange, "choice_ro5_market_35": _gold_exchange,
        "choice_ro5_market_39": _candle_exchange, "choice_ro5_market_41": _candle_exchange,
    }
    return {"floors": (), "bespoke": True, "scenes": scenes, "effects": effects, "conditions": conditions}


def _past_market():
    trades = (*CANDLE_TRADES, CANDLES_AGAIN)
    scenes, effects = _ruler_scenes(PAST_RULER_WAYS, "marketsp")
    scenes[PAST_MARKET] = (
        *(_option(number, (SKY_CANDLE, count), cost, family="marketsp") for number, cost, count in trades),
        *(
            _option(way[0], gain, family="marketsp", gate=("relic", RULER))
            for way, gain in zip(PAST_RULER_WAYS, RULER_GAINS)
        ),
        _option(5, (HOPE, 2), family="marketsp"),
    )
    effects.update({f"choice_ro5_marketsp_{number}": "candles" for number, *_ in CANDLE_TRADES})
    return {"floors": (), "bespoke": True, "scenes": scenes, "effects": effects}


def scope_offered(route):
    """Whether 追忆仪 waits for this run; the old detour asks the same record."""
    state = route.route_state()
    memory = state.get("memory") if state is not None else None
    return memory is not None and memory["phase"] == "offered" and not route.behind_last_gate()


def open_market(route, current, node_id, record):
    """Show 点睛, less the ways which this visit or this run does not have."""
    sky = route.sky_progress()
    if current["player"]["cursor"]["zone"] == ZONE_INDEXES["zone_sky_2"]:
        return open_past_market(route, sky, record)
    record["visits"] = record.get("visits", 0) + 1
    place = f"{current['player']['cursor']['zone']}:{node_id}:{record['visits']}"
    rng = Random(f"{route.procedural_seed()}:yan-sky-market:{place}")
    hidden = [trade[0] for trade in rng.sample(TRADES, len(TRADES) - economy("sky.market_trades"))]
    hidden += [way[0] for number, way in enumerate(RULER_WAYS) if number != sky.get(RULER_STEPS, 0)]
    record["hidden"] = [f"choice_ro5_market_{number}" for number in hidden]
    if not scope_offered(route):
        record["hidden"].append(SCOPE_WAY)
    route.show_story_scene(MARKET)


def open_past_market(route, sky, record):
    """点睛 of 今昔境, less the trades and ways the run has taken."""
    hidden = list(sold := sky.get(CANDLES_SOLD, []))
    if CANDLE_TRADES[1][0] not in sold:
        hidden.append(CANDLES_AGAIN[0])
    hidden += [way[0] for number, way in enumerate(PAST_RULER_WAYS) if number != sky.get(RULER_STEPS, 0)]
    record["hidden"] = [f"choice_ro5_marketsp_{number}" for number in hidden]
    route.show_story_scene(PAST_MARKET)


def exchange_gold(route, key):
    current = route.player_data["rlv2"]["current"]
    count = current["player"]["property"]["gold"]
    route.pay_node_cost(current, {"type": "GOLD", "count": count})
    route.record_item("item_spend", GOLD, count, "yan_sky")
    pacify_wrath(route, current)


def exchange_candles(route, key):
    pacify_wrath(route, route.player_data["rlv2"]["current"])


def buy_candles(route, key):
    number = int(route.request_json["choice"].rpartition("_")[2])
    route.sky_progress().setdefault(CANDLES_SOLD, []).append(number)


def take_ruler_way(route, key):
    sky = route.sky_progress()
    sky[RULER_STEPS] = sky.get(RULER_STEPS, 0) + 1


def take_scope(route, key):
    """追忆仪 takes all ingots and all hope with it."""
    prop = route.player_data["rlv2"]["current"]["player"]["property"]
    hope = prop["population"]["max"] - prop["population"]["cost"]
    for item_id, kind, count in ((GOLD, "GOLD", prop["gold"]), (HOPE, "POPULATION", hope)):
        if count:
            apply_run_resource(prop, kind, -count)
            route.record_item("item_spend", item_id, count, "yan_memory")
    route.route_state()["memory"]["phase"] = "scope_owned"


NODES = (SkyNode(
    id="MARKET", type=256, opened=open_market, scenes={MARKET: _market(), PAST_MARKET: _past_market()},
    effects={
        "ruler": take_ruler_way, "scope": take_scope, "candles": buy_candles,
        "wrath_gold": exchange_gold, "wrath_candles": exchange_candles,
    },
),)
