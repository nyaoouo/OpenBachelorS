"""What an Integrated Strategies run takes from the player's training instead of the maxed account."""
from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from ..modes.rlv2.game import RUN_PROGRESS
from . import is_special_operator
from .missions import owned_special_operators


# run progress: {operator: {master: level}} when the run started; a run from before it has none
MASTERS = "masters"


def _effect(buff):
    fields = tuple(sorted(
        (field["key"], field["valueStr"] if field.get("valueStr") else float(field.get("value") or 0))
        for field in buff["blackboard"]
    ))
    return buff["key"], fields


def record_masters(player_data, progress):
    """At the start of a run: training during it counts from the next one."""
    progress[MASTERS] = {
        char["charId"]: char["master"].copy() if "master" in char else {}
        for _, char in owned_special_operators(player_data)
    }


def run_masters(player_data):
    """The recorded levels, None for a run without the record."""
    if player_data.is_opening:
        return player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(MASTERS)


def reached_items(player_data, char_id, items):
    """The item of each master at the level it had when the run started; items: {master: numbers by level}."""
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    levels = (run_masters(player_data) or {}).get(char_id, {})
    return [f"{theme_id}_somaster_{numbers[levels[key] - 1]}" for key, numbers in items.items() if key in levels]


def set_own_masters(player_data, char):
    """Only what the player has unlocked counts, also on a lent or temporary copy [PRTS 电弧 458522]."""
    masters = run_masters(player_data)
    if masters is not None and is_special_operator(char["charId"]):
        char["master"] = dict(masters.get(char["charId"], {}))


def untrained_buffs(theme_id, buffs):
    """The run-start buffs without one row per effect of the `*_somaster_*` relics (MASTER nodes), order kept."""
    relics = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]["relics"]
    master = {
        _effect(buff)
        for relic_id, relic in relics if relic_id.startswith(f"{theme_id}_somaster_")
        for buff in relic["buffs"].copy()
    }
    kept = []
    # A talent may give the same effect: the maxed account's MASTER rows come after the talent rows.
    for buff in reversed(buffs):
        effect = _effect(buff)
        if effect in master:
            master.remove(effect)
        else:
            kept.append(buff)
    return kept[::-1]


def squad_source(player_data, char_id, template):
    """The operator a squad brings: a special operator the player owns, else the template's copy."""
    inst_id = str(get_char_num_id(char_id))
    if is_special_operator(char_id) and inst_id in player_data["troop"]["chars"]:
        return player_data["troop"]["chars"][inst_id].copy()
    return template[inst_id].copy()
