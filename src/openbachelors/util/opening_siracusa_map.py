from collections.abc import Iterable


def fresh_siracusa_map_template(template: dict, timestamp: int) -> None:
    return None


def record_siracusa_map_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    return None


def record_siracusa_map_story(player_data, stage_id: str, response: dict, timestamp: int) -> None:
    return None


def sync_siracusa_map(player_data, timestamp: int) -> bool:
    return False


def siracusa_map_stage_allowed(player_data, stage_id: str) -> bool | None:
    return None


def siracusa_map_furniture_rewards(timestamp: int) -> Iterable[dict]:
    return ()
