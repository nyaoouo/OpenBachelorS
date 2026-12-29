"""SPECIAL_STORY 特殊剧情关: the unlock conditions and key items of those stages."""
from math import isfinite
import re

from ..const.filepath import STAGE_TABLE
from ..content.base import Content
from ..push_message import message, push
from .battle_facts import Battle, exits, positive_number
from ..util.const_json_loader import const_json_loader
from ..mission.missions import grant_mission_reward
from ..resource.stock_base import log_unsupported
from .base import PassRule


STATE_KEY = "opening_special_story"
PLAYED, PASSED = 1, 2
_ID_LIST = re.compile(r"[,;]")


def _hp_ratios(battle, enemy_id):
    for key, value in battle.extra().items():
        parts = key.split(",") if isinstance(key, str) else ()
        if len(parts) != 4 or parts[:3] != ["ATTRIBUTE", enemy_id, "HP_RATIO"] or not positive_number(value):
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


# Rules: re/special-story.md § Q1 + Q2 and native-checks-2.md § 6.
def _enemy_alive(rest):
    if len(rest) != 1:
        return None
    enemy_id = rest[0]
    return lambda battle: (
        exits(battle, enemy_id) > 0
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
    return lambda battle: exits(battle, enemy_id) > 0 and any(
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


ENTRIES = (
    PassRule(id="PassStageWithEnemyAlive", parse=_enemy_alive),
    PassRule(id="PassStageWithCharAlive", parse=_char_alive),
    PassRule(id="PassStageWithEnemyHp", parse=_enemy_hp),
    PassRule(id="PassStageWithTemplate", parse=_template),
    PassRule(id="PassStageWithChar", parse=_squad_char),
)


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
    from . import PASS_RULES

    entry = PASS_RULES.get(template)
    if entry is not None:
        if len(params) >= 3 and params[0] in ("2", "3") and _id_list(params[1]) and all(params[2:]):
            rule = entry.parse(params[2:])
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
            log_unsupported(f"special_story:{stage_id}/{row['index']}", f"解锁条件无法判断，按已满足处理（{payload}）。")
    return True


def _evaluate_flags(player_data, attempt, summary):
    """Sets the PassStageWith* flags this finish meets; True when one is new."""
    battle = Battle(player_data, attempt, summary)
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


def condition_drop_items(stage_id):
    """The CONDITION_DROP key items of a stage that have a battle source."""
    from . import KEY_ITEMS

    configs = const_json_loader[STAGE_TABLE]["stages"]
    if stage_id not in configs or not configs[stage_id]["stageDropInfo"]:
        return []
    rows = configs[stage_id]["stageDropInfo"]["displayDetailRewards"]
    return [
        row["id"] for _, row in rows or ()
        if row["dropType"] == "CONDITION_DROP" and row["type"] == "PLOT_ITEM" and KEY_ITEMS.get(row["id"]) is not None
    ]


def grant_key_item(player_data, item_id, rewards, timestamp):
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
    from . import KEY_ITEMS

    battle = Battle(player_data, attempt, summary)
    for item_id in condition_drop_items(attempt["stageId"]):
        if KEY_ITEMS.get(item_id).earned(battle):
            grant_key_item(player_data, item_id, response.setdefault("rewards", []), timestamp)


def show_story_cards(player_data, timestamp: int) -> None:
    """Shows the reward card of every opened fragment; one with a key item has its own overlay on the map instead."""
    from ..quest.stage import write_story_card

    dungeon = player_data["dungeon"]
    for stage_id, config in _special_stages():
        if stage_id not in dungeon["stages"] or not config["extraInfo"] or config["extraInfo"][0]["keyItemId"]:
            continue
        if stage_id not in dungeon["cowLevel"]:
            write_story_card(player_data, stage_id, timestamp, 0)


def graduate_special_story(player_data, timestamp: int) -> None:
    """Grants the key items of every passed stage and shows the cards of the opened fragments."""
    for stage_id, _ in const_json_loader[STAGE_TABLE]["stages"]:
        stages = player_data["dungeon"]["stages"]
        if stage_id in stages and stages[stage_id]["state"] >= PASSED:
            for item_id in condition_drop_items(stage_id):
                grant_key_item(player_data, item_id, None, timestamp)
    show_story_cards(player_data, timestamp)


def _show_unlocks(player_data, response, timestamp):
    show_story_cards(player_data, timestamp)
    stages = const_json_loader[STAGE_TABLE]["stages"]
    opened = [key for key in response["unlockStages"] if stages[key]["stageType"] == "SPECIAL_STORY"]
    if opened:
        push(response, message("specialStageUnlock", {"unlockList": opened}))


def record_special_story_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    state = attempt.get("completeState")
    if attempt.get("practice") or type(state) is not int or state < PASSED:
        return
    if _evaluate_flags(player_data, attempt, summary):
        from ..quest.stage import unlock_opening_stages

        unlocked = response.setdefault("unlockStages", [])
        unlocked.extend(
            stage_id for stage_id in unlock_opening_stages(player_data, advance_main_progress=False)
            if stage_id not in unlocked
        )
    _grant_battle_key_items(player_data, attempt, summary, response, timestamp)
    _show_unlocks(player_data, response, timestamp)


def record_special_story_story(player_data, stage_id: str, response: dict, timestamp: int) -> None:
    _open_stages_by_reading(player_data, stage_id, response)
    _show_unlocks(player_data, response, timestamp)


def _open_stages_by_reading(player_data, stage_id, response):
    configs = const_json_loader[STAGE_TABLE]["stages"]
    read_ids = set()
    for _, config in _special_stages():
        for row in _rows(config):
            kind, payload = _parse(row)
            if kind == "read":
                read_ids.update(payload[0])
    if stage_id not in read_ids:
        return
    from ..quest.stage import unlock_opening_stages

    unlocked = response.setdefault("unlockStages", [])
    unlocked.extend(
        opened for opened in unlock_opening_stages(player_data, advance_main_progress=False)
        if opened not in unlocked and configs[opened]["stageType"] == "SPECIAL_STORY"
    )


ENTRY = Content(
    id="special_story",
    synced=show_story_cards,
    stage_unlockable=special_story_stage_allowed,
    battle_settled=record_special_story_battle,
    story_finished=record_special_story_story,
    graduated=graduate_special_story,
)
