from struct import unpack_from

from ..const.filepath import ROGUELIKE_TOPIC_TABLE
from . import gacha_bundle, stock_base as stock
from ..util.const_json_loader import const_json_loader
from ..gacha.schedule import OPEN_WINDOW
from ..modes.rlv2.month_team import month_inertia
from ..modes.rlv2.seed_mode import seed_modes
from .patch import FieldEdit, Patch


def _themes():
    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    for theme_id, detail in table["details"]:
        if theme_id in table["topics"]:
            yield theme_id, detail, month_inertia(theme_id, table["topics"][theme_id], detail)


def _seed_modes():
    """The rows of the preset mode 预设模式, which stays open after its official window."""
    for _, detail in const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]:
        yield from seed_modes(detail).items()


def rogue_month_member_name(index):
    if next(_seed_modes(), None) or any(next(occurrences, None) is not None for _, _, occurrences in _themes()):
        return index.locate("roguelike")
    return None


def _vector(data, table, slot):
    cell = stock.field(data, table, slot)
    slots = stock.vector_slots(data, cell)
    if not slots or slots[-1] + 4 > len(data):
        raise stock.StockError("客户端月度轮换列表无效。")
    entries = {offset: stock.target(data, offset) for offset in slots}
    if any(not slots[-1] + 4 <= entry <= len(data) - 4 for entry in entries.values()):
        raise stock.StockError("客户端月度轮换列表偏移无效。")
    return entries


def _vectors(data, refs, theme_id, template_id):
    # FlatBuffer vtable slots for detail.updates and detail.monthSquad.
    templates = stock.string_tables(data, refs, template_id)
    matches = []
    for entry in stock.string_tables(data, refs, theme_id):
        try:
            if stock.string(data, stock.field(data, entry, 0)) != theme_id:
                continue
            value = stock.field(data, entry, 1)
            if value is None:
                continue
            detail = stock.target(data, value)
            updates = _vector(data, detail, 0)
            if any(row in templates for row in updates.values()):
                matches.append((updates, _vector(data, detail, 6)))
        except stock.PARSE_ERRORS:
            continue
    return stock.only(matches, f"{theme_id} 月度轮换列表")


def _rows(data, entries, *, squads=False):
    rows = {}
    for offset, entry in entries.items():
        row_id = stock.string(data, stock.field(data, entry, 0))
        row = entry
        if squads:
            cell = stock.field(data, entry, 1)
            if cell is None:
                raise stock.StockError(f"{row_id} 缺少客户端月度小队数据。")
            row = stock.target(data, cell)
        if row_id is None or row_id in rows:
            raise stock.StockError("客户端月度轮换记录缺少唯一标识。")
        rows[row_id] = offset, entry, row
    return rows


def _read_time(data, position):
    return unpack_from("<q", data, position)[0] if position is not None else 0


def _window_edits(name, data, row, row_id, slots, expected, window, *, default_start=False):
    edits = []
    for index, (slot, old, new) in enumerate(zip(slots, expected, window, strict=True)):
        cell = stock.field(data, row, slot)
        if cell is None and default_start and index == 0 and old == 0:
            continue
        if cell is None or _read_time(data, cell) != old:
            raise stock.StockError(f"{row_id} 的客户端档期与服务端记录不符。")
        if old != new:
            edits.append(FieldEdit(name, "flatbuffer-fixed", (cell,), old, new))
    return edits


def _reorder(name, entries, ends):
    ordered = sorted(entries.values(), key=ends.__getitem__)
    return [
        FieldEdit(name, "flatbuffer-fixed", (offset, "i32"), old - offset, new - offset)
        for (offset, old), new in zip(entries.items(), ordered, strict=True) if new != old
    ]


def _theme_edits(name, data, refs, theme_id, detail, occurrences):
    updates = detail["updates"]
    update_entries, squad_entries = _vectors(data, refs, theme_id, updates[len(updates) - 1]["updateId"])
    update_rows = _rows(data, update_entries)
    squad_rows = _rows(data, squad_entries, squads=True)
    update_ends = {entry: _read_time(data, stock.field(data, row, 2)) for _, entry, row in update_rows.values()}
    squad_ends = {entry: _read_time(data, stock.field(data, row, 15)) for _, entry, row in squad_rows.values()}
    edits, starts = [], []
    for occurrence, squad_id, update in occurrences:
        update_id = update["updateId"]
        try:
            _, squad_entry, squad_row = squad_rows[squad_id]
            _, update_entry, update_row = update_rows[update_id]
            if (
                squad_entry not in stock.string_tables(data, refs, squad_id)
                or update_row not in stock.string_tables(data, refs, update_id)
                or squad_ends[squad_entry] != _read_time(data, stock.field(data, squad_row, 15))
            ):
                raise stock.StockError(f"{squad_id} 或 {update_id} 的客户端档期无法修改。")
            squad = detail["monthSquad"][squad_id]
            window = (occurrence.start, occurrence.end + 1)
            squad_edits = _window_edits(
                name, data, squad_row, squad_id, (14, 15), (squad["startTime"], squad["endTime"]),
                window, default_start=True,
            )
            update_edits = _window_edits(
                name, data, update_row, update_id, (1, 2), (update["topicUpdateTime"], update["topicEndTime"]), window,
            )
        except stock.StockError as error:
            stock.log_off("inertia-roguelike", f"{theme_id}：{error}")
            continue
        except stock.PARSE_ERRORS:
            stock.log_off("inertia-roguelike", f"{theme_id} 缺少有效的 {squad_id} 或 {update_id} 客户端档期。")
            continue
        edits.extend((*squad_edits, *update_edits))
        squad_ends[squad_entry] = update_ends[update_entry] = window[1]
        starts.append(occurrence.start)
    if starts:
        edits.extend(_reorder(name, squad_entries, squad_ends))
        edits.extend(_reorder(name, update_entries, update_ends))
    return edits, starts


def _seed_mode_edits(name, data, refs):
    # RoguelikeActivityBasicData: slot 0 id, 2 startTime, 3 endTime.
    edits = []
    for activity_id, row in _seed_modes():
        window = row["startTime"], row["endTime"]
        try:
            entry = stock.only([
                entry for entry in stock.string_tables(data, refs, activity_id)
                if stock.string(data, stock.field(data, entry, 0)) == activity_id
                and stock.field(data, entry, 2) is not None and stock.field(data, entry, 3) is not None
            ], f"{activity_id} 预设模式档期")
            edits.extend(_window_edits(name, data, entry, activity_id, (2, 3), window, (window[0], OPEN_WINDOW[1])))
        except stock.StockError as error:
            stock.log_off("roguelike-seed-mode", str(error))
        except stock.PARSE_ERRORS:
            stock.log_off("roguelike-seed-mode", f"{activity_id} 缺少有效的客户端档期。")
    return edits


def rogue_month_patch(name, member):
    try:
        _, _, data = gacha_bundle.read_bundle(member)
    except stock.StockError as error:
        stock.log_off("inertia-roguelike", str(error))
        return None, {}
    themes = [(*theme, rows) for *theme, occurrences in _themes() if (rows := tuple(occurrences))]
    texts = [activity_id for activity_id, _ in _seed_modes()]
    for theme_id, detail, occurrences in themes:
        texts += [theme_id, *(row["updateId"] for _, row in detail["updates"]), *(row[1] for row in occurrences)]
    refs = stock.text_references(data, texts)
    edits, delivered = _seed_mode_edits(name, data, refs), {}
    for theme_id, detail, occurrences in themes:
        try:
            theme_edits, starts = _theme_edits(name, data, refs, theme_id, detail, occurrences)
        except stock.StockError as error:
            stock.log_off("inertia-roguelike", str(error))
            continue
        except stock.PARSE_ERRORS:
            stock.log_off("inertia-roguelike", f"{theme_id} 的客户端月度轮换列表无效。")
            continue
        if starts:
            edits.extend(theme_edits)
            delivered[theme_id] = starts
    return (Patch("roguelike-month-inertia", tuple(edits)) if edits else None), delivered
