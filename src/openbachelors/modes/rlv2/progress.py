from ...user.guide import mapping_items
from . import theme_of
from .archive import copy_tool_marks
from .archive_media import open_known_media
from .challenge import investigation, refresh_challenges
from .endbook import refresh_endbooks
from .seed_mode import refresh_seed_modes, typed_seed


ORDINARY_MODES = ("NORMAL", "EASY")
# Extra save: {theme id: floors which the last settled ordinary run passed}.
FLOORS_PASSED = "roguelikeFloorsPassed"


def ordinary_map(game):
    """Whether a run plays the ordinary map of its theme; of the investigations those without a map of their own."""
    if game["mode"] == "CHALLENGE":
        registration = investigation(game["predefined"])
        return registration is not None and not registration[1].own_map
    return game["mode"] == "MONTH_TEAM" or game["mode"] in ORDINARY_MODES and not (
        "predefined" in game and game["predefined"]
    )


def season_rules(game):
    """Whether the talents and the opened relics of its season count in a run, whatever map it plays."""
    return ordinary_map(game) or game["mode"] == "CHALLENGE" and investigation(game["predefined"]) is not None


def roguelike_init(theme, mode, grade):
    if mode not in ORDINARY_MODES:
        return None
    return next(
        (row for _, row in theme["init"]
         if row["modeId"] == mode and row["modeGrade"] == grade and not row["predefinedId"]),
        None,
    )


def roguelike_grade_available(progress, mode, grade):
    grades = progress["collect"]["modeGrade"]
    grade_id = str(grade)
    return (
        mode in grades and grade_id in grades[mode] and grades[mode][grade_id]["state"] >= 2
    )


def _nested(container, key):
    if key not in container:
        container[key] = {}
    return container[key]


def _record_progress(progress):
    record = _nested(progress, "record")
    for key in ("modeCnt", "endingCnt", "stageCnt", "bandCnt", "bandGrade"):
        _nested(record, key)
    if "last" not in record:
        record["last"] = 0
    return record


def record_floors_passed(extra, brief, record, *, started):
    """Settlement: a run counts the floors it left behind, side floors among them, and the last one if it was won."""
    if started and brief["mode"] in ORDINARY_MODES and not brief["predefined"]:
        passed = record["cntZone"] - (0 if brief["success"] else 1)
        extra.setdefault(FLOORS_PASSED, {})[brief["theme"]] = passed


def refresh_roguelike_mode_progress(theme_id, theme, progress):
    collect = _nested(progress, "collect")
    modes = _nested(collect, "mode")
    grades = _nested(collect, "modeGrade")
    record = _record_progress(progress)
    available_modes = [
        mode for mode in ORDINARY_MODES if roguelike_init(theme, mode, 0) is not None
    ]
    for mode in available_modes:
        if mode not in modes:
            modes[mode] = {"state": 1, "progress": None}
        mode_grades = _nested(grades, mode)
        for grade in range(theme_of(theme_id).open_grade + 1 if mode == "NORMAL" else 1):
            if str(grade) not in mode_grades:
                mode_grades[str(grade)] = {"state": 2, "progress": None}

    mode_counts = record["modeCnt"]
    endings = record["endingCnt"]
    refresh_endbooks(theme_id, theme, progress)
    copy_tool_marks(theme, progress)
    open_known_media(theme, progress)
    explored = any(mode in mode_counts and mode_counts[mode] > 0 for mode in available_modes)
    cleared = any(
        mode in endings and any(count > 0 for _, count in mapping_items(endings[mode]))
        for mode in available_modes
    )
    configured_modes = {row["modeId"] for _, row in theme["init"]}
    for mode, unlocked in (("MONTH_TEAM", explored), ("CHALLENGE", cleared)):
        if mode not in configured_modes:
            continue
        if mode == "CHALLENGE":
            refresh_challenges(theme, progress)
        if mode not in modes or (unlocked and modes[mode]["state"] < 1):
            modes[mode] = {"state": int(unlocked), "progress": [int(unlocked), 1]}
        if unlocked:
            mode_grades = _nested(grades, mode)
            if "0" not in mode_grades:
                mode_grades["0"] = {"state": 2, "progress": None}
    refresh_seed_modes(theme, progress)


def roguelike_band(theme, relic_id):
    bands = theme["bandRef"]
    return bands[relic_id]["normalBandId"] if relic_id in bands else relic_id


def restore_roguelike_band(theme, current):
    # Older runs stored the initial band only as their first relic.
    relics = current["inventory"]["relic"]
    if "r_0" not in relics:
        return ""
    game = current["game"]
    initial = roguelike_init(theme, game["mode"], game["modeGrade"])
    relic_id = relics["r_0"]["id"]
    if initial is None or relic_id not in initial["initialBandRelic"].copy():
        return ""
    return roguelike_band(theme, relic_id)


def _increment(mapping, key, count=1):
    mapping[key] = (mapping[key] if key in mapping else 0) + count


def explored(theme, progress):
    """Whether the account has settled an ordinary run; an older archive may hold only its ending as proof."""
    record = _record_progress(progress)
    endings = (ending for mode in ORDINARY_MODES if mode in record["endingCnt"]
               for ending, count in mapping_items(record["endingCnt"][mode]) if count > 0)
    return any(mode in record["modeCnt"] and record["modeCnt"][mode] > 0 for mode in ORDINARY_MODES) or any(
        ending in theme["endings"] for ending in endings
    )


def record_pause(progress, brief):
    """Settlement of any mode: the client keeps the start button locked for a minute from this time."""
    record = _record_progress(progress)
    since = brief["endTs" if theme_of(brief["theme"]).pause_from_end else "startTs"]
    record["last"] = max(record["last"], since)


def settle_roguelike_progress(theme, progress, brief, cleared_stages, *, started):
    mode = brief["mode"]
    if mode not in ORDINARY_MODES or brief["predefined"] or not started:
        return
    record = _record_progress(progress)
    _increment(record["modeCnt"], mode)
    for stage, count in cleared_stages.items():
        _increment(record["stageCnt"], stage, count)

    ending = brief["ending"]
    won = brief["success"] and ending in theme["endings"] and not typed_seed(brief)
    if won:
        _increment(_nested(record["endingCnt"], mode), ending)
        band = brief["band"]
        if band and mode == "NORMAL":
            _increment(_nested(record["bandCnt"], band), ending)
            band_grade = _nested(record["bandGrade"], band)
            if ending not in band_grade or band_grade[ending] < brief["modeGrade"]:
                band_grade[ending] = brief["modeGrade"]

    refresh_roguelike_mode_progress(brief["theme"], theme, progress)
    return ending if won else None
