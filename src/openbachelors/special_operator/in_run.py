"""What an Integrated Strategies run takes from the player's training instead of the maxed account."""
from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from . import is_special_operator


def _effect(buff):
    fields = tuple(sorted(
        (field["key"], field["valueStr"] if field.get("valueStr") else float(field.get("value") or 0))
        for field in buff["blackboard"]
    ))
    return buff["key"], fields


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
