from . import table_data
from .level_data import write_levels
from .resource_patch import BundleCompiler, FieldEdit

TABLE_MODEL_COMPILER = "table-model"


def read_model(member, table):
    return table_data.decode(table_data.read_table(member, table).flatbuffer, table)


def model_edits(bundle, table, before, after):
    """One edit per differing path of two table models; a list whose length changed is replaced whole."""
    edits = []

    def walk(path, old, new):
        if isinstance(old, dict) and isinstance(new, dict):
            for key in old.keys() | new.keys():
                walk((*path, key), old.get(key), new[key])
        elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
            for index, pair in enumerate(zip(old, new)):
                walk((*path, index), *pair)
        elif old != new:
            edits.append(FieldEdit(bundle, TABLE_MODEL_COMPILER, path, old, new))

    walk((table,), before, after)
    return edits


def _read_fields(name, member, keys):
    model, fields = read_model(member, keys[0][0]), {}
    for key in keys:
        node = model
        for step in key[1:]:
            node = node.get(step) if isinstance(node, dict) else node[step]
        fields[key] = node
    return fields


def _apply(name, member, edits):
    table = edits[0].key[0]
    asset = table_data.read_table(member, table)
    model = table_data.decode(asset.flatbuffer, table)
    for edit in edits:
        node = model
        for step in edit.key[1:-1]:
            node = node[step]
        node[edit.key[-1]] = edit.value
    # The client skips the script header before it reads the FlatBuffer.
    return write_levels(member, {asset.name: asset.header + table_data.encode(model, table)})


def table_compilers():
    return {TABLE_MODEL_COMPILER: BundleCompiler(f"1:{table_data.BASE_REVISION}", _read_fields, _apply)}
