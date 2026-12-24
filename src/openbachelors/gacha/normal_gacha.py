import json
import logging
from pathlib import Path


RECRUIT_SETTINGS_PATH = Path("admin_data/recruit_settings.json")
logger = logging.getLogger(__name__)


def load_guaranteed_senior_tags() -> bool:
    try:
        settings = json.loads(RECRUIT_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as error:
        logger.warning("Could not load public recruitment settings: %s", error)
        return False
    if isinstance(settings, dict) and isinstance(settings.get("enabled"), bool):
        return settings["enabled"]
    logger.warning("Public recruitment settings must include a boolean enabled field")
    return False
