"""The same calendar supplies the published group windows and the player's active group."""
from ..resource.state import active_resources
from ..resource.stock_base import log_unsupported
from ..util.schedule_inertia import EverySeconds, anchor, next_repeat, occurrence_id, repeat


ROTATION = "campaignRotateStageOpenTimes"
TRAINING = "campaignTrainingStageOpenTimes"
ALL_OPEN = "campaignTrainingAllOpenTimes"


def campaign_span(row):
    if "startTs" in row and "endTs" in row:
        start, end = row["startTs"], row["endTs"]
        if type(start) is int and type(end) is int and start <= end:
            return start, end
    return None


def _training_joiners(rotation, template, trained, occurrence):
    count = len(template)
    positions = [
        {position % count for position, (_, row) in enumerate(rotation, 1) if row["stageId"] in stages}
        for stages in template
    ]
    joiners = []
    # 77 days was the shortest join lag among the last 12 maps added to training.
    join_lag = 77 * 86400
    for position, (_, row) in enumerate(rotation, 1):
        stage = row["stageId"]
        if stage in trained:
            continue
        matches = [index for index, residues in enumerate(positions) if residues == {position % count}]
        if len(matches) != 1:
            log_unsupported("inertia-annihilation", f"剿灭地图 {stage} 对应 {len(matches)} 个训练列表，无法确定加入哪一个。")
            continue
        span = campaign_span(row)
        if span and matches[0] == occurrence.item and occurrence.start >= span[1] + 1 + join_lag:
            joiners.append(stage)
    return joiners


def _training_template(rows):
    stage_lists = [row["stages"].copy() for row in rows]
    template_members = set()
    for index in range(len(rows) - 1, -1, -1):
        stages = stage_lists[index]
        if not template_members.isdisjoint(stages):
            template_start = index + 1
            break
        template_members.update(stages)
    else:
        template_start = 0

    return template_start, stage_lists


def _continuation(config, field, rows, spans, timestamp, *, upcoming=False):
    after = anchor(spans)
    find = next_repeat if upcoming else repeat
    if field == ROTATION:
        start, end = spans[-1]
        occurrence = find(spans[-1:], EverySeconds(end - start + 1), timestamp, after=after)
        if occurrence is None:
            return None
        source = rows[(occurrence.cycle - 1) % len(rows)]
        # Older world map pieces can be retired. Only the commission cycles back to the first stage.
        entry = rows[-1].copy()
        entry["stageId"] = source["stageId"]
    elif field == TRAINING:
        offset, stage_lists = _training_template(rows)
        template = spans[offset:]
        cadence = EverySeconds(template[-1][1] + 1 - template[0][0])
        if cadence.seconds <= 0:
            log_unsupported("inertia-annihilation", "剿灭训练列表推不出周期，到期后无法续期。")
            return None
        occurrence = find(template, cadence, timestamp, after=after)
        if occurrence is None:
            return None
        source = rows[offset + occurrence.item]
        entry = source.copy()
        trained = {stage for stages in stage_lists for stage in stages}
        entry["stages"].extend(_training_joiners(config[ROTATION], stage_lists[offset:], trained, occurrence))
    else:
        if len(spans) < 2 or spans[-1][0] <= spans[-2][0]:
            log_unsupported("inertia-annihilation", "剿灭全开放需要两个先后开始的时间窗口，到期后无法续期。")
            return None
        cadence = EverySeconds(spans[-1][0] - spans[-2][0])
        occurrence = find(spans[-1:], cadence, timestamp, after=after)
        if occurrence is None:
            return None
        source = rows[-1]
        entry = source.copy()
    entry.update(startTs=occurrence.start, endTs=occurrence.end)
    return entry, source["groupId"], occurrence_id(source["groupId"], occurrence)


def _calendar(config, field):
    rows = [row for _, row in config[field]]
    spans = [campaign_span(row) for row in rows]
    if not spans or None in spans:
        log_unsupported("inertia-annihilation", f"剿灭轮换 {field} 的时间窗口无效，到期后无法续期。")
    return rows, spans


def campaign_event(config, field, timestamp):
    rows, spans = _calendar(config, field)
    if not spans or None in spans or timestamp <= anchor(spans):
        return next(
            (row for row, span in zip(rows, spans) if span and span[0] <= timestamp <= span[1]),
            None,
        )
    result = _continuation(config, field, rows, spans, timestamp)
    if result is None:
        return None
    entry, original, group = result
    publication = active_resources()
    delivered = publication.settings.get("campaignInertia") if publication is not None else None
    entry["groupId"] = group if delivered and group in delivered else original
    if field == TRAINING and delivered:
        for part in delivered:
            if part.startswith(group + "~") and int(part.split("~")[-1]) <= timestamp:
                entry["groupId"] = part
    return entry


def extension_rows(config, timestamp):
    calendars = {field: _calendar(config, field) for field in (ROTATION, TRAINING, ALL_OPEN)}
    if any(not spans or None in spans for _, spans in calendars.values()):
        return {}
    through = max(timestamp, *(anchor(spans) for _, spans in calendars.values())) + 366 * 86400
    extra = {}
    for field, (rows, spans) in calendars.items():
        additions = extra[field] = []
        cursor = anchor(spans)
        while cursor <= through:
            result = _continuation(config, field, rows, spans, cursor, upcoming=True)
            if result is None:
                return {}
            entry, _, group = result
            if field == ALL_OPEN and entry["startTs"] > through:
                break
            entry["groupId"] = group
            additions.append(entry)
            cursor = entry["startTs"]
    # The client searches for the next start strictly after the current end.
    for window in extra[ALL_OPEN]:
        for cut in (window["startTs"], window["endTs"] + 1):
            for i, row in enumerate(extra[TRAINING]):
                if row["startTs"] < cut <= row["endTs"]:
                    extra[TRAINING].insert(i + 1, dict(row, startTs=cut, groupId=f"{row['groupId']}~{cut}"))
                    row["endTs"] = cut - 1
                    break
    return extra
