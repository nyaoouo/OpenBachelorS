from collections.abc import Mapping

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from . import gacha_schedule
from .const_json_loader import ConstJson, const_json_loader
from .gacha_professions import non_gacha_operator_ids, special_operator_ids

SUPPLEMENTS = "data/gacha_opening_supplements.json"
UP_SUPPLEMENTS = "data/gacha_opening_up_supplements.json"
ROLE_PREFIX = "role:"
ROLES = {"standard": ("DOUBLE", "标准选调")}


def stored_list(name):
    """The raw value of the `role:<name>` key."""
    value = const_json_loader[SUPPLEMENTS][ROLE_PREFIX + name]
    return value.json_obj if isinstance(value, ConstJson) else value


def table_rows():
    return (row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"])


def plays_role(pool, name, mode=None):
    """Whether a gacha table row carries the role's marker pair and is live."""
    return (
        name in ROLES
        and (pool["gachaRuleType"], pool["guaranteeName"]) == ROLES[name]
        and gacha_schedule.pool_is_live(pool, mode)
    )


def role_problem(name):
    """Why the list of `role:<name>` cannot be used, or None."""
    if name not in ROLES:
        return f"未定义的补位角色 {name}。"
    char_ids = stored_list(name)
    if not isinstance(char_ids, list):
        return f"补位角色 {name} 的名单不是列表。"
    characters = const_json_loader[CHARACTER_TABLE]
    for entry in char_ids:
        if not isinstance(entry, str) or entry not in characters:
            return f"补位角色 {name} 的名单含未知干员 {entry if isinstance(entry, str) else repr(entry)}。"
    return None


def role_state(name, modes=None):
    """None when the role's list is usable and some pool plays it, else the one-line Chinese reason."""
    problem = role_problem(name)
    if problem is not None:
        return problem
    rule, guarantee = ROLES[name]
    carried = False
    for row in table_rows():
        if (row["gachaRuleType"], row["guaranteeName"]) != ROLES[name]:
            continue
        carried = True
        mode = modes.get(row["gachaPoolId"], "default") if isinstance(modes, Mapping) else None
        if plays_role(row, name, mode):
            return None
    if not carried:
        return f"卡池表没有规则为 {rule}、保底名为「{guarantee}」的卡池，补位角色 {name} 不生效。"
    return f"当前没有开放中的 {rule}「{guarantee}」卡池，补位角色 {name} 将在对应卡池开放时生效。"


def pool_supplements(pool_id):
    """The supplement operator ids of a pool: its own list, then the lists of the roles it plays now."""
    if SUPPLEMENTS not in const_json_loader:
        return []
    data = const_json_loader[SUPPLEMENTS]
    if pool_id.startswith(ROLE_PREFIX):
        return []
    char_ids = [char_id for _, char_id in data[pool_id]] if pool_id in data else []
    names = [name for name in sorted(ROLES) if ROLE_PREFIX + name in data]
    if names:
        row = next((row for row in table_rows() if row["gachaPoolId"] == pool_id), None)
        for name in names:
            if row is not None and role_problem(name) is None and plays_role(row, name):
                char_ids.extend(stored_list(name))
    excluded = special_operator_ids() | non_gacha_operator_ids()
    return [char_id for char_id in char_ids if char_id not in excluded]


def pool_up_supplements(pool_id):
    if UP_SUPPLEMENTS not in const_json_loader:
        return []
    data = const_json_loader[UP_SUPPLEMENTS]
    excluded = special_operator_ids() | non_gacha_operator_ids()
    return [char_id for char_id in data[pool_id].copy() if char_id not in excluded] if pool_id in data else []
