from collections import Counter
from math import isfinite
import re

from ..const.filepath import STAGE_TABLE
from .const_json_loader import const_json_loader
from .opening_equipment import opening_battle_stats
from .opening_mission import grant_mission_reward
from .stock_base import log_off


STATE_KEY = "opening_special_story"
PLAYED, PASSED = 1, 2
# 〔本地近似·偏宽：通关即给〕 AMa-10's firewall holes are in no battle upload (NS-K3); the first PASS grants it, even with a side standing.
AMA10_FIRST_PASS_GRANT = True
AMA10_ITEM = "main17_spitem_1"
_ID_LIST = re.compile(r"[,;]")
_ENEMY_COUNTERS = {0: "HP_ZERO", 1: "FALLDOWN", 2: "REACH_EXIT", 3: "ENCOUNTER", 4: "DEADLIKE_REACH_EXIT"}
_CHAR_COUNTERS = {0: "SPAWN", 1: "DEAD", 2: "WITHDRAW"}
_EXITS = ("REACH_EXIT", "DEADLIKE_REACH_EXIT")
# 16-17's level data predefines 7 阻道岩壁 (trap_272_nomstn).
_WALL_COUNT = 7


class _Battle:
    def __init__(self, player_data, attempt, summary):
        self.player_data = player_data
        self.attempt = attempt
        self.summary = summary
        self._stats = None
        self._enemies = self._chars = None

    @property
    def stats(self):
        if self._stats is None:
            self._stats = opening_battle_stats(self.summary)
        return self._stats

    @property
    def enemies(self):
        if self._enemies is None:
            self._enemies = _counters(self.stats.get("enemyStats"), "enemyId", _ENEMY_COUNTERS)
        return self._enemies

    @property
    def chars(self):
        if self._chars is None:
            self._chars = _counters(self.stats.get("charStats"), "charId", _CHAR_COUNTERS)
        return self._chars

    def extra(self):
        info = self.stats.get("extraBattleInfo")
        return info if isinstance(info, dict) else {}


def _counters(rows, id_field, names):
    totals = Counter()
    if not isinstance(rows, list):
        return totals
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
            continue
        key, value = row["Key"], row.get("Value")
        counter, unit = key.get("counterType"), key.get(id_field)
        if type(value) is not int or value <= 0 or not isinstance(unit, str):
            continue
        if type(counter) is int:
            counter = names.get(counter)
        if isinstance(counter, str):
            totals[(unit, counter)] += value
    return totals


def _exits(battle, enemy_id):
    return sum(battle.enemies[(enemy_id, name)] for name in _EXITS)


def _positive_number(value):
    return type(value) in (int, float) and value > 0


def _hp_ratios(battle, enemy_id):
    for key, value in battle.extra().items():
        parts = key.split(",") if isinstance(key, str) else ()
        if len(parts) != 4 or parts[:3] != ["ATTRIBUTE", enemy_id, "HP_RATIO"] or not _positive_number(value):
            continue
        try:
            ratio = float(parts[3])
        except ValueError:
            continue
        if isfinite(ratio) and ratio >= 0:
            yield ratio


def _squad_has_char(battle, char_id):
    squad = battle.attempt.get("moduleSquad")
    if not isinstance(squad, dict):
        return False
    owned = battle.player_data["troop"]["chars"]
    return any(instance in owned and owned[instance]["charId"] == char_id for instance in squad)


# Each rule takes the template's parameters after the stage list and returns a predicate over _Battle, or None for a
# malformed row. Rules: re/special-story.md § Q1 + Q2 and native-checks-2.md § 6.
def _enemy_alive(rest):
    if len(rest) != 1:
        return None
    enemy_id = rest[0]
    return lambda battle: (
        _exits(battle, enemy_id) > 0
        and battle.enemies[(enemy_id, "HP_ZERO")] + battle.enemies[(enemy_id, "FALLDOWN")] == 0
    )


def _char_alive(rest):
    if not rest:
        return None
    # No charStats list means no evidence that the units survived.
    return lambda battle: isinstance(battle.stats.get("charStats"), list) and not any(
        battle.chars[(unit, "DEAD")] + battle.chars[(unit, "WITHDRAW")] for unit in rest
    )


def _enemy_hp(rest):
    if len(rest) != 2:
        return None
    enemy_id = rest[0]
    try:
        minimum = float(rest[1])
    except ValueError:
        return None
    if not isfinite(minimum):
        return None
    return lambda battle: _exits(battle, enemy_id) > 0 and any(
        ratio >= minimum for ratio in _hp_ratios(battle, enemy_id)
    )


def _template(rest):
    if len(rest) != 1:
        return None
    form = rest[0]
    return lambda battle: isinstance(battle.attempt.get("moduleSquad"), dict) and form in battle.attempt["moduleSquad"].values()


def _squad_char(rest):
    if len(rest) != 1:
        return None
    return lambda battle: _squad_has_char(battle, rest[0])


_PASS_RULES = {
    "PassStageWithEnemyAlive": _enemy_alive,
    "PassStageWithCharAlive": _char_alive,
    "PassStageWithEnemyHp": _enemy_hp,
    "PassStageWithTemplate": _template,
    "PassStageWithChar": _squad_char,
}


def _id_list(text):
    return tuple(item for item in _ID_LIST.split(text) if item)


def _parse(row):
    """(kind, payload) of one extraCondition row, or (None, reason) when this code cannot judge it."""
    template, params = row["template"], row["unlockParam"]
    if not isinstance(params, list) or not all(isinstance(item, str) for item in params):
        return None, "malformed unlockParam"
    if template == "ReadStorySome":
        if len(params) == 2 and params[1].isdecimal() and _id_list(params[0]):
            return "read", (_id_list(params[0]), int(params[1]))
        return None, "malformed ReadStorySome parameters"
    if template in _PASS_RULES:
        if len(params) >= 3 and params[0] in ("2", "3") and _id_list(params[1]) and all(params[2:]):
            rule = _PASS_RULES[template](params[2:])
            if rule is not None:
                return "pass", (int(params[0]), _id_list(params[1]), rule)
        return None, f"malformed {template} parameters"
    return None, f"unknown template {template}"


def _special_stages():
    for stage_id, config in const_json_loader[STAGE_TABLE]["stages"]:
        if config["stageType"] == "SPECIAL_STORY":
            yield stage_id, config


def _rows(config):
    rows = config["extraCondition"]
    return [] if rows is None else rows.copy()


def _flags(player_data):
    state = player_data.extra_save.save_obj.get(STATE_KEY)
    flags = state.get("flags") if isinstance(state, dict) else None
    return flags if isinstance(flags, dict) else {}


def _set_flag(player_data, stage_id, index):
    state = player_data.extra_save.save_obj.setdefault(STATE_KEY, {})
    state.setdefault("flags", {}).setdefault(stage_id, {})[str(index)] = True


def _read_count(player_data, stage_ids):
    stages = player_data["dungeon"]["stages"]
    return sum(1 for stage_id in stage_ids if stage_id in stages and stages[stage_id]["state"] >= PLAYED)


def special_story_stage_allowed(player_data, stage_id: str) -> bool:
    configs = const_json_loader[STAGE_TABLE]["stages"]
    if stage_id not in configs or configs[stage_id]["stageType"] != "SPECIAL_STORY":
        return True
    held = _flags(player_data).get(stage_id, {})
    for row in _rows(configs[stage_id]):
        kind, payload = _parse(row)
        if kind == "read":
            stage_ids, needed = payload
            if _read_count(player_data, stage_ids) < needed:
                return False
        elif kind == "pass":
            if held.get(str(row["index"])) is not True:
                return False
        else:
            # 〔本地近似〕 a condition this code cannot judge counts as met; it is reported once.
            log_off(f"special_story:{stage_id}/{row['index']}", payload)
    return True


def _evaluate_flags(player_data, attempt, summary):
    """Sets the PassStageWith* flags this finish meets; True when one is new."""
    battle = _Battle(player_data, attempt, summary)
    stage_id = attempt["stageId"].removesuffix("#s")
    state = attempt["completeState"]
    changed = False
    held = _flags(player_data)
    for eg_id, config in _special_stages():
        for row in _rows(config):
            kind, payload = _parse(row)
            if kind != "pass" or held.get(eg_id, {}).get(str(row["index"])) is True:
                continue
            minimum, stage_ids, rule = payload
            if stage_id in stage_ids and state >= minimum and rule(battle):
                _set_flag(player_data, eg_id, row["index"])
                changed = True
    return changed


def _miners_evacuated(battle):
    # 〔本地近似〕 sampled (NS-K1): finish-1033 has the exit rows and the key, finish-2611 has neither.
    reached = battle.extra().get("SIMPLE,enemy_3010_mcreep,reach_exit")
    return _exits(battle, "enemy_3010_mcreep") > 0 or _positive_number(reached)


def _walls_demolished(battle):
    return battle.chars[("trap_272_nomstn", "DEAD")] >= _WALL_COUNT


def _first_pass_grant(battle):
    return AMA10_FIRST_PASS_GRANT


# CONDITION_DROP key items with a battle source (官方公告, W11, W12, W14; rules from NS-K1, NS-K2 and the 〔本地近似〕 above).
_KEY_ITEM_RULES = {
    "main16_spitem_1": _miners_evacuated,
    "main16_spitem_2": _walls_demolished,
    AMA10_ITEM: _first_pass_grant,
}


def _condition_drop_items(stage_id):
    configs = const_json_loader[STAGE_TABLE]["stages"]
    if stage_id not in configs or not configs[stage_id]["stageDropInfo"]:
        return []
    rows = configs[stage_id]["stageDropInfo"]["displayDetailRewards"]
    return [
        row["id"] for _, row in rows or ()
        if row["dropType"] == "CONDITION_DROP" and row["type"] == "PLOT_ITEM" and row["id"] in _KEY_ITEM_RULES
    ]


def _grant_key_item(player_data, item_id, rewards, timestamp):
    """Grants a key item once ever; True when it was granted now."""
    state = player_data.extra_save.save_obj.setdefault(STATE_KEY, {})
    granted = state.setdefault("items", {})
    inventory = player_data["inventory"]
    if item_id in granted or (item_id in inventory and inventory[item_id] > 0):
        return False
    items = []
    grant_mission_reward(player_data, {"type": "PLOT_ITEM", "id": item_id, "count": 1}, items)
    granted[item_id] = timestamp
    if rewards is not None:
        rewards.extend(items)
    return True


def _grant_battle_key_items(player_data, attempt, summary, response, timestamp):
    battle = _Battle(player_data, attempt, summary)
    for item_id in _condition_drop_items(attempt["stageId"]):
        if _KEY_ITEM_RULES[item_id](battle):
            _grant_key_item(player_data, item_id, response.setdefault("rewards", []), timestamp)


def record_special_story_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    state = attempt.get("completeState")
    if attempt.get("practice") or type(state) is not int or state < PASSED:
        return
    if _evaluate_flags(player_data, attempt, summary):
        from .opening_quest import unlock_opening_stages

        unlocked = response.setdefault("unlockStages", [])
        unlocked.extend(
            stage_id for stage_id in unlock_opening_stages(player_data, advance_main_progress=False)
            if stage_id not in unlocked
        )
    _grant_battle_key_items(player_data, attempt, summary, response, timestamp)


def record_special_story_story(player_data, stage_id: str, response: dict) -> None:
    configs = const_json_loader[STAGE_TABLE]["stages"]
    read_ids = set()
    for _, config in _special_stages():
        for row in _rows(config):
            kind, payload = _parse(row)
            if kind == "read":
                read_ids.update(payload[0])
    if stage_id not in read_ids:
        return
    from .opening_quest import unlock_opening_stages

    unlocked = response.setdefault("unlockStages", [])
    unlocked.extend(
        opened for opened in unlock_opening_stages(player_data, advance_main_progress=False)
        if opened not in unlocked and configs[opened]["stageType"] == "SPECIAL_STORY"
    )


def repair_special_story(player_data, timestamp: int) -> bool:
    if not AMA10_FIRST_PASS_GRANT:
        log_off(f"special_story:{AMA10_ITEM}", "the firewall holes are in no battle upload; the item is unobtainable")
        return False
    granted = player_data.extra_save.save_obj.get(STATE_KEY, {}).get("items", {})
    inventory = player_data["inventory"]
    if AMA10_ITEM in granted or (AMA10_ITEM in inventory and inventory[AMA10_ITEM] > 0):
        return False
    from .opening_quest import has_cleared_opening_stage

    changed = False
    for stage_id, _ in const_json_loader[STAGE_TABLE]["stages"]:
        if AMA10_ITEM in _condition_drop_items(stage_id) and has_cleared_opening_stage(player_data, stage_id, PASSED):
            changed |= _grant_key_item(player_data, AMA10_ITEM, None, timestamp)
    return changed
