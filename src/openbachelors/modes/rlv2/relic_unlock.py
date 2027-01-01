"""Relic unlock conditions of the themes which register them, read from the official condition texts.

A settled ordinary run adds to the account's counters; a new run takes the ids which are open once, when it starts.
"""
import re
from collections import Counter
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cache

from ...const.filepath import CHARACTER_TABLE, ENEMY_HANDBOOK_TABLE, ROGUELIKE_TOPIC_TABLE
from ...registry import Entry, Registry
from ...user.guide import mapping_items
from ...util.const_json_loader import ConstJson, const_json_loader
from . import theme_of
from .archive import mark_missing
from .base import RelicUnlocks
from .battle_report import deployments, enemy_totals, report_stats
from .progress import season_rules
from .relics import relics_gained
from .squad_unlock import PROFESSIONS, _talent_ids


# extra save: {theme id: {counter key: amount}} of the settled runs
RELIC_UNLOCK_COUNTERS = "relicUnlockCounters"
# run progress: what this run adds, {"counts": {counter key: amount}, "deploys": n, "lifeLost": n}
RELIC_UNLOCK_TALLY = "relicUnlockTally"
# run progress: ids which were open when the run started
UNLOCKED_RELICS = "unlockedRelics"
# Extra draws allowed for this run only, kept apart from the account's settlement baseline.
EXTRA_RELICS = "extraRelics"
FLOORS = {"一": 1, "二": 2, "三": 3, "四": 4}
RARITIES = {"五": "TIER_5", "六": "TIER_6"}
_PLAYER = ContextVar("unlocked_relics_player", default=None)


@dataclass(frozen=True)
class Account:
    """What the archive holds when a run starts; progress is outer.<theme>."""

    theme_id: str
    detail: dict
    progress: dict
    rules: RelicUnlocks

    def record(self, key):
        record = self.progress["record"] if "record" in self.progress else {}
        return record[key] if key in record else {}


@dataclass(frozen=True)
class Battle:
    """An accepted battle report; lost and left are None when the report does not say the life."""

    rules: RelicUnlocks
    stage_id: str
    stage: dict
    won: bool
    lost: int | None
    left: int | None
    squad: tuple[str, ...]
    current: dict
    stats: dict


@dataclass(frozen=True)
class FloorLeft:
    """The state of a run which goes on from a floor to the next one."""

    floor: int
    current: dict


@dataclass(frozen=True)
class Run:
    """An ordinary run being settled."""

    detail: dict
    brief: dict
    record: dict
    current: dict
    facts: list
    tally: dict
    relics: int


@dataclass(frozen=True, kw_only=True)
class UnlockCondition(Entry):
    """One family of relic unlock conditions; the id is the name a theme row uses."""

    # the text, without line breaks and its update and run prefixes; groups `what` and `need`, need else 1
    pattern: str | None = None
    # the counter keeps the best single amount, not the sum
    peak: bool = False
    # a run starts: (account, what) -> what the archive already proves; the larger of this and the counter holds
    proven: Callable | None = None
    # a battle report is accepted: (battle, what) -> amount
    battle: Callable | None = None
    # the run leaves a floor: (floor_left, what) -> amount
    floor_left: Callable | None = None
    # an ordinary run settles: (run, what) -> amount
    settled: Callable | None = None


def _positive(counts):
    return sum(count for _, count in mapping_items(counts) if type(count) is int and count > 0)


def _endings_proven(account, what):
    endings = account.record("endingCnt")
    normal = endings["NORMAL"] if "NORMAL" in endings else {}
    wanted = {what} if what else {ending for ending, _ in account.detail["endings"]}
    return sum(count for ending, count in mapping_items(normal) if ending in wanted and count > 0)


def _squad_ending_proven(account, what):
    items = account.detail["items"]
    return sum(
        _positive(endings) for band, endings in mapping_items(account.record("bandCnt"))
        if band in items and items[band]["name"] == what
    )


def subjects(what):
    """The names of `“甲”】或【“乙”` or `“甲”或“乙”`."""
    return re.split(r"】或【|(?<=”)或(?=“)", what)


def _boss_proven(account, what):
    stages = {stage for name in subjects(what) for stage in account.rules.bosses.get(name, ())}
    return sum(count for stage, count in mapping_items(account.record("stageCnt")) if stage in stages)


def _band_ending_proven(account, what):
    """Endings reached with a squad; what is "squad id:ending id"."""
    band_id, ending = what.split(":")
    bands = account.record("bandCnt")
    return bands[band_id][ending] if band_id in bands and ending in bands[band_id] else 0


def _talent_proven(account, what):
    buff = account.progress["buff"] if "buff" in account.progress else {}
    unlocked = buff["unlocked"] if "unlocked" in buff else {}
    return int(any(key in unlocked and unlocked[key] for key in _talent_ids(account.theme_id, what)))


def _bank_proven(key):
    def proven(account, what):
        bank = account.progress["bank"] if "bank" in account.progress else {}
        return bank[key] if key in bank else 0

    return proven


@cache
def _named_enemies(name):
    handbook = const_json_loader[ENEMY_HANDBOOK_TABLE]["enemyData"]
    return frozenset(
        enemy_id for enemy_id, enemy in handbook if (enemy["name"] or "").strip("“”") == name.strip("“”")
    )


def _enemy_count(battle, what, *counters):
    enemies = set()
    for name in subjects(what):
        enemies.update(battle.rules.enemies.get(name) or _named_enemies(name))
    return sum(count for enemy_id, count in enemy_totals(battle.stats, *counters).items() if enemy_id in enemies)


def _killed(battle, what):
    return _enemy_count(battle, what, "HP_ZERO", "FALLDOWN", 0, 1)


def _leaked(battle, what):
    return _enemy_count(battle, what, "REACH_EXIT", "DEADLIKE_REACH_EXIT", 2, 4)


def _stage_named(battle, text):
    """Whether the stage of the battle is the one `(紧急)作战【name】` means."""
    kind, name = text[:-1].split("【")
    return battle.stage["name"] == name and (not kind.startswith("紧急") or bool(battle.stage["isElite"]))


def _flawless(battle, what):
    return int(battle.won and battle.lost == 0 and _stage_named(battle, what))


def _light_loss(battle, what):
    bound, text = what.split("点目标生命的情况下胜利")
    return int(battle.won and battle.lost is not None and battle.lost <= int(bound) and _stage_named(battle, text))


def _profession_count(battle, what):
    characters = const_json_loader[CHARACTER_TABLE]
    wanted = PROFESSIONS[what]
    return sum(characters[char_id]["profession"] == wanted for char_id in battle.squad if char_id in characters)


def _rarity_held(current, what):
    characters = const_json_loader[CHARACTER_TABLE]
    return sum(
        char["charId"] in characters and characters[char["charId"]]["rarity"] == RARITIES[what]
        for _, char in current["troop"]["chars"]
    )


def _capacity(current, what):
    return current["player"]["property"]["capacity"]


def _small_squad(battle, what):
    most, stage_id = what.split(":")
    return int(battle.won and battle.stage_id == stage_id and 0 < len(battle.squad) <= int(most))


def _end_property(read):
    """A value of the run at the end, for a run which reached an ending."""
    def settled(run, what):
        return read(run) if run.brief["success"] else 0

    return settled


def _facts(run, kind):
    return (fact for fact in run.facts if fact["kind"] == kind)


def _recruited(upgrade):
    """Recruits or promotions of a run; a text with `what` leaves out those of the initial tickets."""
    def settled(run, what):
        tickets = run.current["inventory"]["recruit"]
        return sum(
            fact["isUpgrade"] == upgrade
            and not (what and fact["ticketId"] in tickets and tickets[fact["ticketId"]]["from"] == "initial")
            for fact in _facts(run, "recruit")
        )

    return settled


def _node(fact):
    """The cell a fact comes from; a side floor has the node ids of its floor."""
    return fact.get("zoneIndex", fact["floor"]), fact["nodeId"]


def _quiet_nodes(run, what):
    return len({
        _node(fact) for fact in _facts(run, "node_enter")
        if "BATTLE" not in fact["nodeType"] and fact["nodeType"] not in ("DUEL", "EMPTY")
    })


def _event_choices(run, what):
    """The choices made in the scenes of an event, by its title."""
    named = {scene_id for scene_id, scene in run.detail["choiceScenes"] if scene["title"] == what}
    return (fact for fact in _facts(run, "choice_resolve") if fact["sceneId"] in named)


def _events_entered(run, what):
    return len({_node(fact) for fact in _event_choices(run, what)})


def _tries(run, what):
    """{visited node: how often an option with a drawn result, such as a toss, was taken} of an event."""
    choices = run.detail["choices"]
    return Counter(
        _node(fact) for fact in _event_choices(run, what)
        if fact["choiceId"] in choices and choices[fact["choiceId"]]["type"] == "NEXT_PROB"
    )


def _gold_gained(run, what):
    gold_id = run.detail["gameConst"]["goldItemId"]
    return sum(fact["count"] for fact in _facts(run, "item_gain") if fact["itemId"] == gold_id and fact["count"] > 0)


def _resource_gained(run, what):
    """Gains of every item type which has an item of this name; what squads and talents give is not recorded."""
    items = run.detail["items"]
    kinds = {item["type"] for _, item in items if item["name"] == what}
    return sum(
        fact["count"] for fact in _facts(run, "item_gain")
        if fact["itemId"] in items and items[fact["itemId"]]["type"] in kinds
    )


def _lines_left(left, what):
    characters = const_json_loader[CHARACTER_TABLE]
    positions = [
        characters[char["charId"]]["position"]
        for _, char in left.current["troop"]["chars"] if char["charId"] in characters
    ]
    return int(left.floor == 3 and max(positions.count("RANGED"), positions.count("MELEE")) >= int(what))


CONDITIONS = (
    UnlockCondition(
        id="ending", pattern=r"完成(?:一次)?游戏结局|通关结局(?P<need>\d+)次", proven=_endings_proven,
    ),
    UnlockCondition(id="squad_ending", pattern=r"选择【(?P<what>.+?分队)】完成游戏结局", proven=_squad_ending_proven),
    UnlockCondition(id="boss", pattern=r"累计击败领袖【(?P<what>.+)】(?P<need>\d+)次", proven=_boss_proven),
    UnlockCondition(
        id="wins", pattern=r"累计胜利(?P<need>\d+)场战斗",
        proven=lambda account, what: _positive(account.record("stageCnt")),
    ),
    UnlockCondition(id="talent", pattern=r"认知塑造中解锁【(?P<what>.+?)】", proven=_talent_proven),
    UnlockCondition(
        id="bank_record", pattern=r"在“前瞻性投资系统”中的投资储备余额最高达到过(?P<need>\d+)",
        proven=_bank_proven("record"),
    ),
    UnlockCondition(
        id="bank_put", pattern=r"在“前瞻性投资系统”中的累计投资额达到(?P<need>\d+)", proven=_bank_proven("totalPut"),
    ),
    UnlockCondition(
        id="floor", pattern=r"通过第(?P<what>[一二三四])层【.+?】",
        proven=lambda account, what: int(_endings_proven(account, "") > 0),
        floor_left=lambda left, what: int(left.floor == FLOORS[what]),
    ),
    UnlockCondition(
        id="end_gold", pattern=r"剩余不小于(?P<need>\d+)源石锭时完成游戏结局", peak=True,
        settled=_end_property(lambda run: run.brief["endProperty"]["gold"]),
    ),
    UnlockCondition(
        id="end_hope", pattern=r"剩余不小于(?P<need>\d+)点希望时完成游戏结局", peak=True,
        settled=_end_property(
            lambda run: run.brief["endProperty"]["populationMax"] - run.brief["endProperty"]["populationCost"]
        ),
    ),
    UnlockCondition(
        id="end_hope_max", pattern=r"拥有不小于(?P<need>\d+)点以上希望上限时完成游戏结局", peak=True,
        settled=_end_property(lambda run: run.brief["endProperty"]["populationMax"]),
    ),
    UnlockCondition(
        id="end_chars", pattern=r"拥有不小于(?P<need>\d+)名干员时完成游戏结局", peak=True,
        settled=_end_property(lambda run: len(run.record["troopChars"])),
    ),
    UnlockCondition(
        id="end_deploys", pattern=r"累计在战斗中部署干员不小于(?P<need>\d+)次的情况下完成游戏结局", peak=True,
        settled=_end_property(lambda run: run.tally.get("deploys", 0)),
    ),
    UnlockCondition(
        id="end_life_lost", pattern=r"累计失去不小于(?P<need>\d+)目标生命的情况下完成游戏结局", peak=True,
        settled=_end_property(lambda run: run.tally.get("lifeLost", 0)),
    ),
    UnlockCondition(
        id="battle_life_lost", pattern=r"在一次战斗中累计失去(?P<need>\d+)目标生命（包含战斗失败）", peak=True,
        battle=lambda battle, what: battle.lost or 0,
    ),
    UnlockCondition(
        id="flawless", pattern=r"在不损失目标生命的情况下胜利(?P<what>(?:紧急)?(?:作战|战斗)【.+?】)", battle=_flawless,
    ),
    UnlockCondition(
        id="light_loss", pattern=r"在损失不超过(?P<what>\d+点目标生命的情况下胜利(?:紧急)?(?:作战|战斗)【.+?】)",
        battle=_light_loss,
    ),
    UnlockCondition(
        id="squad_won", pattern=r"携带不小于(?P<need>\d+)名(?P<what>..)干员胜利一场战斗", peak=True,
        battle=lambda battle, what: _profession_count(battle, what) if battle.won else 0,
    ),
    UnlockCondition(
        id="squad_fought", pattern=r"携带不小于(?P<need>\d+)名(?P<what>..)干员完成一场战斗", peak=True,
        battle=_profession_count,
    ),
    UnlockCondition(
        id="rarity_held", pattern=r"在任意时刻拥有(?P<need>\d+)个(?P<what>[五六])星干员", peak=True,
        battle=lambda battle, what: _rarity_held(battle.current, what),
        settled=lambda run, what: _rarity_held(run.current, what),
    ),
    UnlockCondition(
        id="capacity", pattern=r"在任意时刻拥有不小于(?P<need>\d+)个可携带干员数", peak=True,
        battle=lambda battle, what: _capacity(battle.current, what),
        settled=lambda run, what: _capacity(run.current, what),
    ),
    UnlockCondition(
        id="recruits", pattern=r"累计招募总共(?P<need>\d+)名干员(?P<what>（初始不计算）)?", settled=_recruited(False),
    ),
    UnlockCondition(
        id="promotions", pattern=r"累计进阶总共(?P<need>\d+)名干员(?P<what>（初始不计算）)?", settled=_recruited(True),
    ),
    UnlockCondition(
        id="spent", pattern=r"累计在商店消费(?P<need>\d+)源石锭",
        settled=lambda run, what: sum(fact.get("goldCost", 0) for fact in _facts(run, "shop_purchase")),
    ),
    UnlockCondition(id="gold", pattern=r"累计获得(?P<need>\d+)源石锭", settled=_gold_gained),
    UnlockCondition(
        id="hope", pattern=r"累计获得(?P<need>\d+)希望",
        settled=lambda run, what: run.brief["endProperty"]["populationMax"],
    ),
    UnlockCondition(
        id="relics", pattern=r"累计获得收藏品(?P<need>\d+)[次件]",
        settled=lambda run, what: run.relics,
    ),
    UnlockCondition(id="quiet_nodes", pattern=r"累计进入(?P<need>\d+)次.*?非战斗(?:格|节点)", settled=_quiet_nodes),
    UnlockCondition(id="events", pattern=r"累计进入事件【(?P<what>.+?)】(?P<need>\d+)次", settled=_events_entered),
    UnlockCondition(
        id="wins_at_one", pattern=r"累计在目标生命值为1的情况下战斗胜利(?P<need>\d+)次",
        battle=lambda battle, what: int(battle.won and battle.left == 1),
    ),
    UnlockCondition(
        id="life_lost", pattern=r"累计(?:失去|损失)(?P<need>\d+)目标生命",
        battle=lambda battle, what: battle.lost or 0,
    ),
    UnlockCondition(
        id="healing", pattern=r"累计治疗总量不小于(?P<need>\d+)",
        battle=lambda battle, what: max(0, int(battle.stats.get("totalHeal") or 0)),
    ),
    UnlockCondition(id="kills", pattern=r"累计击败(?P<need>\d+)个[【“](?P<what>.+?)[】”](?:敌人)?", battle=_killed),
    UnlockCondition(id="leaks", pattern=r"累计使(?P<need>\d+)个【(?P<what>.+?)】(?:敌人)?进入目标点", battle=_leaked),
    UnlockCondition(id="found", pattern=r"找到并消灭一个(?P<what>“.+”)", battle=_killed),
    UnlockCondition(
        id="gold_zero_floor3", pattern=r"在源石锭恰好等于0时通过第三层【.+?】",
        floor_left=lambda left, what: int(left.floor == 3 and left.current["player"]["property"]["gold"] == 0),
    ),
    UnlockCondition(
        id="life_floor3", pattern=r"在目标生命值不小于(?P<need>\d+)时通过第三层【.+?】", peak=True,
        floor_left=lambda left, what: left.current["player"]["property"]["hp"]["current"] if left.floor == 3 else 0,
    ),
    UnlockCondition(
        id="lines_floor3",
        pattern=r"通过第三层【.+?】时已招募大于等于(?P<what>\d+)名远程位干员或大于等于\d+名近战位干员，累计(?P<need>\d+)次",
        floor_left=_lines_left,
    ),
    # hidden rows only
    UnlockCondition(id="squad_ending_of", proven=_band_ending_proven),
    # hidden rows only: battles won in the settled ordinary runs, where 欢乐云游 opens nothing
    UnlockCondition(id="wins_counted", battle=lambda battle, what: int(battle.won)),
    # hidden rows only: (what "most:stage id") a stage won with at most so many operators in the squad
    UnlockCondition(id="small_squad", battle=_small_squad),
    UnlockCondition(
        id="event_streak", pattern=r"在一次【(?P<what>.+?)】事件中，连续(?:投硬币|参与)不小于(?P<need>\d+)次", peak=True,
        settled=lambda run, what: max(_tries(run, what).values(), default=0),
    ),
    UnlockCondition(
        id="event_tosses", pattern=r"累计在事件【(?P<what>.+?)】中投硬币不小于(?P<need>\d+)次",
        settled=lambda run, what: _tries(run, what).total(),
    ),
    UnlockCondition(
        id="resource_gained", pattern=r"累计获得(?P<need>\d+)(?P<what>.+)", settled=_resource_gained,
    ),
    # Only the theme can count these, once it has the content.
    UnlockCondition(id="node_upgrades", pattern=r"在“.+?”中固化【(?P<what>.+?)】节点(?P<need>\d+)次"),
)
UNLOCK_CONDITIONS: Registry[UnlockCondition] = Registry("rlv2-unlock-conditions", lambda: CONDITIONS)


def parse(desc):
    """(condition id, what, need) of a condition text, None when no entry reads it."""
    text = re.sub(r"^(?:【内容拓展\s*·\s*.】后，)?(?:在多局游戏中)?", "", desc.replace("\n", ""))
    for entry in UNLOCK_CONDITIONS:
        if entry.pattern and (found := re.fullmatch(entry.pattern, text)):
            groups = found.groupdict()
            return entry.id, groups.get("what") or "", int(groups.get("need") or 1)
    return None


@cache
def _theme_conditions(theme_id):
    """{locked relic id: (condition id, what, need) or None} of a theme which registers unlocks."""
    detail = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]
    hidden = theme_of(theme_id).relic_unlocks.hidden
    return {
        item_id: hidden.get(item_id) or parse(item["unlockCondDesc"])
        for item_id, item in detail["items"]
        if item["type"] in ("RELIC", "TOTEM", "FRAGMENT") and item["unlockCondDesc"] not in ("", None)
    }


def unread_conditions(theme_id):
    """Locked relics and 密文板 whose condition no entry and no row reads; they never open."""
    if theme_of(theme_id).relic_unlocks is None:
        return []
    return [item_id for item_id, condition in _theme_conditions(theme_id).items() if condition is None]


def _key(condition_id, what):
    return f"{condition_id}:{what}" if what else condition_id


def _add(counts, condition_id, what, amount):
    if type(amount) is not int or amount <= 0:
        return
    key = _key(condition_id, what)
    held = counts.get(key, 0)
    counts[key] = max(held, amount) if UNLOCK_CONDITIONS.get(condition_id).peak else held + amount


def _wanted(theme_id):
    """Every (condition id, what) a locked item of the theme asks for, in a fixed order."""
    return sorted({condition[:2] for condition in _theme_conditions(theme_id).values() if condition})


def unlock_progress(player_data, theme_id, detail):
    """{locked id: (reached, needed) of its condition, None when nothing reads the condition}."""
    rules = theme_of(theme_id).relic_unlocks
    outer = player_data["rlv2"]["outer"]
    account = Account(theme_id, detail, outer[theme_id] if theme_id in outer else {}, rules)
    counters = player_data.extra_save.save_obj.get(RELIC_UNLOCK_COUNTERS, {}).get(theme_id, {})
    reached = {}
    for item_id, condition in _theme_conditions(theme_id).items():
        if condition is None:
            reached[item_id] = None
            continue
        condition_id, what, need = condition
        have = counters.get(_key(condition_id, what), 0)
        if (proven := UNLOCK_CONDITIONS.get(condition_id).proven) is not None:
            have = max(have, proven(account, what))
        reached[item_id] = have, need
    return reached


def unlocked_relics(player_data, theme_id, detail):
    """Ids which the account has opened so far."""
    return sorted(
        item_id for item_id, row in unlock_progress(player_data, theme_id, detail).items() if row and row[0] >= row[1]
    )


def refresh_relic_page(player_data, theme_id, detail):
    """Login and settlement: show in the archive which relics are still locked and how far their conditions are."""
    rules = theme_of(theme_id).relic_unlocks
    if rules is None:
        # Nothing counts for the conditions of such a theme.
        locked = {item_id: None for item_id, item in detail["items"] if item["unlockCondDesc"] not in ("", None)}
        return mark_missing(detail, player_data["rlv2"]["outer"][theme_id], locked)
    rows = unlock_progress(player_data, theme_id, detail)
    locked = {
        item_id: None if row is None or item_id in rules.hidden else [*row]
        for item_id, row in rows.items() if row is None or row[0] < row[1]
    }
    mark_missing(detail, player_data["rlv2"]["outer"][theme_id], locked)


def run_opened(player_data, theme_id, detail, brief, progress):
    """Ids an ordinary run has unlocked: open now and not at its start."""
    if UNLOCKED_RELICS not in progress or brief["mode"] != "NORMAL" or brief["predefined"]:
        return []
    return sorted(set(unlocked_relics(player_data, theme_id, detail)) - set(progress[UNLOCKED_RELICS]))


def complete_unlock_counters(player_data, theme_id):
    """Raise the account's counters to what every locked item of the theme asks for."""
    if theme_of(theme_id).relic_unlocks is None:
        return
    counters = player_data.extra_save.save_obj.setdefault(RELIC_UNLOCK_COUNTERS, {}).setdefault(theme_id, {})
    for condition_id, what, need in filter(None, _theme_conditions(theme_id).values()):
        key = _key(condition_id, what)
        counters[key] = max(counters.get(key, 0), need)


def bind_run_relics(player_data):
    """Serve the relic pools of this request with the ids open in the run of this account."""
    _PLAYER.set(player_data)


def run_unlocked():
    """Locked ids which the run of this request may draw."""
    from .game import RUN_PROGRESS

    player_data = _PLAYER.get()
    if player_data is None or not player_data.is_opening:
        return frozenset()
    progress = player_data.extra_save.save_obj.get(RUN_PROGRESS)
    if not progress:
        return frozenset()
    return frozenset(progress.get(UNLOCKED_RELICS, ())).union(progress.get(EXTRA_RELICS, ()))


def run_started(player_data, theme_id, detail, progress, game):
    """A new run by the rules of its season keeps the locked ids which are open to it: every one in an investigation."""
    if theme_of(theme_id).relic_unlocks is not None and season_rules(game):
        progress[UNLOCKED_RELICS] = (
            sorted(_theme_conditions(theme_id)) if game["mode"] == "CHALLENGE"
            else unlocked_relics(player_data, theme_id, detail)
        )


def _tally(progress):
    return progress.setdefault(RELIC_UNLOCK_TALLY, {"counts": {}, "deploys": 0, "lifeLost": 0})


def _snapshot(current):
    """A copy to read from: walking the saved run itself would put empty rows into the reply."""
    return ConstJson(current.copy())


def _read_battle(player_data, payload, theme_id, detail, current, stage_id, *, won, remaining_hp, squad):
    """What an accepted report says, before the life of the run changes."""
    before = current["player"]["property"]["hp"]["current"]
    lost = None if remaining_hp is None else max(0, before - remaining_hp)
    return Battle(
        theme_of(theme_id).relic_unlocks, stage_id, detail["stages"][stage_id], won, lost, remaining_hp,
        tuple(squad), _snapshot(current), report_stats(player_data, payload, stage_id, won),
    )


def _amounts(theme_id, moment, view):
    """(condition id, what, amount) which the conditions of the theme read at this moment."""
    for condition_id, what in _wanted(theme_id):
        if (read := getattr(UNLOCK_CONDITIONS.get(condition_id), moment)) is not None:
            yield condition_id, what, read(view, what)


def _add_all(counts, amounts):
    for condition_id, what, amount in amounts:
        _add(counts, condition_id, what, amount)


def battle_reported(
    player_data, payload, theme_id, detail, current, progress, stage_id, *, won, remaining_hp, squad,
):
    """An accepted battle report of a run, before its life changes."""
    if theme_of(theme_id).relic_unlocks is None:
        return
    battle = _read_battle(
        player_data, payload, theme_id, detail, current, stage_id,
        won=won, remaining_hp=remaining_hp, squad=squad,
    )
    tally = _tally(progress)
    tally["deploys"] += deployments(payload, battle.stats)
    tally["lifeLost"] += battle.lost or 0
    _add_all(tally["counts"], _amounts(theme_id, "battle", battle))


def floor_left(player_data, theme_id, current, floor):
    """The run went on from this floor to the next one."""
    from .game import RUN_PROGRESS

    if theme_of(theme_id).relic_unlocks is not None:
        counts = _tally(player_data.extra_save.save_obj[RUN_PROGRESS])["counts"]
        _add_all(counts, _amounts(theme_id, "floor_left", FloorLeft(floor, _snapshot(current))))


def run_settled(player_data, theme_id, detail, brief, record, current, progress, *, started):
    """Add a started ordinary run to the account's counters; progress is its run record."""
    if (
        theme_of(theme_id).relic_unlocks is None or brief["mode"] != "NORMAL" or brief["predefined"]
        or not started
    ):
        return
    tally = progress.get(RELIC_UNLOCK_TALLY, {})
    run = Run(detail, brief, record, current, progress.get("facts", []), tally, relics_gained(detail, progress))
    extra = player_data.extra_save.save_obj
    counters = extra.setdefault(RELIC_UNLOCK_COUNTERS, {}).setdefault(theme_id, {})
    counted = tally.get("counts", {})
    _add_all(counters, (
        (condition_id, what, counted.get(_key(condition_id, what), 0)) for condition_id, what in _wanted(theme_id)
    ))
    _add_all(counters, _amounts(theme_id, "settled", run))
