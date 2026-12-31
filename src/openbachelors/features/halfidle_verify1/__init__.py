"""halfidle_verify1 (act1vhalfidle 次生预案): the mod which repairs the price on the skill training button."""
from pathlib import Path

from ..base import Feature


CLIENT_SCRIPT = Path(__file__).with_name("client") / "index.js"


ENTRY = Feature(id="halfidle_verify1", client_script=CLIENT_SCRIPT.read_bytes)
