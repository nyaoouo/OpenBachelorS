"""The record of a roguelike theme, of its official modules and of its monthly content."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...registry import Entry

if TYPE_CHECKING:
    from fastapi import APIRouter

    from ...util.const_json_loader import ConstJson

    from .endbook import WonBattle
    from .run import Rlv2BasicManager


@dataclass(frozen=True, kw_only=True)
class Investigation:
    """Preset values that the investigation table does not provide."""

    starting_relics: tuple[str, ...]
    # one of these joins the starting relics
    random_relics: tuple[str, ...] = ()
    # these join as elite operators; no recruit group is offered
    operators: tuple[str, ...] = ()
    # This many of these investigations unlock this preset. None means no registered prerequisite.
    prerequisites: tuple[str, ...] | None = None
    prerequisite_count: int = 1
    # floors from the theme's apply_investigation_floor, no rules of the ordinary map
    own_map: bool = False
    # percent of attack and life the enemies gain per region, instead of the difficulty's bossValue
    enemy_grade: int = 0
    # hope which every promotion costs on top
    promotion_hope: int = 0
    # {"key", "blackboard"} rows added to every battle
    battle_buffs: tuple[dict, ...] = ()
    # Scene id -> ordered choice ids and their reward counts.
    scenes: Mapping[str, Mapping[str, int]] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class ThemeModule(Entry):
    """One official module of a theme; its id is the type in modules.<theme>.moduleTypes."""

    # why it is not built, in Chinese, shown in the overview; None = built
    missing: str | None = None


@dataclass(frozen=True, kw_only=True)
class BattlePay:
    """What a theme's battle pay needs beside its numbers, which are rows of data."""

    # experience talents multiply one by one, not as a sum
    compound_talents: bool = True
    # bosses absent from the floor table which stand outside floor III
    boss_floors: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class Monthly:
    """What the tables do not say about a theme's month squads and month tasks."""

    # first relic of each month squad, without "<theme>_relic_", in the order of the squads
    squad_relics: tuple[str, ...] = ()
    # squad id -> the classes of each of its first tickets, where they are not the ordinary two pools
    ticket_pools: Mapping[str, tuple[tuple[str, ...], ...]] = field(default_factory=dict)
    # task template -> (row) -> can it be played here, on any run
    tasks: Mapping[str, Callable[[dict], bool]] = field(default_factory=dict)
    # task template -> (row) -> can it be played here, once route_tasks_open
    route_tasks: Mapping[str, Callable[[dict], bool]] = field(default_factory=dict)
    # before tasks are drawn: (detail, progress) -> are the route_tasks in play
    route_tasks_open: Callable[[dict, dict], bool] | None = None
    # drawing a supported row: (row, progress, route_tasks) -> may it be offered now
    task_open: Callable[[dict, dict, bool], bool] | None = None
    # a run starts: (task_id, game, progress, run_progress) -> does this run count for that task
    task_counted: Callable[[str, dict, dict, dict], bool] | None = None
    # a run starts: (player_data, board) -> more to keep beside its captured tasks
    task_started: Callable[[object, dict], dict] | None = None
    # settlement: (row, facts, detail) -> the theme's own count, None = the common rule
    task_count: Callable[[dict, list, dict], int | None] | None = None


@dataclass(frozen=True, kw_only=True)
class CourseParts:
    """What a theme adds to the course of a run on the ending page (course.py)."""

    # facts of the way into a floor which its first node shows, besides gains and recruits
    arrival: tuple[str, ...] = ()
    # a row of a node is built: (run, row, facts of the node) -> fills the fields of the theme
    node: Callable[[object, dict, list], None] | None = None
    # a row of a floor is built: (run, row, floor, all facts of the floor) -> fills the fields of the theme
    zone: Callable[[object, dict, object, list], None] | None = None
    # a floor is left, and again at the settlement: (plain copy of current) -> values shown for the end of a floor
    zone_values: Callable[[dict], dict] | None = None
    # the page of the theme reads fields of its own: (detail string content, plain copy of current, progress)
    page: Callable[[dict, dict, dict], None] | None = None


@dataclass(frozen=True, kw_only=True)
class ArchivePage:
    """What a settled run adds to one page of the archive (图鉴) of its theme."""

    # the page in archiveComp
    page: str
    # settlement: (plain copy of current, run progress) -> the ids the run met
    met: Callable[[dict, dict], Iterable[str]]
    # settlement: (detail) -> the ids which the page shows; None = the keys of its first table
    listed: Callable[[dict], Iterable[str]] | None = None
    # settlement: (id) -> keys under the progress of the theme where it is saved; None = ("collect", page)
    place: Callable[[str], tuple[str, ...]] | None = None
    # tables of a divided page, which the client needs even while they are empty
    parts: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class EndbookChapter:
    """How a run opens a chapter of 结局档案 whose text asks for more than clears of its ending."""

    # the battle of the ending was won: (its WonBattle) -> was it won in the way of the text
    battle: Callable[[WonBattle], bool] | None = None
    # settlement of the ending: (plain copy of current, run progress) -> did the run go the way of the text
    run: Callable[[dict, dict], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class IncidentExchange:
    """A hosted exchange which offers one trade from each group."""

    # option id prefix before the trade number
    choice_prefix: str
    # (costs, rewards) in trade number order
    trades: tuple[tuple[tuple[tuple[str, int], ...], tuple[tuple[str, int], ...]], ...]
    # trade numbers offered together for one draw
    groups: tuple[tuple[int, ...], ...]
    # the option displayed alongside every offer
    exit_choice: str


@dataclass(frozen=True, kw_only=True)
class Sacrifice:
    """The events and placement rules for a theme's sacrifices."""

    # enter scene id -> event, in offer order
    events: Mapping[str, dict] = field(default_factory=dict)
    # minimum collapse level for offers with a collapse gate
    collapse_gate: int | None = None


@dataclass(frozen=True, kw_only=True)
class WishDice:
    """The dice result group and reroll talent for a wish that needs a roll."""

    group: str
    reroll_talent: str


@dataclass(frozen=True, kw_only=True)
class Wish:
    """The scenes and options of an ordinary wish, or a bespoke handler."""

    enter: str | None = None
    result: str | None = None
    options: tuple[str, ...] = ()
    # this option omits NORMAL relics from its draw
    rare_option: str | None = None
    # option id -> minimum exclusive vision value or set of alternative held relic ids
    vision_gates: Mapping[str, int] = field(default_factory=dict)
    relic_gates: Mapping[str, frozenset[str]] = field(default_factory=dict)
    # None grants a picked relic immediately
    dice: WishDice | None = None
    # bespoke content called at the ordinary wish host's scene and choice moments
    handler: object | None = None


@dataclass(frozen=True, kw_only=True)
class NodeData:
    """A theme's hosted node definitions."""

    # when placing or resolving an incident: enter scene id -> event row
    incidents: Mapping[str, dict] = field(default_factory=dict)
    # when entering an incident that rolls a subset of trades
    incident_exchange: IncidentExchange | None = None
    # Ordered first picks and optional reuse rules when a safe corner is placed or entered.
    rest: dict | None = None
    # Scenes, choices and reward rules when a scout node is placed, entered or pays a return.
    expedition: dict | None = None
    # when placing or resolving a sacrifice
    sacrifice: Sacrifice = field(default_factory=Sacrifice)
    # when placing or resolving a wish
    wish: Wish = field(default_factory=Wish)


@dataclass(frozen=True, kw_only=True)
class SceneChoices:
    """Choice rows the stage tables do not associate with their scenes."""

    choices: Mapping[str, tuple[str, ...]]
    rewards: Mapping[str, int] = field(default_factory=dict)
    hope_costs: Mapping[str, tuple[str, int]] = field(default_factory=dict)
    lamp_thresholds: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class InitSupport:
    """The 行动奖励 of a theme."""

    scene: str
    # incident_events.option rows in the order of the table; the hidden ones only show when something adds them
    options: tuple[tuple, ...]


@dataclass(frozen=True, kw_only=True)
class RelicUnlocks:
    """What the relic unlock condition texts of a theme do not say."""

    # relic id -> (condition id, what, need), for a text which hides its condition
    hidden: Mapping[str, tuple[str, str, int]] = field(default_factory=dict)
    # leader named by a text -> the stages it leads
    bosses: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # enemy name or tag of a text -> enemy ids; a name without a row is looked up in the handbook
    enemies: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class ScoreRules:
    """The settlement points of a theme which does not score like the later ones."""

    # by the floors a run passed, from none on
    floors: tuple[int, ...]
    step: int
    battle: int
    elite: int
    boss: int
    recruit: int
    relic: int


@dataclass(frozen=True, kw_only=True)
class RetainedTopic:
    """An event of the past put back as a theme: what the official tables and packs no longer hold."""

    # file of its rows in the topic table: {section: {theme id: row}}
    rows: str
    # publication setting which puts it into the client; off, nothing of it is downloaded
    setting: str
    # its archived bundles, an id of data/side_story_resources/catalog.json
    package: str
    # address prefix -> prefix of the addresses it stands for, such as the pages of the theme whose look it borrows
    aliases: Mapping[str, str] = field(default_factory=dict)
    # picture hub -> further keys and the addresses they show, for a hub which the client asks by item id
    hub_keys: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    # music the client asks for by theme -> the entry of its sound table which plays it
    music: Mapping[str, str] = field(default_factory=dict)
    # hub of the item pictures, listed by icon id: some pages ask it by item id, so every item gets that key too
    item_hub: str | None = None


@dataclass(frozen=True, kw_only=True)
class Theme(Entry):
    """What one theme adds to the mode; its id is the theme id of roguelike_topic_table."""

    # the run class of a game of this theme, made for one request: (player_data, theme_id, request_json, response)
    manager: type[Rlv2BasicManager]
    # (topic table) -> (supported rows of this theme, omissions for the overview)
    run_catalog: Callable[[ConstJson], tuple[ConstJson, list[dict]]] | None = None
    # when tables are loaded and resources are built: the theme is an old event put back; None = an official theme
    retained: RetainedTopic | None = None
    # routes only this theme answers, mounted by bp_rlv2
    router: APIRouter | None = None
    # what the tables do not say about its month squads and month tasks
    monthly: Monthly = field(default_factory=Monthly)
    # before battle rewards and experience talents are evaluated: the theme's rules of them
    battle_pay: BattlePay = field(default_factory=BattlePay)
    # when placing and resolving the hosted nodes of this theme
    nodes: NodeData = field(default_factory=NodeData)
    # settlement: the theme's part of 查看数据回溯
    course: CourseParts = field(default_factory=CourseParts)
    # one entry per official module
    modules: tuple[ThemeModule, ...] = ()
    # while a regular story scene is shown: its order, gates, cost and reward rows
    scene_choices: SceneChoices | None = None

    # an ordinary run starts after one which passed enough floors; None = the theme has no such page
    init_support: InitSupport | None = None

    # node type name of the run class -> the number the map stores for it; a missing name reads -1
    node_types: Mapping[str, int] = field(default_factory=lambda: {
        "BATTLE": 1, "ELITE_BATTLE": 2, "BOSS_BATTLE": 4, "SHOP": 4096, "DUEL": 262144,
    })
    # before an investigation begins or its progress is evaluated: preset id -> the theme's rules
    investigations: Mapping[str, Investigation] = field(default_factory=dict)
    # boss id -> the ending it stands for, where no ending row names the boss icon
    boss_endings: Mapping[str, str] = field(default_factory=dict)
    # score of a run that passed the first floor only
    first_floor_score: int = 30
    # item types which bring points beside the relics and the parts_gained, for every gain
    scored_items: tuple[str, ...] = ("ACTIVE_TOOL",)
    # whether the relics count which the run had before its first floor
    start_relics_scored: bool = True
    # settlement: the points of the run; None = those of the later themes, with first_floor_score
    score_rules: ScoreRules | None = None
    # createGame of an opening account, before the new run is stored: (player_data, timestamp) -> why none may start
    start_refused: Callable[[object, int], str | None] | None = None
    # settlement: the pause before the next run counts from the end of this one, not from its start
    pause_from_end: bool = False
    # when a record is refreshed: every NORMAL grade up to this one is open from the start
    open_grade: int = 0
    # settlement: a run of 欢乐云游 counts nothing toward the squads
    easy_unlocks_nothing: bool = False
    # when checking a pickup effect: extra resources the theme can credit
    extra_pickup_items: tuple[str, ...] = ()
    # when building a graded relic pool: (run_progress) -> (unlocked ids, show route relics)
    relic_pool: Callable[[dict], tuple[frozenset[str], bool]] | None = None
    # a run starts, reports battles and settles: locked relics open by their texts; None = no unlocks recorded here
    relic_unlocks: RelicUnlocks | None = None
    # settlement: milestone points for each relic, 密文板 or 思绪 which an ordinary run unlocked
    unlock_points: int = 0
    # milestone points for one talent token, when the theme predates the shared rate
    talent_point_ratio: int | None = None
    # base hope per rarity for a recruit, when neither shared cost table applies
    recruit_costs: tuple[int, ...] = ()
    # an extra drop of a won battle names a pool: pool id -> (rng) -> item id
    drop_pools: Mapping[str, Callable] = field(default_factory=dict)
    # a relic whose pickup names a pool is gained, in a run with RelicGifts: pool id -> (run, rng) -> item id or None
    gift_pools: Mapping[str, Callable] = field(default_factory=dict)
    # NORMAL endings whose latest settlement time is kept; None = every ending
    timed_endings: tuple[str, ...] | None = ()
    # recruit and promotion hope use the later cost tables
    later_costs: bool = False
    # 随心所欲: suffix of its first ticket, with a temporary recruit of ★4 (sp) or ★5 (vip)
    random_set_ticket: str = "sp"
    # ((minimum equivalent grade, rarities, delta, condition), ...) of the difficulty ruleDesc
    hope_rules: tuple = ()
    # a recruit or promotion is quoted: (current, rarity, upgrade) -> hope which the floor adds
    floor_hope: Callable[[dict, str, bool], int] | None = None
    # while applying direct upgrades: bands whose recruit_cost entries grant these rules
    direct_recruit_cost_bands: tuple[str, ...] = ()
    # talent points come from the pass level and not from a score of their own
    talents_from_level: bool = False
    # talents also apply to a month squad run
    month_team_talents: bool = True
    # talents also apply to an investigation on the ordinary map
    investigation_talents: bool = True
    # the battle rows of the lowest difficulty also act in an investigation
    investigation_difficulty: bool = True
    # the bank counts withdrawals per shop, not per run
    bank_per_shop: bool = False
    # when building the bank status: (player_data) -> (has the bank appeared, has it broken down); None = yes and no
    bank_condition: Callable[..., tuple[bool, bool]] | None = None
    # when building the bank status: (current) -> (withdrawal limit, highest cost of one); None = the common ones
    bank_terms: Callable[[dict], tuple[int, int]] | None = None
    # when building the bank status for an open shop: (shop) -> whether its id closes the bank
    bank_closed: Callable[[dict], bool] | None = None
    # NORMAL grade from which a key edge costs one more item; None = never
    key_edge_grade: int | None = None
    # medals count a node on entering it, not on completing it
    counts_nodes_on_entry: bool = False
    # medal template the passed nodes count for
    node_medal: str = "Rlv2PassNode"
    # run fact kind -> medal template each such fact counts for
    medal_facts: Mapping[str, str] = field(default_factory=dict)
    # medal template -> (run) -> did the settled run earn one count
    run_medals: Mapping[str, Callable[[dict], bool]] = field(default_factory=dict)
    # templates of run_medals which a settled investigation (CHALLENGE) counts for as well
    investigation_medals: frozenset[str] = frozenset()

    # counting medal_facts: (fact) -> does this one count; None = every one
    medal_fact_met: Callable[[dict], bool] | None = None
    # settlement page: (current, progress, level, zone_index, ending) -> (level, zone id), None = the floor's zone
    end_zone: Callable[[dict, dict, int, int, str | None], tuple[int, str] | None] | None = None
    # settlement page: (progress) -> side floors left behind, each counting as one more floor
    side_floors_passed: Callable[[dict], int] | None = None
    # the most floors which these can bring the count to
    most_floors_passed: int = 6
    # 特勤培训 counts a settled run: "ROAMING" and "STRONGHOLD" -> the stages of these residents
    resident_stages: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # settlement and 特勤培训: (progress) -> the parts the run handed out
    parts_gained: Callable[[dict], int] | None = None
    # a run settles, won or lost, while it is still the current one: (player_data, brief, started)
    run_settled: Callable[[object, dict, bool], None] | None = None
    # settlement: counts of the record which the score takes otherwise: (record, progress) -> {record key: count}
    score_counts: Callable[[dict, dict], dict] | None = None
    # a NORMAL ending was settled, for a run that started with talents: (extra, progress, ending)
    ending_paid: Callable[[dict, dict, str], None] | None = None
    # a run settles: its pages of the archive beside relics and 战术道具
    archive: tuple[ArchivePage, ...] = ()
    # settlement page: list of the record -> (plain copy of current, run progress) -> what it shows
    ending_lists: Mapping[str, Callable[[dict, dict], list | dict]] = field(default_factory=dict)
    # chapter id of 结局档案 -> what its text asks for, where clears of endings are not enough
    endbook: Mapping[str, EndbookChapter] = field(default_factory=dict)
    # a floor is built, for a run with theme routes: (current, progress, floor, finale) -> route
    floor_route: Callable[[dict, dict, int, str | None], dict] | None = None
    # floors draw their stages: (stage_id, stage, stages) -> may this stage be drawn
    stage_rollable: Callable[[str, dict, dict], bool] | None = None
    # a finished ordinary run, before squad unlocks: (extra, detail, current, met) -> appends the conditions it met
    band_conditions_met: Callable[[dict, dict, dict, list], None] | None = None
    # login, before the month boards, whatever theme is being played: (player_data)
    refreshed: Callable[[object], None] | None = None
    # login, last repair of a saved run of this theme before a left battle is offered again: (manager)
    resume_run: Callable[[Rlv2BasicManager], None] | None = None
