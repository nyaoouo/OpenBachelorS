"""Restore missing 卫戍协议 rows in server and client tables."""

from dataclasses import replace
from hashlib import sha256


def _fill(current, saved, depth):
    if current is None or (isinstance(current, list) and not current and saved):
        return saved
    if not depth or not isinstance(saved, dict):
        return current
    changed = {}
    for key, row in saved.items():
        old = current.get(key)
        value = _fill(old, row, depth - 1)
        if value is not old:
            changed[key] = value
    return current | changed if changed else current


def merged_rows(current, rows):
    """Return the original table when every pinned row is still present."""
    changes = {}
    for key, saved in rows.items():
        old = current.get(key)
        if key in ("missionData", "missionGroup") and old:
            ids = {row["id"] for row in old}
            missing = [row for row in saved if row["id"] not in ids]
            if missing:
                changes[key] = old + missing
            continue
        # Stop at the row, even when a later version changes its contents.
        depth = {"activity": 3, "autoChessData": 2}.get(key, 1)
        value = _fill(old, saved, depth)
        if value is not old:
            changes[key] = value
    return current | changes if changes else current


def restore(patches, name, member, rows, table="activity"):
    """Fold existing window edits into a client table only when a pinned row is missing."""
    from . import level_data, stock_base, table_data
    from .patch import FieldEdit, Patch, ReplaceBundle, _apply_field_edits
    from .patch_fields import field_compilers
    from .patch_tables import read_model

    def window(op):
        return isinstance(op, FieldEdit) and op.bundle == name and op.compiler == "flatbuffer-i64"

    try:
        current = read_model(member, table)
        merged = merged_rows(current, rows)
        if merged is current:
            return
        # Window offsets refer to the stock member and are invalid after re-encoding.
        edits = [op for patch in patches for op in patch.operations if window(op)]
        if edits:
            member_with_windows = _apply_field_edits(name, member, edits, field_compilers()["flatbuffer-i64"])
            merged = merged_rows(read_model(member_with_windows, table), rows)
        asset = table_data.read_table(member, table)
        payload = asset.header + table_data.encode(merged, table)
        result = level_data.write_levels(member, {asset.name: payload})
        if read_model(result, table) != merged:
            raise table_data.TableDataError("table round trip changed rows")
    except (table_data.TableDataError, level_data.LevelDataError) as error:
        stock_base.log_unsupported("garrison:table", f"卫戍协议{stock_base.ASSET_LABELS[table]}结构不兼容，未补回缺失行（{error}）。")
        return

    if edits:
        for i, patch in enumerate(patches):
            if any(window(op) for op in patch.operations):
                patches[i] = replace(patch, operations=tuple(op for op in patch.operations if not window(op)))
    replacement = ReplaceBundle(name, sha256(member).hexdigest(), result)
    patches.append(Patch(f"garrison:{table}", (replacement,)))
