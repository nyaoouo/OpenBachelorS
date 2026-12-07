from collections.abc import Iterator

from .faketime import faketime

# Dispatch order: explore first, so its sync runs before the mission archive reads its mission count.
FEATURES = ("explore", "mission_archive", "mainline_clue", "hidden_stages", "deep_sea", "siracusa_map")


def _modules():
    # Imported at call time: feature modules import opening_quest, which imports this module.
    from . import (
        opening_deep_sea,
        opening_explore,
        opening_hidden_stages,
        opening_mainline_clue,
        opening_mission_archive,
        opening_siracusa_map,
    )

    return (
        opening_explore,
        opening_mission_archive,
        opening_mainline_clue,
        opening_hidden_stages,
        opening_deep_sea,
        opening_siracusa_map,
    )


def _each(pattern):
    return [getattr(module, pattern.format(f=feature)) for feature, module in zip(FEATURES, _modules())]


def reset_opening_content_template(template: dict, timestamp: int) -> None:
    for hook in _each("fresh_{f}_template"):
        hook(template, timestamp)


def record_opening_content_battle(player_data, attempt: dict, summary: dict, response: dict) -> None:
    timestamp = int(faketime())
    for hook in _each("record_{f}_battle"):
        hook(player_data, attempt, summary, response, timestamp)


def record_opening_content_story(player_data, stage_id: str, response: dict) -> None:
    timestamp = int(faketime())
    for hook in _each("record_{f}_story"):
        hook(player_data, stage_id, response, timestamp)


def sync_opening_content(player_data, timestamp: int) -> bool:
    return any([hook(player_data, timestamp) for hook in _each("sync_{f}")])


def opening_content_stage_allowed(player_data, stage_id: str) -> bool:
    return all([hook(player_data, stage_id) is not False for hook in _each("{f}_stage_allowed")])


def opening_content_furniture_rewards(timestamp: int) -> Iterator[dict]:
    for hook in _each("{f}_furniture_rewards"):
        yield from hook(timestamp)
