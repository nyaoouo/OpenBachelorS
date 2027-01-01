"""One record per side story: everything about the event that is data, read from data/side_story/<activity id>.json."""
from dataclasses import dataclass

from ..const.filepath import ACTIVITY_TABLE
from ..registry import Entry, Registry
from ..util.const_json_loader import ConstJson, const_json_loader
from ..resource.stock_base import log_unsupported


SIDE_STORY_DIR = "data/side_story/"
RERUN_TYPE = "TYPE_ACT9D0"
HUNTING_ACTIVITY_TYPE = "TYPE_ACT24SIDE"
KINDS = ("story", "rerun", "page")
RESOURCES = ("base", "delta")
MEDALS = ("table", "hidden")
REOPEN_KEYS = {"kind", "type", "resources", "medals"}
INVALID_REOPEN = "本地复刻记录无效。"


@dataclass(frozen=True)
class LocalReopen:
    activity_id: str
    kind: str
    type: str
    resources: str
    medals: str


@dataclass(frozen=True, kw_only=True)
class Restoration:
    """What the archived resources of one event need besides the common rebuild."""

    # Bundle that holds the recompiled levels; None when the base serves the levels
    level_bundle: str | None
    # Number of levels to recompile into it; None when the prepared input already is the finished bundle
    levels: int | None = None
    # The archive is a Unity 2017 one, read through a prepared projection of its index
    unity_2017: bool = False
    # Event the stage files are named after, when a rerun keeps those of the first run
    stage_activity_id: str | None = None
    # An older event can be reached through the current collection's entry.
    entry_activity_id: str | None = None
    # Level ids whose actual assets the client's battle_misc_table names differently.
    level_aliases: dict[str, str] | None = None
    # Archived string values in this edition's activity constData.
    const_data_strings: dict[str, str] | None = None
    # Archived values in this edition's activity row, nested as there, which the client's table has emptied since.
    activity_fields: dict | None = None
    # Tables of its dynActs page data the client does not get, such as dates of the first run.
    hidden_page_tables: frozenset[str] = frozenset()
    # Kinds of activity route the archive must hold
    routes: frozenset[str] = frozenset({"ZONE_MAP", "TEMPLATE_SHOP", "TEMPLATE_MISSION"})
    # Lighting bundle kept apart from the current one of the same name
    lighting_bundle: str | None = None
    # Sound bundles whose CAB collides with a current one
    audio_bundles: frozenset[str] = frozenset()
    # Story backgrounds the current bundle with the same CAB lacks
    background_bundle: str | None = None
    # Some early events offered numbered home entries and no stage theme.
    home_entry_suffix: str | None = ""
    has_theme: bool = True

    def route_owners(self, activity_id):
        return {activity_id, self.entry_activity_id or activity_id}

    def hubs(self, activity_id):
        if self.home_entry_suffix is None:
            return {}
        entries = {"homeentry": f"arts/ui/stage/[uc]homeentry/{activity_id}{self.home_entry_suffix}"}
        if self.has_theme:
            entries["theme"] = f"arts/ui/stage/hometheme/{activity_id}"
        return entries


@dataclass(frozen=True, kw_only=True)
class SideStoryRecord(Entry):
    """The data of one side story; the id is the activity id and the file's name."""

    # Keeps the event reopenable after it ended (file key `reopen`)
    reopen: LocalReopen | None = None
    # Optional name in the admin selector for a partial reopening.
    display_name: str | None = None
    # Archived MP4 played when the client requests this opening address.
    opening_film: ConstJson | None = None
    # Editions sharing one entry, publication window and search label.
    collection: ConstJson | None = None
    # Operators whose trust its stages raise (`favorOperators`)
    favor_operators: tuple[str, ...] | None = None
    # Exchange shop shelf: name, source and groups of rows (`shop`)
    shop: ConstJson | None = None
    # Sign-in page that awards this shop's currency during the battle window.
    check_in: str | None = None
    repeat_tokens_per_ap: int | None = None
    two_star_tokens_divisor: int = 1
    # Sections of the activity table that own the levels instead of stage_table.
    level_tables: tuple[str, ...] = ()
    # Timed stage buttons added to permanent chapters, including their challenge stages.
    mainline_stages: tuple[str, ...] = ()
    # How its archived resources are rebuilt (`restoration`)
    restoration: Restoration | None = None


def _is_replicate(activity_id):
    basic = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    row = basic[activity_id] if activity_id in basic else None
    if not isinstance(row, ConstJson) or not row.is_dict:
        return None
    return "isReplicate" in row and row["isReplicate"] is True


def _reopen(activity_id, raw):
    if not isinstance(raw, dict) or raw.keys() != REOPEN_KEYS:
        return None
    kind, resources, medals, type_ = raw["kind"], raw["resources"], raw["medals"], raw["type"]
    if kind not in KINDS or resources not in RESOURCES or medals not in MEDALS:
        return None
    if not isinstance(type_, str) or not type_:
        return None
    if medals == "hidden" and kind == "rerun" and type_ != HUNTING_ACTIVITY_TYPE:
        return None
    replicate = _is_replicate(activity_id)
    if replicate is not None and replicate != (kind == "rerun"):
        return None
    return LocalReopen(activity_id, kind, type_, resources, medals)


def _restoration(raw):
    names = {
        "entryActivityId": "entry_activity_id",
        "levelBundle": "level_bundle", "levels": "levels", "unity2017": "unity_2017", "stageActivityId": "stage_activity_id",
        "routes": "routes", "lightingBundle": "lighting_bundle", "audioBundles": "audio_bundles", "backgroundBundle": "background_bundle",
        "homeEntrySuffix": "home_entry_suffix", "hasTheme": "has_theme", "levelAliases": "level_aliases",
        "constDataStrings": "const_data_strings", "activityFields": "activity_fields",
        "hiddenPageTables": "hidden_page_tables",
    }
    values = {names[key]: value for key, value in raw.items()}
    for name in {"routes", "audio_bundles", "hidden_page_tables"} & values.keys():
        values[name] = frozenset(values[name])
    return Restoration(**values)


# file key -> (record field, reader of its value)
PARTS = {
    "displayName": ("display_name", str),
    "openingFilm": ("opening_film", ConstJson),
    "collection": ("collection", ConstJson),
    "favorOperators": ("favor_operators", tuple),
    "shop": ("shop", ConstJson),
    "checkIn": ("check_in", str),
    "repeatTokensPerAp": ("repeat_tokens_per_ap", int),
    "twoStarTokensDivisor": ("two_star_tokens_divisor", int),
    "levelTables": ("level_tables", tuple),
    "mainlineStages": ("mainline_stages", tuple),
    "restoration": ("restoration", _restoration),
}


# Restored but not yet played on a client: not offered.
UNTESTED = set()


def _record(activity_id, data):
    reopen = None
    if "reopen" in data and (reopen := _reopen(activity_id, data.pop("reopen"))) is None:
        log_unsupported(f"activity-reopen:{activity_id}", INVALID_REOPEN)
    if activity_id in UNTESTED:
        reopen = None
    parts = {PARTS[key][0]: PARTS[key][1](value) for key, value in data.items()}
    return SideStoryRecord(id=activity_id, reopen=reopen, **parts)


def _newest_first(record):
    basic = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    return -(basic[record.id]["startTime"] if record.id in basic else 0), record.id


def _records():
    from .retained import restore_tables

    restore_tables()
    files = [key for key in const_json_loader.const_json_dict if key.startswith(SIDE_STORY_DIR)]
    return sorted(
        (_record(key.removeprefix(SIDE_STORY_DIR).removesuffix(".json"), const_json_loader[key].copy()) for key in files),
        key=_newest_first,
    )


RECORDS: Registry[SideStoryRecord] = Registry("side-story-records", _records)
