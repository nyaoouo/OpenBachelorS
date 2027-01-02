"""Additional versions of the permanent season. Only published rows can be selected."""
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from ...registry import Entry, Registry
from ...resource.state import active_resources, resource_runtime
from ...util.const_json_loader import ConstJson, const_json_loader

MODE = "auto_chess_perm"


@dataclass(frozen=True, kw_only=True)
class Edition(Entry):
    name: str
    version: str
    rules_file: str
    # The season and its descriptor, built from local rules and the retained base tables.
    project: Callable[[dict, dict], tuple[dict, dict, dict]]


def _editions():
    from . import act1autochess, act2autochess

    yield act1autochess.EDITION
    yield act2autochess.EDITION


EDITIONS = Registry("auto-chess-editions", _editions)


def by_version(version):
    return next((row for row in EDITIONS if row.version == version), None)


@cache
def tables(edition):
    pins = const_json_loader["data/garrison_rows.json"]["activity"].json_obj
    local = const_json_loader[edition.rules_file].copy()
    table, rules, descriptor = edition.project(pins, local)
    return ConstJson(table), ConstJson(rules), descriptor


def client_rows(ids):
    from .state import SEASON

    versions, descriptors, bands, missions, medals = {}, {}, {}, [], []
    for key in ids:
        edition = EDITIONS.get(key)
        if edition is None:
            raise ValueError(f"Unknown auto chess edition: {key}")
        table, rules, row = tables(edition)
        if row["versionId"] != edition.version or row["activityId"] != SEASON:
            raise ValueError(f"Invalid auto chess descriptor for {key}")
        versions[edition.version] = table.json_obj
        descriptors[edition.version] = row
        if "bandDataDict" in rules:
            bands.update(rules["bandDataDict"].copy())
        if "activityRewards" in rules:
            missions += rules["activityRewards"]["missionData"].copy()
            medals += rules["activityRewards"]["ungroupedMedalIds"].copy()
    return {
        "activity": {"AUTOCHESS": {SEASON: versions}},
        "autoChessData": {"versionInfoDict": descriptors, "bandDataDict": bands},
        "missionData": missions,
        "basicInfo": {SEASON: {"ungroupedMedalIds": medals}},
    }


def choices():
    available = resource_runtime() is not None and active_resources() is not None
    return [
        {"id": row.id, "name": row.name, "available": available, "installed": bool(active_choice(row.id)),
         "reason": None if available else "当前服务未启用资源任务。"}
        for row in EDITIONS
    ]


def active_choice(choice):
    active = active_resources()
    if choice and active and choice in active.settings.get("garrisonInstalled", ()) and EDITIONS.get(choice):
        return choice
    return None


async def prepare_choice(choice):
    """Publish once. Returning to the current season keeps the installed versions."""
    if choice and not active_choice(choice):
        await resource_runtime().publications.stage_settings(
            lambda settings: {
                **settings, "garrisonEditions": sorted({*settings.get("garrisonEditions", ()), choice}),
            },
            scope="garrison-editions",
        )
