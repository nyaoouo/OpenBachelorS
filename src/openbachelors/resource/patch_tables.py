from . import table_data
from .level_data import write_levels
from .patch import BundleCompiler, FieldEdit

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


def story_member(graph):
    return next((row.bundle for key, row in graph.addresses.items() if key.startswith("gamedata/excel/story_table")), None)


def story_edits(graph, read_member, stories):
    """Register custom operations for scripts already available to the client."""
    member = story_member(graph)
    existing = read_model(read_member(member), "story")["stories"]
    edits = []
    for path, key in stories.items():
        if path in existing:
            if existing[path]["trigger"]["key"] != key:
                raise table_data.TableDataError(f"conflicting story trigger: {path}")
            continue
        row = {
            "id": path, "needCommit": True, "repeatable": True, "disabled": False, "videoResource": False,
            "trigger": {"type": "CUSTOM_OPERATION", "key": key, "useRegex": False},
            "condition": {
                "minProgress": -1, "maxProgress": -1, "minPlayerLevel": 1,
                "requiredFlags": [], "excludedFlags": [], "requiredStages": [],
            },
            "setProgress": -1, "setFlags": [], "completedRewards": [],
        }
        edits.append(FieldEdit(member, TABLE_MODEL_COMPILER, ("story", "stories", path), None, row))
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
    if table == "story":
        from .story_schema import append_stories

        payload = append_stories(asset.flatbuffer, {edit.key[2]: edit.value for edit in edits})
        return write_levels(member, {asset.name: asset.header + payload})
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
