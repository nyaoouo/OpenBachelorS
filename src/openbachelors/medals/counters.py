"""The medal templates read from the save, each with the part of a request's changes that makes it stale."""
from ..const.filepath import RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..user.guide import opening_items
from .base import Counter


FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
_RECRUITS = "NormalGacha"
_FULL_POTENTIAL_LETTERS = "FullPotentialOverflow"


def has_write(node):
    """True when the pending-delta node holds a value; reads leave only empty dicts."""
    return any(has_write(value) for value in node.values()) if isinstance(node, dict) else True


def _path_written(section, key):
    return lambda pending: has_write(pending.get(section, {}).get(key, {}))


def _rows_written(section, table, field):
    def written(pending):
        rows = pending.get(section, {}).get(table, {}).values()
        return any(isinstance(row, dict) and has_write(row.get(field, {})) for row in rows)

    return written


def _skills_written(pending):
    # Amiya's forms keep their skills under tmpl.
    for char in pending.get("troop", {}).get("chars", {}).values():
        if not isinstance(char, dict):
            continue
        forms = char.get("tmpl", {})
        form_skills = [form.get("skills", {}) for form in forms.values()] if isinstance(forms, dict) else []
        if has_write(char.get("skills", {})) or any(map(has_write, form_skills)):
            return True
    return False


def _player_level(data, params):
    return data.player_data["status"]["level"], int(params[0])


def _join_days(data, params):
    registered_at = data.player_data["status"]["registerTs"]
    target = int(params[0])
    return ((data.timestamp - registered_at) // 86400, target) if 0 < registered_at <= data.timestamp else None


def _recruits(data, params):
    target = int(params[0])
    return (data.totals[_RECRUITS], target) if _RECRUITS in data.totals else None


def _full_potential_letters(data, params):
    target = int(params[0])
    return (data.totals[_FULL_POTENTIAL_LETTERS], target) if _FULL_POTENTIAL_LETTERS in data.totals else None


def _checkins(data, params):
    target = int(params[0])
    checkin = data.player_data["checkIn"]
    return (checkin["showCount"], target) if "showCount" in checkin else None


def _passed_stages(data, params):
    state = int(params[0])
    stage_ids = set(params[1].split(";"))
    stages = data.player_data["dungeon"]["stages"]
    cleared = sum(stage_id in stages and stages[stage_id]["state"] >= state for stage_id in stage_ids)
    return cleared, int(params[2]) if len(params) > 2 else len(stage_ids)


def _six_star_points(data, params):
    group_id, target = params[0], int(params[1])
    groups = data.player_data["dungeon"]["sixStar"]["groups"]
    return (groups[group_id]["point"], target) if group_id in groups else None


def _char_count(data, params):
    return len(data.chars), int(params[0])


def _count_specializations(char, minimum):
    forms = (form for _, form in opening_items(char["tmpl"])) if "tmpl" in char else (char,)
    return len({
        skill["skillId"] for form in forms if "skills" in form for _, skill in form["skills"]
        if skill["specializeLevel"] >= minimum
    })


def _specializations(data, params):
    target, minimum = int(params[0]), int(params[1])
    return sum(_count_specializations(char, minimum) for char in data.chars.values()), target


def _favored_chars(data, params):
    target, minimum = int(params[0]), int(params[1])
    favor = const_json_loader[FAVOR_TABLE]["favorFrames"]
    points = min((row["data"]["favorPoint"] for _, row in favor if row["data"]["percent"] >= minimum), default=None)
    if points is None:
        return None
    return sum(char["favorPoint"] >= points for char in data.chars.values()), target


def _chars_at_least(field):
    def value(data, params):
        target, minimum = int(params[0]), int(params[1])
        return sum(char[field] >= minimum for char in data.chars.values()), target

    return value


ENTRIES = (
    Counter(id="PlayerLevel", value=_player_level, written=_path_written("status", "level")),
    # Grows with the clock alone, so no write makes it stale.
    Counter(id="JoinGameDays", value=_join_days),
    Counter(id="RecruitCount", value=_recruits, total=_RECRUITS),
    Counter(id="FullPotentialOverflow", value=_full_potential_letters, total=_FULL_POTENTIAL_LETTERS),
    Counter(id="TotalCheckinCount", value=_checkins, written=_path_written("checkIn", "showCount")),
    Counter(id="PassStageSome", value=_passed_stages, written=_rows_written("dungeon", "stages", "state")),
    Counter(id="GainSixStarGroupPoint", value=_six_star_points, written=_path_written("dungeon", "sixStar")),
    Counter(id="CharNum", value=_char_count, written=_rows_written("troop", "chars", "charId")),
    Counter(id="CharSkillSpecCount", value=_specializations, written=_skills_written),
    Counter(id="CharFavorCount", value=_favored_chars, written=_rows_written("troop", "chars", "favorPoint")),
    Counter(
        id="CharEvolveCount", value=_chars_at_least("evolvePhase"),
        written=_rows_written("troop", "chars", "evolvePhase"),
    ),
    Counter(
        id="CharSkillCount", value=_chars_at_least("mainSkillLvl"),
        written=_rows_written("troop", "chars", "mainSkillLvl"),
    ),
)
