"""CN 2.8.01 story_table, from Torappu.StoryData and the stock table of this client."""
from . import table_data, table_schemas
from .flatbuffer_model import decode_buffer, encode_model, fault_path


TABLES = {
    "StoryTable": ((("stories", "[StoryPair]"),),),
    "StoryPair": ((("key", "string"), ("value", "StoryData")),),
    "StoryData": ((
        ("id", "string"), ("needCommit", "bool"), ("repeatable", "bool"), ("disabled", "bool"),
        ("videoResource", "bool"), ("trigger", "Trigger"), ("condition", "Condition"),
        ("setProgress", "int"), ("setFlags", "[string]"), ("completedRewards", "[clz_Torappu_ItemBundle]"),
    ),),
    "Trigger": ((("type", "TriggerType"), ("key", "string"), ("useRegex", "bool")),),
    "Condition": ((
        ("minProgress", "int"), ("maxProgress", "int"), ("minPlayerLevel", "int"),
        ("requiredFlags", "[string]"), ("excludedFlags", "[string]"), ("requiredStages", "[StageCondition]"),
    ),),
    "StageCondition": ((("stageId", "string"), ("minState", "StageState"), ("maxState", "StageState")),),
    "clz_Torappu_ItemBundle": table_schemas.TABLES["clz_Torappu_ItemBundle"],
}
ENUMS = {
    "TriggerType": (("int", (
        ("GAME_START", 0), ("BEFORE_BATTLE", 1), ("AFTER_BATTLE", 2), ("SWITCH_TO_SCENE", 3),
        ("PAGE_LOADED", 4), ("STORY_FINISH", 5), ("CUSTOM_OPERATION", 6), ("STORY_FINISH_OR_PAGE_LOADED", 7),
        ("ACTIVITY_LOADED", 8), ("ACTIVITY_ANNOUNCE", 9), ("CRISIS_SEASON_LOADED", 10),
        ("STORY_FINISH_OR_CUSTOM_OPERATION", 11),
    )),),
    "StageState": (("int", (("UNLOCKED", 0), ("PLAYED", 1), ("PASS", 2), ("COMPLETE", 3))),),
    "enum__Torappu_ItemType": table_schemas.ENUMS["enum__Torappu_ItemType"],
}
LAYOUTS = {
    "f05471a": {"story": ("StoryTable", dict.fromkeys(TABLES, 0), dict.fromkeys(ENUMS, 0))},
}


def append_stories(original, additions):
    """Write a new directory and its additions, keeping all stock story objects byte for byte."""
    layout = table_data._layout("story", table_data.BASE_REVISION)
    pair = layout.tables["StoryPair"]
    positions = {}

    class Reader(table_data._Reader):
        def table(self, pos, table, depth):
            row = super().table(pos, table, depth)
            if table is pair:
                positions[row["key"]] = pos
            return row

    class Writer(table_data._Writer):
        origin = None

        def table(self, obj, table, depth):
            if table is pair and obj["key"] in positions:
                if self.origin is None:
                    # The stock FlatBuffer carries its own shared vtables and relative references.
                    self.buf.extend(bytes(-len(self.buf) % 4))
                    self.origin = len(self.buf)
                    self.buf.extend(original)
                return self.origin + positions[obj["key"]]
            return super().table(obj, table, depth)

    def failure(fault):
        return table_data.TableDataError(fault_path("story", fault))

    model = decode_buffer(Reader, original, layout.root, failure)
    for key, story in additions.items():
        if key in model["stories"]:
            raise table_data.TableDataError(f"story already present: {key}")
        model["stories"][key] = story
    return encode_model(Writer, model, layout.root, failure)
