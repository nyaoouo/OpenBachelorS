from functools import cache
import logging


logger = logging.getLogger(__name__)


@cache
def warn_once(message):
    logger.warning("%s", message)
