"""Restore missing rows in server and client tables."""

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
        # A missing FlatBuffer field decodes as None, even inside a present struct.
        if depth == 1 and old is not None:
            continue
        value = _fill(old, row, depth - 1)
        if value is not old:
            changed[key] = value
    return current | changed if changed else current


def filled(current, saved):
    """The table with empty fields inside its rows filled, at any depth."""
    return _fill(current, saved, -1)


def merged_rows(current, rows):
    """Return the original table when every pinned row is still present."""
    changes = {}
    for key, saved in rows.items():
        # Event pages and April stages are keyed one level below their table section.
        if "." in key:
            section, child = key.split(".", 1)
            parent = changes.get(section, current.get(section)) or {}
            old = parent.get(child)
            value = _fill(old, saved, 1)
            if value is not old:
                changes[section] = parent | {child: value}
            continue
        old = current.get(key)
        if key in ("missionData", "missionGroup", "actThemes") and old:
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


def _add_editions(model, editions, chosen):
    from . import stock_base

    installed = []
    for key, rows in editions.items():
        try:
            merged = merged_rows(model, rows)
            for season, versions in rows["activity"]["AUTOCHESS"].items():
                actual = merged["activity"]["AUTOCHESS"][season]
                descriptors = merged["autoChessData"]["versionInfoDict"]
                for version, expected in versions.items():
                    descriptor = rows["autoChessData"]["versionInfoDict"][version]
                    if actual[version] != expected or descriptors[version] != descriptor:
                        raise ValueError(f"版本键冲突：{version}")
        except (KeyError, TypeError, ValueError) as error:
            stock_base.log_unsupported("garrison:edition", f"跳过卫戍协议旧赛季 {key}：{error}")
            continue
        if key == chosen:
            # The goals page lists the mission group of the season, whichever edition the account plays.
            goals = {"missionIds": [row["id"] for row in rows["missionData"]]}
            groups = [row | goals if row["id"] == season else row for row in merged["missionGroup"]]
            # The medal button of the patched entry page reads the medals of the season.
            season_row = merged["basicInfo"][season] | rows["basicInfo"][season]
            merged = merged | {"missionGroup": groups, "basicInfo": merged["basicInfo"] | {season: season_row}}
        model = merged
        installed.append(key)
    return model, installed


def restore(patches, name, member, rows, table="activity", *, events=False, reopen=None, editions=None, chosen=None, filling=None):
    """Fold existing window edits into a client table only when a pinned row is missing."""
    from . import level_data, stock_base, table_data
    from .patch import FieldEdit, Patch, ReplaceBundle, _apply_field_edits
    from .patch_fields import field_compilers
    from .patch_tables import read_model

    def window(op):
        return isinstance(op, FieldEdit) and op.bundle == name and op.compiler == "flatbuffer-i64"

    def merge(model):
        merged = merged_rows(model, rows)
        if events:
            from ..side_story.retained import fill_client

            merged = fill_client(merged, table, reopen)
        return filled(merged, filling) if filling else merged

    def event_window(raw):
        from .patch_history import WINDOW_TABLES, _window_edits

        if not reopen or table not in WINDOW_TABLES:
            return ()
        from ..side_story.assets import _windows

        return tuple(_window_edits(table, name, raw, _windows(reopen.activity_id), reopen))

    try:
        current = read_model(member, table)
        merged = merge(current)
        merged, installed = _add_editions(merged, editions or {}, chosen)
        if merged is current:
            if operations := event_window(member):
                patches.append(Patch(f"activity-window:{table}", operations))
            return installed
        # Window offsets refer to the stock member and are invalid after re-encoding.
        edits = [op for patch in patches for op in patch.operations if window(op)]
        if edits:
            member_with_windows = _apply_field_edits(name, member, edits, field_compilers()["flatbuffer-i64"])
            merged = merge(read_model(member_with_windows, table))
            merged, installed = _add_editions(merged, editions or {}, chosen)
        asset = table_data.read_table(member, table)
        payload = asset.header + table_data.encode(merged, table)
        result = level_data.write_levels(member, {asset.name: payload})
        if read_model(result, table) != merged:
            raise table_data.TableDataError("table round trip changed rows")
    except (table_data.TableDataError, level_data.LevelDataError) as error:
        if editions:
            stock_base.log_unsupported("garrison:edition", f"卫戍协议旧赛季活动表无法发布：{error}")
            return restore(patches, name, member, rows, table, events=events, reopen=reopen)
        if rows:
            stock_base.log_unsupported("garrison:table", f"卫戍协议{stock_base.ASSET_LABELS[table]}结构不兼容，未补回缺失行（{error}）。")
        if events:
            stock_base.log_unsupported("activity-reopen:table", f"活动重开无法补回{stock_base.ASSET_LABELS[table]}（{error}）。")
        if operations := event_window(member):
            patches.append(Patch(f"activity-window:{table}", operations))
        return []

    if operations := event_window(result):
        result = _apply_field_edits(name, result, operations, field_compilers()["flatbuffer-i64"])
    if edits:
        for i, patch in enumerate(patches):
            if any(window(op) for op in patch.operations):
                patches[i] = replace(patch, operations=tuple(op for op in patch.operations if not window(op)))
    replacement = ReplaceBundle(name, sha256(member).hexdigest(), result)
    owner = "activity-reopen" if events else "garrison"
    patches.append(Patch(f"{owner}:{table}", (replacement,)))
    return installed
