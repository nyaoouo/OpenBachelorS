from .opening_guide import opening_items
from .opening_roguelike_challenge import opening_challenge_progress


ORDINARY_MODES = ("NORMAL", "EASY")


def opening_roguelike_init(theme, mode, grade):
    if mode not in ORDINARY_MODES:
        return None
    return next(
        (row for _, row in theme["init"]
         if row["modeId"] == mode and row["modeGrade"] == grade and not row["predefinedId"]),
        None,
    )


def opening_roguelike_grade_available(progress, mode, grade):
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


def refresh_opening_roguelike_mode_progress(theme, progress):
    collect = _nested(progress, "collect")
    modes = _nested(collect, "mode")
    grades = _nested(collect, "modeGrade")
    record = _record_progress(progress)
    available_modes = [
        mode for mode in ORDINARY_MODES if opening_roguelike_init(theme, mode, 0) is not None
    ]
    for mode in available_modes:
        if mode not in modes:
            modes[mode] = {"state": 1, "progress": None}
        mode_grades = _nested(grades, mode)
        if "0" not in mode_grades:
            mode_grades["0"] = {"state": 2, "progress": None}

    mode_counts = record["modeCnt"]
    endings = record["endingCnt"]
    if "endings" in theme and "ro6_ending_1" in theme["endings"]:
        refresh_blackflow_endbooks(theme, progress, endings)
    explored = any(mode in mode_counts and mode_counts[mode] > 0 for mode in available_modes)
    cleared = any(
        mode in endings and any(count > 0 for _, count in opening_items(endings[mode]))
        for mode in available_modes
    )
    configured_modes = {row["modeId"] for _, row in theme["init"]}
    for mode, unlocked in (("MONTH_TEAM", explored), ("CHALLENGE", cleared)):
        if mode not in configured_modes:
            continue
        if mode == "CHALLENGE":
            opening_challenge_progress(progress)
        if mode not in modes or (unlocked and modes[mode]["state"] < 1):
            modes[mode] = {"state": int(unlocked), "progress": [int(unlocked), 1]}
        if unlocked:
            mode_grades = _nested(grades, mode)
            if "0" not in mode_grades:
                mode_grades["0"] = {"state": 2, "progress": None}


def opening_roguelike_band(theme, relic_id):
    bands = theme["bandRef"]
    return bands[relic_id]["normalBandId"] if relic_id in bands else relic_id


def restore_opening_roguelike_band(theme, current):
    # Older runs stored the initial band only as their first relic.
    relics = current["inventory"]["relic"]
    if "r_0" not in relics:
        return ""
    game = current["game"]
    initial = opening_roguelike_init(theme, game["mode"], game["modeGrade"])
    relic_id = relics["r_0"]["id"]
    if initial is None or relic_id not in initial["initialBandRelic"].copy():
        return ""
    return opening_roguelike_band(theme, relic_id)


def refresh_blackflow_endbooks(theme, progress, endings):
    if "NORMAL" not in endings:
        return
    counts = endings["NORMAL"]
    for _, book in theme["archiveComp"]["endbook"]["endbook"]:
        ending = book["endingId"]
        if ending not in theme["endings"] or ending not in counts:
            continue
        count = counts[ending]
        if type(count) is not int or count < 1:
            continue
        for chapter in book["clientEndbookItemDatas"].copy():
            # The other chapters name no story that would unlock them, so they come with the first clear.
            if chapter["unlockDesc"] == f'见证3次“{book["title"]}”' and count < 3:
                continue
            entries = _nested(progress["collect"], "endBook")
            chapter_id = chapter["endBookId"]
            if chapter_id not in entries or entries[chapter_id]["state"] < 1:
                entries[chapter_id] = {"state": 1, "progress": None}


def _increment(mapping, key, count=1):
    mapping[key] = (mapping[key] if key in mapping else 0) + count


def settle_opening_roguelike_progress(theme, progress, brief, cleared_stages, *, started):
    mode = brief["mode"]
    if mode not in ORDINARY_MODES or brief["predefined"] or not started:
        return
    record = _record_progress(progress)
    if brief["endTs"] > record["last"]:
        record["last"] = brief["endTs"]
    _increment(record["modeCnt"], mode)
    for stage, count in cleared_stages.items():
        _increment(record["stageCnt"], stage, count)

    ending = brief["ending"]
    won = brief["success"] and ending in theme["endings"]
    if won:
        _increment(_nested(record["endingCnt"], mode), ending)
        band = brief["band"]
        if band and mode == "NORMAL":
            _increment(_nested(record["bandCnt"], band), ending)
            band_grade = _nested(record["bandGrade"], band)
            if ending not in band_grade or band_grade[ending] < brief["modeGrade"]:
                band_grade[ending] = brief["modeGrade"]

    refresh_opening_roguelike_mode_progress(theme, progress)
    return ending if won else None
