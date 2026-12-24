"""Season mission templates of 保全派驻 (climb_tower_table missionData), one entry per template."""
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

from ..const.filepath import CHARACTER_TABLE, CLIMB_TOWER_TABLE
from ..registry import Entry, Registry
from ..util.const_json_loader import const_json_loader
from ..resource.stock_base import unsupported_rows


@dataclass(frozen=True, kw_only=True)
class TowerMission(Entry):
    # progress that completes a mission of this template: (rule) -> int
    target: Callable
    # a won layer, a delegation or a settlement of the running season: (rule, source, battle) -> counts once per run
    matches: Callable | None = None
    # an operator is recruited in a run of the running season: (rule, profession) -> counts
    recruited: Callable | None = None


def _once(rule):
    return 1


def _with_card(rule, source, battle):
    return source == "battle" and battle["god_card_id"] == rule["param"][1]


def _squad_count(squad_char_ids, matches):
    characters = const_json_loader[CHARACTER_TABLE]
    return sum(1 for char_id in squad_char_ids if char_id in characters and matches(characters[char_id]))


def _settle_pass(rule, source, battle):
    return (
        source in ("settlement", "sweep") and battle["full_clear"]
        and rule["bindTowerId"] == battle["tower_id"]
    )


def _settle_layer(rule, source, battle):
    param = rule["param"]
    return (
        source != "settlement" and battle["difficulty"] in param[1].split(",")
        and battle["previously_cleared"] < int(param[2]) <= battle["cleared_layers"]
    )


def _card_pass_layer(rule, source, battle):
    return (
        _with_card(rule, source, battle)
        and battle["previously_cleared"] < int(rule["param"][2]) <= battle["cleared_layers"]
    )


def _card_challenge(rule, source, battle):
    return _with_card(rule, source, battle) and battle["full_crossing"] and battle["tower_id"] == rule["param"][2]


def _card_squad(rule, source, battle):
    param = rule["param"]
    return _with_card(rule, source, battle) and battle["full_crossing"] and _squad_count(
        battle["squad_char_ids"], lambda row: param[3] in (row["nationId"], row["groupId"], row["teamId"]),
    ) >= int(param[2])


def _card_squad_profession(rule, source, battle):
    if not _with_card(rule, source, battle) or not battle["full_crossing"]:
        return False
    professions = rule["param"][3].split("^")
    return _squad_count(
        battle["squad_char_ids"], lambda row: row["profession"] in professions
    ) >= int(rule["param"][2])


ENTRIES = (
    TowerMission(id="TowerSettlePass", target=_once, matches=_settle_pass),
    TowerMission(id="TowerSettleLayer", target=lambda rule: int(rule["param"][3]), matches=_settle_layer),
    TowerMission(
        id="TowerRecruit", target=lambda rule: int(rule["param"][1]),
        recruited=lambda rule, profession: rule["param"][2] == profession,
    ),
    TowerMission(id="TowerCardPassLayer", target=_once, matches=_card_pass_layer),
    TowerMission(id="TowerCardChallenge", target=_once, matches=_card_challenge),
    TowerMission(id="TowerCardSquad", target=_once, matches=_card_squad),
    TowerMission(id="TowerCardSquadWithProfession", target=_once, matches=_card_squad_profession),
)


TOWER_MISSIONS = Registry("tower-missions", lambda: ENTRIES)


def tower_mission_target(mission):
    entry = TOWER_MISSIONS.get(mission["template"])
    return 1 if entry is None else entry.target(mission)


def tower_mission_template_items():
    """Overview rows for season mission templates of 保全派驻 nothing counts."""
    missing = defaultdict(list)
    for mission_id, rule in const_json_loader[CLIMB_TOWER_TABLE]["missionData"]:
        if TOWER_MISSIONS.get(rule["template"]) is None:
            missing[rule["template"]].append(mission_id)
    return unsupported_rows(
        "tower-mission-template", missing, "{count} 个保全派驻任务用模板 {key}（如 {first}），本地不会计数。"
    )
