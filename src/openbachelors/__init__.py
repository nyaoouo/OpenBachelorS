import logging

from .util.const_json_loader import const_json_loader
from .util.log_helper import IS_DEBUG
from .user.local_operator import register as register_local_operator


if IS_DEBUG:
    logging.basicConfig(level=logging.DEBUG)
else:
    logging.basicConfig(level=logging.INFO)

# Both CLI and server imports build roster indexes before the app lifespan starts.
const_json_loader.local_operator = register_local_operator(const_json_loader)
