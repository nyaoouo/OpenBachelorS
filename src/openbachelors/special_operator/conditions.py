"""The 18 mission templates of the node tasks, counted once when a run settles."""
from collections import defaultdict

from ..modes.rlv2 import theme_of
from .base import NodeMission, normal_band


BATTLE_TYPES = {"BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "BATTLE_SAVAGE", "BATTLE", "BATTLE_HARD"}
# The node types of 岁兽残识, whose battles are its 祸乱.
SKY_TYPES = {"BATTLE", "BATTLE_HARD"}
# LOCAL: in a run from before 岁兽残识 was built, entering it counts as this many candles.
SKY_ENTRY_CANDLES = 4


def _floor(zone_id):
    """The floor number of zone_2, zone_2_b or zone_4_1; None for side zones such as zone_sky_1."""
    number = zone_id.removeprefix("zone_").partition("_")[0]
    return int(number) if number.isdigit() else None


def _place(fact):
    return fact["zoneIndex"], fact["nodeId"]


def _entered(run, types):
    return {_place(fact) for fact in run.facts("node_enter") if fact["nodeType"] in types}


def _won(run, types):
    """Places of won battles on nodes of these types."""
    kinds = defaultdict(set)
    for fact in run.facts("node_enter"):
        kinds[_place(fact)].add(fact["nodeType"])
    return {
        _place(fact) for fact in run.facts("battle_finish")
        if fact["won"] and ({fact["nodeType"]} if "nodeType" in fact else kinds[_place(fact)]) & types
    }


def _sky_zone(run):
    """Whether the run has the real 岁兽残识 (rogue_5 `has_sky`)."""
    return "sky" in run.progress


def _spirits(run):
    """The 祸乱 nodes won."""
    # LOCAL: without the real zone, a won emergency battle stands for one.
    return _won(run, SKY_TYPES if _sky_zone(run) else {"BATTLE_ELITE"})


def _candles_spent(run, theme_id):
    spent = sum(fact["count"] for fact in run.facts("item_spend") if fact["itemId"] == f"{theme_id}_sky_ap")
    # LOCAL: without the real zone, a run that entered it has spent at least the stand-in.
    return max(spent, SKY_ENTRY_CANDLES) if spent and not _sky_zone(run) else spent


def _lit(run):
    """Operators lit as 伺烛客, once per lighting."""
    return [fact["charInstId"] for fact in run.facts("yan_candle")]


def _held(run, char_id):
    # Hired for a single battle is not recruited.
    return any(char["charId"] == char_id and char["type"] != "MERCENARY" for char in run.record["troopChars"])


def _ending(run):
    return run.brief["ending"] if run.brief["success"] else ""


def _squad(run):
    band = run.brief["band"]
    return {normal_band(run.bands, band)} if band and _ending(run) else set()


def _passed_zone(run, params):
    floor = _floor(params[5])
    left = any(_floor(fact["zoneId"]) == floor for fact in run.facts("zone_exit"))
    return int(left or bool(run.brief["success"]) and _floor(run.brief["endZoneId"]) == floor)


def _residents(run, kind):
    """The won battles against residents of a kind."""
    stages = theme_of(run.brief["theme"]).resident_stages[kind]
    return [fact for fact in run.facts("battle_finish") if fact["won"] and fact["stageId"] in stages]


def _passed_nodes(run, params):
    types = set(params[4].split(","))
    if types == SKY_TYPES:
        return len(_spirits(run))
    if types == {"BATTLE_SAVAGE"}:
        return len({_place(fact) for fact in _residents(run, "STRONGHOLD")})
    return len(_won(run, types) if types <= BATTLE_TYPES else _entered(run, types))


def _with_band(run, params):
    bands = {normal_band(run.bands, band) for band in params[4].split(",")}
    return int(bool(_squad(run) & bands) and _held(run, params[5]))


def _with_spirits(run, params):
    return int(_ending(run) == params[6] and _held(run, params[4]) and len(_spirits(run)) >= int(params[5]))


def _with_candles(run, params):
    return int(_ending(run) == params[6] and _held(run, params[4]) and len(set(_lit(run))) >= int(params[5]))


def _elite_with_char(run, params):
    return int(bool(_won(run, {"BATTLE_ELITE"})) and _held(run, params[4]))


def _named_event(run, params):
    battles = [fact for fact in run.facts("battle_finish") if fact["stageId"] == params[4]]
    seen = sum(fact.get("events", {}).get(params[5], 0) for fact in battles)
    # LOCAL fallback, as the report key is not verified: the stage won with the operator in the squad.
    return seen or int(any(fact["won"] and run.char_id in fact.get("squad", ()) for fact in battles))


def _promotions(run, params):
    return sum(fact["charId"] == params[2] and bool(fact["isUpgrade"]) for fact in run.facts("recruit"))


def _residents_beaten(run, params):
    return len(_residents(run, "ROAMING"))


def _parts_gained(run, params):
    return theme_of(run.brief["theme"]).parts_gained(run.progress)


def _parts_sold(run, params):
    return sum(fact["count"] for fact in run.facts("scrap_sale") if fact["itemType"] == params[1])


def _best(squads):
    return max((grade for endings in squads.values() for grade in endings.values()), default=-1)


def _one(params):
    return 1


def _at(index):
    return lambda params: int(params[index])


ENTRIES = (
    NodeMission(
        id="Rlv2PassZoneSpec", target=_at(4), grade=_at(3), settled=_passed_zone,
        archived=lambda squads, params: int(_best(squads) >= int(params[3])),
    ),
    NodeMission(id="Rlv2PassNodeSpec", target=_at(5), grade=_at(3), settled=_passed_nodes),
    NodeMission(id="Rlv2CandleTimes", target=_at(4), grade=_at(3), settled=lambda run, params: len(_lit(run))),
    NodeMission(
        id="Rlv2SpZoneSteps", target=_at(4), grade=_at(3),
        settled=lambda run, params: _candles_spent(run, params[1]),
    ),
    NodeMission(
        id="Rlv2BandGradeCnt", target=_at(3), grade=_at(2), settled=lambda run, params: _squad(run),
        archived=lambda squads, params: {
            band for band, endings in squads.items() if any(grade >= int(params[2]) for grade in endings.values())
        },
    ),
    NodeMission(
        id="Rlv2EndingBandGradeCnt", target=_at(3), grade=_at(2),
        settled=lambda run, params: _squad(run) if _ending(run) == params[4] else set(),
        archived=lambda squads, params: {
            band for band, endings in squads.items() if endings.get(params[4], -1) >= int(params[2])
        },
    ),
    NodeMission(id="Rlv2EndingWithBandChar", target=_one, grade=_at(3), settled=_with_band),
    NodeMission(id="Rlv2EndingWithCharPassSpBattle", target=_one, grade=_at(3), settled=_with_spirits),
    NodeMission(id="Rlv2EndingWithCandleChar", target=_one, grade=_at(3), settled=_with_candles),
    NodeMission(id="Rlv2EliteBattleWithChar", target=_one, grade=_at(3), settled=_elite_with_char),
    NodeMission(
        id="Rlv2StageSimpleEventMore", target=_at(6), grade=_at(3), settled=_named_event,
        watched=lambda params: (params[4], params[5]),
    ),
    NodeMission(
        id="Rlv2EndingModeGrade", target=_one, grade=_at(3),
        settled=lambda run, params: int(_ending(run) == params[4]),
        archived=lambda squads, params: int(any(
            endings.get(params[4], -1) >= int(params[3]) for endings in squads.values()
        )),
    ),
    NodeMission(id="Rlv2RecruitSpecificChar", target=_at(3), settled=lambda run, params: int(_held(run, params[2]))),
    NodeMission(id="Rlv2UpgradeSpecificChar", target=_at(3), settled=_promotions),
    NodeMission(id="Rlv2MeetBandit", target=_at(4), grade=_at(3), settled=_residents_beaten),
    NodeMission(id="Rlv2GainItem", target=_at(1), settled=_parts_gained),
    NodeMission(id="Rlv2ShopRecycle", target=_at(2), settled=_parts_sold),
    NodeMission(
        id="Rlv2MoveCostAp", target=_at(4), grade=_at(3), settled=lambda run, params: run.progress.get("apSpent", 0),
    ),
)
