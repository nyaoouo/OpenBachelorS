"""The tasks of the investigations (深入调查): what each completionClass counts in the facts of a run."""
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

from ...const.filepath import CHARACTER_TABLE
from ...registry import Entry, Registry
from ...util.const_json_loader import const_json_loader
from . import theme_of
from .recruit import ALL_PROFESSIONS


# The node types which the tasks name and a run records when it enters one.
COUNTED_NODES = ("BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "DUEL", "ENTERTAINMENT", "SACRIFICE")
PERFECT = "1"  # the only battle state a task names: 完美作战


class TaskRun(NamedTuple):
    """What the count of a task may read."""

    theme: dict  # the detail of the theme in the topic table
    facts: list
    level: int
    preset: str
    ending: str | None  # the ending it was won with


@dataclass(frozen=True, kw_only=True)
class TaskClass(Entry):
    """One completionClass; the first parameter of every task is the number it needs."""

    # an investigation is offered: for each further parameter (text) -> whether it can be counted here
    params: tuple[Callable[[str], bool], ...] = ()
    # the progress is shown or settled: (run, *further parameters) -> how much is done
    done: Callable[..., int]


def supported_task(task):
    """Whether this server can count the task."""
    kind = TASK_CLASSES.get(task["completionClass"])
    if kind is None:
        return False
    number, *params = task["completionParams"].copy()
    return number.isdigit() and len(params) == len(kind.params) and all(
        check(value) for check, value in zip(kind.params, params)
    )


def task_progress(theme, task, facts, level, *, preset, ending=None):
    """(done, required) of a supported task; `preset` is the id of the investigation."""
    number, *params = task["completionParams"].copy()
    required = int(number)
    done = TASK_CLASSES.get(task["completionClass"]).done(TaskRun(theme, facts, level, preset, ending), *params)
    return min(done, required), required


def _among(known):
    return lambda listed: set(listed.split(",")) <= set(known)


def _ids(prefix):
    return lambda listed: all(name.startswith(prefix) for name in listed.split(","))


def _facts(run, kind):
    return (fact for fact in run.facts if fact["kind"] == kind)


def _item_type(run, item_id):
    items = run.theme["items"]
    return items[item_id]["type"] if item_id in items else None


def _floor_reached(run):
    return max((fact["floor"] for fact in _facts(run, "floor_enter")), default=0)


def _floor_entered(run, zone_id):
    return sum(fact["floor"] == int(zone_id.removeprefix("zone_")) for fact in _facts(run, "floor_enter"))


def _nodes_entered(run, listed):
    return sum(fact["nodeType"] in listed.split(",") for fact in _facts(run, "node_enter"))


def _hidden_found(run):
    return sum(fact["count"] for fact in _facts(run, "spzone_node_unlock"))


def _recruited(run, field_name, wanted):
    characters = const_json_loader[CHARACTER_TABLE]
    return sum(
        not fact["isUpgrade"] and fact["charId"] in characters and characters[fact["charId"]][field_name] in wanted
        for fact in _facts(run, "recruit")
    )


def _recruited_rarity(run, listed):
    # The parameter counts from 0, one star.
    return _recruited(run, "rarity", [f"TIER_{int(rarity) + 1}" for rarity in listed.split(",")])


def _items_gained(run, kind):
    return sum(fact["count"] for fact in _facts(run, "item_gain") if _item_type(run, fact["itemId"]) == kind)


def _gold_gained(run, kind):
    preset = theme_of(run.theme["gameConst"]["goldItemId"].removesuffix("_gold")).investigations.get(run.preset)
    if preset is None or not preset.battle_gold_only:
        return _items_gained(run, kind) + sum(
            fact["count"] * _given(run, fact["itemId"], kind) for fact in _facts(run, "item_gain") if fact["count"] > 0
        )
    gold_id = run.theme["gameConst"]["goldItemId"]
    return sum(
        fact["count"] for fact in _facts(run, "item_gain")
        if fact["itemId"] == gold_id and fact.get("source") == "battle" and fact["count"] > 0
    )


def _given(run, item_id, kind):
    """What a relic gives at once of a resource; no fact of its own tells it."""
    relics = run.theme["relics"]
    if item_id not in relics:
        return 0
    rows = [
        {row["key"]: row for _, row in buff["blackboard"]}
        for _, buff in relics[item_id]["buffs"] if buff["key"] == "immediate_reward"
    ]
    return sum(int(row["count"]["value"]) for row in rows if _item_type(run, row["id"]["valueStr"]) == kind)


def preset_levels(theme, preset, grade=0):
    """The levels which an investigation has in place of the common ones, else None."""
    tables, key = theme["detailConst"]["predefinedLevelTable"], f"CHALLENGE_{grade}_{preset}"
    return tables[key]["levels"] if key in tables else None


def _hope_gained(run, kind):
    """The hope of the levels reached, of the gains recorded and of the relics gained; not what the run starts with."""
    levels = preset_levels(run.theme, run.preset) or run.theme["detailConst"]["playerLevelTable"]
    return sum(levels[str(level)]["populationUp"] for level in range(2, run.level + 1)) + sum(
        fact["count"] * (1 if _item_type(run, fact["itemId"]) == kind else _given(run, fact["itemId"], kind))
        for fact in _facts(run, "item_gain") if fact["count"] > 0
    )


def gold_spent(facts, theme):
    """The ingots of every payment; most seasons refresh a shelf for something else."""
    const = theme["gameConst"]
    refresh_price = "cost" if const["shopRefreshCostId"] == const["goldItemId"] else "goldCost"
    amounts = {"item_spend": "count", "shop_refresh": refresh_price}
    return sum(
        fact.get(amounts.get(fact["kind"], "goldCost"), 0) for fact in facts
        if fact["kind"] != "item_spend" or fact["itemId"] == const["goldItemId"]
    )


def _gold_spent(run, kind):
    return gold_spent(run.facts, run.theme)


def _items_spent(run, kind):
    return sum(fact["count"] for fact in _facts(run, "item_cost") if _item_type(run, fact["itemId"]) == kind)


def _life_spent(run, kind):
    """The life paid while the run stands on a node without a battle."""
    spent, fighting = 0, False
    for fact in run.facts:
        if fact["kind"] == "node_enter":
            fighting = "BATTLE" in fact["nodeType"] or fact["nodeType"] == "DUEL"
        elif fighting:
            continue
        elif fact["kind"] in ("item_cost", "item_spend"):
            spent += fact["count"] if _item_type(run, fact["itemId"]) == kind else 0
        else:
            spent += fact.get("hpCost", 0)
    return spent


ITEMS_GAINED = {"GOLD": _gold_gained, "RELIC": _items_gained, "POPULATION": _hope_gained}
ITEMS_SPENT = {"GOLD": _gold_spent, "DICE_POINT": _items_spent, "KEY_POINT": _items_spent, "HP": _life_spent}


def _ending_won(run, listed):
    return int(run.ending in listed.split(","))


def _ending_won_with(run, listed, profession, count):
    """The squad is that of the last battle won."""
    characters = const_json_loader[CHARACTER_TABLE]
    squads = [fact.get("squad", ()) for fact in _facts(run, "battle_finish") if fact["won"]]
    held = sum(
        char_id in characters and characters[char_id]["profession"] == profession
        for char_id in (squads[-1] if squads else ())
    )
    return int(held >= int(count) and _ending_won(run, listed))


def _vision_reached(run, value):
    """Read off every fact which holds the 抗干扰指数 of its moment."""
    return int(max((fact.get("vision", 0) for fact in run.facts), default=0) >= int(value))


def _kills(run):
    return sum(max(0, fact["kills"]) for fact in _facts(run, "battle_finish"))


def _named(enemy_id, listed):
    """A level can hold a variant under the id of an enemy and a suffix."""
    return any(enemy_id == enemy or enemy_id.startswith(f"{enemy}_") for enemy in listed.split(","))


def _kills_among(run, listed, *, others=False):
    """The kills of the enemies listed, or of all others."""
    return sum(
        count for fact in _facts(run, "battle_finish") for enemy_id, count in fact.get("enemyKills", {}).items()
        if _named(enemy_id, listed) != others
    )


def _perfect_battles(run, state):
    return sum(fact["won"] and fact.get("perfect") is True for fact in _facts(run, "battle_finish"))


TASK_CLASSES: Registry[TaskClass] = Registry("rlv2-challenge-tasks", lambda: (
    TaskClass(id="LEVEL_REACH", done=lambda run: run.level),
    TaskClass(id="ZONE_ENTER", done=_floor_reached),
    TaskClass(
        id="CERTAIN_ZONE_ENTER", params=(lambda zone_id: zone_id.removeprefix("zone_").isdigit(),), done=_floor_entered,
    ),
    TaskClass(id="NODE_ENTER", params=(_among(COUNTED_NODES),), done=_nodes_entered),
    TaskClass(id="SPZONE_NODE_UNLOCK", done=_hidden_found),
    TaskClass(id="ITEM_GET", params=(_among(ITEMS_GAINED),), done=lambda run, kind: ITEMS_GAINED[kind](run, kind)),
    TaskClass(id="ITEM_COST", params=(_among(ITEMS_SPENT),), done=lambda run, kind: ITEMS_SPENT[kind](run, kind)),
    TaskClass(
        id="CHAR_RECRUIT", params=(_among(ALL_PROFESSIONS),),
        done=lambda run, listed: _recruited(run, "profession", listed.split(",")),
    ),
    TaskClass(id="CHAR_RECRUIT_RARITY", params=(_among("012345"),), done=_recruited_rarity),
    TaskClass(id="TOTEM_USE", done=lambda run: sum(1 for _ in _facts(run, "totem_use"))),
    TaskClass(id="VISION_REACH", params=(str.isdigit,), done=_vision_reached),
    TaskClass(id="BATTLE_STATE", params=(_among((PERFECT,)),), done=_perfect_battles),
    TaskClass(id="ENEMY_KILL", done=_kills),
    TaskClass(id="CERTAIN_ENEMY_KILL", params=(_ids("enemy_"),), done=_kills_among),
    TaskClass(
        id="ENEMY_KILL_EXCLUDE", params=(_ids("enemy_"),),
        done=lambda run, listed: _kills_among(run, listed, others=True),
    ),
    TaskClass(id="ENEMY_ESCAPE", done=lambda run: sum(fact.get("escaped", 0) for fact in _facts(run, "battle_finish"))),
    TaskClass(id="ENDING_PASS", params=(_ids("ro"),), done=_ending_won),
    TaskClass(
        id="ENDING_PROFESSION_PASS", params=(_ids("ro"), _among(ALL_PROFESSIONS), str.isdigit), done=_ending_won_with,
    ),
))
