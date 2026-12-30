from ..campaign_v2.schedule import ALL_OPEN, ROTATION, TRAINING, extension_rows
from ..const.filepath import CAMPAIGN_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .patch import FieldEdit, Patch
from .patch_tables import TABLE_MODEL_COMPILER, read_model
from .stock_base import StockError
from .table_data import TableDataError


def campaign_patch(name: str, member: bytes, rows: dict) -> Patch | None:
    try:
        model = read_model(member, "campaign")
    except TableDataError as error:
        raise StockError(f"无法读取剿灭表（{error}）。") from error

    table = const_json_loader[CAMPAIGN_TABLE].copy()
    edits = []
    for field in (ROTATION, TRAINING, ALL_OPEN):
        current = model[field]
        if current is None or current != table.get(field):
            raise StockError(f"剿灭表 {field} 与服务端不一致。")
        if extra := rows.get(field):
            edits.append(FieldEdit(name, TABLE_MODEL_COMPILER, ("campaign", field), current, current + extra))
    return Patch("campaign-time", tuple(edits)) if edits else None


def campaign_time_patch(name, member) -> tuple[Patch | None, list[str]]:
    rows = extension_rows(const_json_loader[CAMPAIGN_TABLE], int(faketime()))
    if not rows:
        return None, []
    patch = campaign_patch(name, member, rows)
    groups = [row["groupId"] for entries in rows.values() for row in entries]
    return patch, groups
