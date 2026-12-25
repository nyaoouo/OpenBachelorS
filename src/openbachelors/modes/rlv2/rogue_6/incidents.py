"""The ordinary 不期而遇 of 黑流树海: their floors, scenes, trades and battles."""
from random import Random

from ..map import available_stages, stage_choices
from ....util.run_random import weighted_sample


BLACKFLOW_INCIDENTS = "blackflowIncidents"
# Floors and repeats from https://prts.wiki/w/沉沦者的黑流树海/事件一览
INCIDENT_FLOORS = {
    "res1": (1, 2), "res2": (1, 2), "res3": (2, 3, 4, 5, 6), "res4": (2, 3, 4, 5), "res5": (1, 2, 3, 4, 5, 6),
    "relic1": (2, 3, 4, 5), "relic2": (3, 4, 5, 6), "hire1": (2, 3, 4, 5),
    "bat1": (1, 2), "bat2": (2, 3), "bat3": (3, 4), "bat4": (4, 5, 6), "bat5": (3, 4, 5), "normal2": (3, 4, 5),
    # bat6b is the 洞中宝 of a side floor.
    "bat6": (3, 4), "bat6b": (), "normal4": (2, 3, 4, 5, 6), "task2": (2, 3, 4), "normal5": (4,), "task1": (4, 5),
}
_REPEATABLE = {"res2", "res3", "res5"}
# The kind of node an event leads to; without one on the floor it stays away.
_LEADS_TO = {"task2": "employ", "task1": "savage"}
# observed counts, lubiao.wiki, not official weights (per mille of 敲动杠杆); 0 was never seen on that floor
INCIDENT_WEIGHTS = {
    1: {"res1": 1480, "res2": 720, "res5": 1000, "bat1": 2420},
    2: {"res1": 451, "res2": 113, "res3": 0, "res4": 426, "res5": 1000, "relic1": 401, "hire1": 790,
        "bat1": 400, "bat2": 953, "normal4": 0, "task2": 377},
    3: {"res3": 1081, "res4": 1144, "res5": 1000, "relic1": 614, "relic2": 347, "hire1": 1162,
        "bat2": 519, "bat3": 1049, "bat5": 464, "normal2": 0, "bat6": 915, "normal4": 887, "task2": 408},
    4: {"res3": 282, "res4": 1014, "res5": 1000, "relic1": 568, "relic2": 476, "hire1": 555,
        "bat3": 441, "bat4": 800, "bat5": 1448, "normal2": 1853, "bat6": 670, "normal4": 1189, "task2": 324,
        "normal5": 1037, "task1": 746},
    5: {"res3": 120, "res4": 896, "res5": 1000, "relic1": 0, "relic2": 268, "hire1": 0,
        "bat4": 973, "bat5": 827, "normal2": 858, "normal4": 855, "task1": 580},
    6: {"res3": 1364, "res5": 1000, "relic2": 434, "bat4": 558, "normal4": 1166},
}
_HOLES = ("bat6", "bat6b")
_HOLE_CHOICES = {
    "enter": (1, 2), 6: (7, 8), 12: (13, 8), 17: (18, 8),
    **{scene: (scene + 1,) for scene in (2, 3, 4, 5, 8, 9, 10, 11, 13, 14, 15, 16, 18, 19, 20, 21)},
}
# Family: choices of each scene; the scenes in _RESULTS only lead back to the map.
_CHOICES = {
    "res1": {"enter": (1, 2)},
    "res2": {"enter": (1, 2, 3)},
    "res3": {"enter": (1, 2, 3, 4)},
    "res4": {"enter": (1, 2, 3)},
    "res5": {"enter": (1, 2, 3)},
    "relic1": {"enter": (1, 2, 3, 4)},
    "relic2": {"enter": (1, 2, 3)},
    "hire1": {"enter": (1, 4, 5, 6, 2, 3)},
    "bat1": {"enter": (1, 2), 1: (3,)},
    "bat2": {"enter": (1, 2), 1: (3,)},
    "bat3": {"enter": (1, 2, 4), 1: (3,), 2: (5,)},
    "bat4": {"enter": (1, 2, 4), 1: (3,), 2: (5,)},
    "bat5": {"enter": (1, 2), 1: (3, 4, 6), 5: (7, 4, 6), 6: (8, 4, 6), 3: (5,), 7: (9,), 8: (10,)},
    "normal2": {"enter": (1, 2, 3, 4, 5, 6)},
    **dict.fromkeys(_HOLES, _HOLE_CHOICES),
    "normal4": {
        "enter": (1, 2), 4: (5, 8), 8: (9, 8), 11: (12, 8), 15: (16, 8), 18: (19, 8), 22: (23, 8), 24: (25, 28, 8),
        1: (3,), 3: (4,), **{
            scene: (scene + 1,) for scene in (5, 6, 9, 10, 12, 13, 14, 16, 17, 19, 20, 21, 23, 25, 26)
        },
    },
    "task2": {"enter": (1, 2), 1: (3, 4)},
    "normal5": {"enter": (1, 2, 3, 4, 5)},
    "task1": {"enter": (1, 2), 1: (3, 4)},
}
_RESULTS = {
    "res1": (1, 2), "res2": (1, 2, 3), "res3": (1, 2, 3, 4), "res4": (1, 2, 3), "res5": (1, 2, 3),
    "relic1": (1, 2, 3, 4), "relic2": (1, 2, 3), "hire1": (1, 2, 3),
    "bat1": (2,), "bat2": (2,), "bat3": (3,), "bat4": (3,), "bat5": (2, 4, 9), "normal2": (1, 2),
    **dict.fromkeys(_HOLES, (1, 7, 22)), "normal4": (2, 7, 27), "task2": (2,), "normal5": (1, 2, 3, 4, 5),
    "task1": (2,),
}
INCIDENT_SCENES = {
    f"scene_ro6_{family}_{scene}": tuple(f"choice_ro6_{family}_{number}" for number in numbers)
    for family, scenes in _CHOICES.items() for scene, numbers in scenes.items()
} | {
    f"scene_ro6_{family}_{scene}": ("choice_leave",) for family, scenes in _RESULTS.items() for scene in scenes
}
_ENTRIES = {f"scene_ro6_{family}_enter": family for family in INCIDENT_FLOORS}

GOLD, LIFE = "rogue_6_gold", "rogue_6_hp"
CAGE = "rogue_6_scrap_G_12"
HOUND_MARK = "rogue_6_relic_cargo_12"
HOUND_STAGES = ("ro6_t_13", "ro6_t_14", "ro6_t_15", "ro6_t_16")
HALF = "half"
ANY_RELIC, PRECIOUS_RELIC = "RELIC", "SUPER_RARE"
_HOPE, _MAX_LIFE, STEPS = "rogue_6_population", "rogue_6_hpmax", "rogue_6_ap"
_TICKET = "rogue_6_recruit_ticket_"
SAP, HOUND_SAP, MEMORY = (f"rogue_6_relic_artifact_{number}" for number in (3, 4, 5))
SOURCE_KEY = "rogue_6_relic_cargo_13"
# The parts of 被歌颂的影子 have weights of their own.
DANCE_GOODS, DANCE_MOVE = "dance_goods", "dance_move"
# Choice: (price, goods). Both are pairs of an item, or a pool, and its count.
INCIDENT_TRADES = {f"choice_ro6_{choice}": trade for choice, trade in {
    "res1_1": (None, [(_HOPE, 3)]),
    "res1_2": (None, [(GOLD, 10)]),
    "res2_1": (None, [(_MAX_LIFE, 3)]),
    "res2_2": (None, [("rogue_6_shield", 5)]),
    **{f"res3_{number}": ((GOLD, 4), [(pool, 1)]) for number, pool in enumerate(("MOVE", "PASSIVE", "GOODS"), 1)},
    "res4_1": (None, [(STEPS, 2)]),
    "res4_2": ((LIFE, HALF), [(STEPS, 5)]),
    "res5_1": ((GOLD, 4), [(ANY_RELIC, 1)]),
    "res5_2": ((GOLD, 10), [(ANY_RELIC, 3)]),
    "relic1_1": (None, [("rogue_6_relic_fight_11", 1)]),
    "relic1_2": (None, [("rogue_6_relic_legacy_142", 1)]),
    "relic1_3": (None, [("rogue_6_relic_legacy_141", 1)]),
    "relic1_4": (None, [(_MAX_LIFE, 2)]),
    "relic2_1": (None, [("rogue_6_relic_fight_18", 1)]),
    "relic2_2": (None, [("rogue_6_relic_fight_19", 1)]),
    **{
        f"hire1_{number}": (None, [(_HOPE, 2), (f"{_TICKET}5star_double_{pair}_vip", 1)])
        for pair, number in enumerate((1, 4, 5, 6), 1)
    },
    "hire1_2": (None, [(_TICKET + "temp_6", 1)]),
    "bat4_4": ((GOLD, HALF), []),
    **dict.fromkeys(("bat5_3", "bat5_7", "bat5_8"), ((GOLD, 1), [])),
    "bat5_10": (None, [(PRECIOUS_RELIC, 1)]),
    "normal2_1": (None, [(HOUND_MARK, 1)]),
    "normal2_3": ((LIFE, 3), []),
    "normal2_4": ((LIFE, 2), []),
    "normal2_5": ((LIFE, 1), []),
    **{f"{hole}_{number}": (None, [(GOLD, 5)]) for hole in _HOLES for number in (3, 9, 14, 19)},
    **{f"{hole}_{number}": (None, [(ANY_RELIC, 1)]) for hole in _HOLES for number in (4, 10, 15, 20)},
    **{
        f"normal4_{number}": ((LIFE, life), [])
        for life, numbers in ((1, (1, 5)), (2, (9, 12, 16)), (3, (19, 23, 25, 28))) for number in numbers
    },
    **{
        f"normal4_{number}": (None, [gain]) for number, gain in (
            (3, (GOLD, 4)), (4, (LIFE, 1)), (6, (_HOPE, 2)), (7, (LIFE, 1)), (10, (DANCE_GOODS, 1)), (11, (LIFE, 2)),
            (13, (DANCE_MOVE, 1)), (14, (GOLD, 12)), (15, (LIFE, 2)), (17, (ANY_RELIC, 1)), (18, (LIFE, 5)),
            (20, (_HOPE, 8)), (21, ("rogue_6_squad_capacity", 1)), (22, (LIFE, 3)), (24, (ANY_RELIC, 3)),
            (26, (HOUND_SAP, 1)), (27, (STEPS, 1)),
        )
    },
    "task2_1": (None, [("rogue_6_relic_cargo_10", 1)]),
    "normal5_1": ((STEPS, 3), [(MEMORY, 1)]),
    "normal5_2": (("MOVE", 2), [(MEMORY, 1)]),
    "normal5_3": ((SOURCE_KEY, 1), [(MEMORY, 1)]),
    "normal5_4": (None, [(STEPS, 5)]),
    "normal5_5": (None, [(STEPS, 1)]),
    "task1_1": (None, [("rogue_6_relic_cargo_11", 1)]),
}.items()}
_HIRE_PAIRS = tuple(f"choice_ro6_hire1_{number}" for number in (1, 4, 5, 6))
# The four choices share one text: 3 life, but at least 1 stays.
_FLIGHTS = {4: "choice_ro6_normal2_3", 3: "choice_ro6_normal2_4", 2: "choice_ro6_normal2_5", 1: "choice_ro6_normal2_6"}
_CAGE_CHOICE, _TYRE_CHOICE, _TYRE_GOLD = "choice_ro6_normal2_1", "choice_ro6_bat4_2", 50
_KEY_CHOICE, _DANGER_CHOICE = "choice_ro6_normal5_3", "choice_ro6_normal5_4"
_LAST_DANCES = {False: "choice_ro6_normal4_25", True: "choice_ro6_normal4_28"}
LAST_COIN, _LAKE_BATTLE, _LAKE_GIFT = "choice_ro6_bat5_8", "scene_ro6_bat5_7", "scene_ro6_bat5_8"

# Choice: the scenes one of which follows. No source counts the results, so each is as likely as the others (LOCAL).
_DRAWN_SCENES = {
    f"choice_ro6_{family}_{choice}": tuple(f"scene_ro6_{family}_{scene}" for scene in scenes)
    for family, choices in {
        **dict.fromkeys(_HOLES, {1: (2, 3, 4, 5), 7: (8, 9, 10, 11), 13: (13, 14, 15, 16), 18: (18, 19, 20, 21)}),
        "normal4": {
            1: (1, 3), 5: (5, 6), 9: (9, 10), 12: (12, 13, 14), 16: (16, 17), 19: (19, 20, 21), 23: (23,), 25: (25,),
        },
    }.items() for choice, scenes in choices.items()
}

_HOLE_BITES = {f"choice_ro6_{hole}_{number}" for hole in _HOLES for number in (6, 12, 17, 22)}
INCIDENT_BATTLES = {
    "choice_ro6_bat1_3": ("ro6_t_1",),
    "choice_ro6_bat2_3": ("ro6_t_2",),
    "choice_ro6_bat3_3": ("ro6_t_3",),
    "choice_ro6_bat3_5": ("ro6_e_t_3",),
    "choice_ro6_bat4_3": ("ro6_t_4",),
    "choice_ro6_bat4_5": ("ro6_e_t_4",),
    "choice_ro6_bat5_5": ("ro6_t_5",),
    "choice_ro6_bat5_9": ("ro6_e_t_5",),
    "choice_ro6_normal2_2": HOUND_STAGES,
}
# Base experience and Originium Ingots from https://prts.wiki/w/沉沦者的黑流树海, then the relics of the stage.
_BATTLE_PAY = {
    "ro6_t_1": (10, (2, 3), 1, ANY_RELIC),
    "ro6_t_2": (12, (2,), 3, ANY_RELIC),
    "ro6_t_3": (13, (2,), 1, ANY_RELIC),
    "ro6_e_t_3": (24, (3,), 3, ANY_RELIC),
    "ro6_t_4": (25, (3,), 3, ANY_RELIC),
    "ro6_e_t_4": (36, (3,), 5, ANY_RELIC),
    "ro6_t_5": (25, (4,), 1, ANY_RELIC),
    "ro6_e_t_5": (36, (8,), 1, PRECIOUS_RELIC),
    **dict.fromkeys(HOUND_STAGES, (30, (3,), 0, ANY_RELIC)),
}


def incident_family(scene):
    return _ENTRIES.get(scene)


def draw_incidents(floor, count, seen, seed, kinds=()):
    """The entry scenes of a floor with these node kinds; a visited family stays out, or comes at half weight."""
    weights = {
        family: weight * (1 if family in seen else 2)
        for family, weight in INCIDENT_WEIGHTS[floor].items() if (family not in seen or family in _REPEATABLE)
        and (family not in _LEADS_TO or _LEADS_TO[family] in kinds)
    }
    return [f"scene_ro6_{family}_enter" for family in weighted_sample(Random(seed), weights, count)]


def draw_side_incidents(floor, count, seen, seed):
    """The same for a side floor, whose 洞中宝 is an event of its own."""
    held = {family for family in seen if family not in _HOLES} | {"bat6" for family in seen if family == "bat6b"}
    return [scene.replace("_bat6_", "_bat6b_") for scene in draw_incidents(floor, count, held, seed)]


def incident_price(choice, prop):
    """(item, count) of a choice for the current property; None when it is free."""
    price, _ = INCIDENT_TRADES.get(choice, (None, None))
    if price is None:
        return None
    item, count = price
    if count == HALF:
        count = (prop["gold"] if item == GOLD else prop["hp"]["current"]) // 2
    return item, count


def hidden_incident_choices(scene, seed, *, prop, held_parts, held_relics, sap_on_entry):
    """Choices of a scene which the client does not get at all."""
    if scene == "scene_ro6_hire1_enter":
        offered = Random(f"{seed}:hire1").choice(_HIRE_PAIRS)
        yield from (choice for choice in _HIRE_PAIRS if choice != offered)
    elif scene == "scene_ro6_bat4_enter" and prop["gold"] <= _TYRE_GOLD:
        yield _TYRE_CHOICE
    elif scene == "scene_ro6_normal2_enter":
        if CAGE not in held_parts:
            yield _CAGE_CHOICE
        shown = _FLIGHTS[min(4, prop["hp"]["current"])]
        yield from (choice for choice in _FLIGHTS.values() if choice != shown)
    elif scene == "scene_ro6_normal4_24":
        yield _LAST_DANCES[not sap_on_entry]
    elif scene == "scene_ro6_normal5_enter":
        if SOURCE_KEY not in held_relics:
            yield _KEY_CHOICE
        if CAGE not in held_parts:
            yield _DANGER_CHOICE


def lake_answer(seed, *, precious):
    """The scene after the last coin: a battle or, while one is left, a precious relic."""
    # observed share per thousand, lubiao.wiki, not an official weight.
    return Random(f"{seed}:lake").choices((_LAKE_BATTLE, _LAKE_GIFT), (803, 197))[0] if precious else _LAKE_BATTLE


def drawn_scene(choice, seed):
    """The scene a choice with several results leads to; None for any other choice."""
    if choice in _DRAWN_SCENES:
        return Random(f"{seed}:{choice}").choice(_DRAWN_SCENES[choice])


def incident_stages(choice, floor):
    """The battles one of which a choice starts."""
    # PRTS: the bite of 洞中宝 is an ordinary battle of the next floor.
    if choice in _HOLE_BITES:
        return available_stages(stage_choices("rogue_6")[0], floor + 1, "n")
    return INCIDENT_BATTLES.get(choice)


def incident_battle_pay(stage, seed):
    """(experience, ingots) of an event battle; None for any other battle."""
    if stage in _BATTLE_PAY:
        experience, gold, _, _ = _BATTLE_PAY[stage]
        return experience, Random(f"{seed}:gold").choice(gold)


def incident_battle_relics(stage, seed, relics):
    """The relic groups of an event battle, each with two different relics to pick from."""
    _, _, count, pool = _BATTLE_PAY[stage]
    candidates = [item for item, rarity in relics if pool == ANY_RELIC or rarity == pool]
    picked = Random(f"{seed}:relics").sample(candidates, min(2 * count, len(candidates)))
    return [picked[place::count] for place in range(min(count, len(picked)))]
