"""Restore only absent rows of the events installed by the side-story kit."""

import gzip
import json
from pathlib import Path

from ..const.filepath import ACTIVITY_TABLE, RES_EXCEL_DIRPATH, STAGE_TABLE, ZONE_TABLE
from ..resource.garrison_table import filled, merged_rows
from ..util.const_json_loader import const_json_loader


TABLES = {
    "activity": ACTIVITY_TABLE, "stage": STAGE_TABLE, "zone": ZONE_TABLE,
    "arkvent": RES_EXCEL_DIRPATH + "arkvent_table.json",
}
INDEX = "data/reopen_tables/event_rows.json"


def rows(kind, *, client=False, directory=None):
    if directory is None:
        directory = Path(const_json_loader[INDEX].filepath).parent
    with gzip.open(directory / f"{kind}.json.gz", "rt", encoding="utf8") as stream:
        data = json.load(stream)
    return data["server"] | data["client"] if client else data["server"]


def restore_tables():
    """Run before registration so eligibility and reward lists use the same table as login."""
    if INDEX not in const_json_loader:
        return
    for kind, record in const_json_loader[INDEX]["tables"]:
        current = const_json_loader[TABLES[kind]]
        if len(current) and merged_rows(current.json_obj, record["keys"].json_obj) is not current.json_obj:
            current.json_obj = merged_rows(current.json_obj, rows(kind))


def identity(entry):
    return [entry.get(key) for key in ("hash", "md5", "abSize")]


def _emptied(kind, window):
    """The activity type and the archived fields of the reopened edition, if this table has to get them back."""
    from .records import RECORDS

    record = RECORDS.get(window.activity_id) if window and kind == "activity" else None
    if record and record.restoration and record.restoration.activity_fields:
        return record.reopen.type, record.restoration.activity_fields


def client_tables(stock, window):
    """Only changed or already incomplete members need to be decoded."""
    from ..resource import stock_base

    if INDEX not in const_json_loader:
        return
    for kind, record in const_json_loader[INDEX]["tables"]:
        try:
            name = stock.index.locate(kind)
        except stock_base.StockError as error:
            stock_base.log_unsupported(f"activity-reopen:{kind}", f"客户端缺少活动表资源：{error}")
            continue
        if name != record["member"] or identity(stock.manifest.entries[name]) != record.json_obj["identity"] or _emptied(kind, window):
            yield name, kind


def fill_client(current, kind, window):
    keys = const_json_loader[INDEX]["tables"][kind]["keys"].json_obj
    if merged_rows(current, keys) is not current:
        current = merged_rows(current, rows(kind, client=True))
    if emptied := _emptied(kind, window):
        type_, fields = emptied
        return filled(current, {"activity": {type_: {window.activity_id: fields}}})
    return current
