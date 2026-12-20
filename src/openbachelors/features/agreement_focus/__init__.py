from pathlib import Path

from ..base import Feature


CLIENT_SCRIPT = Path(__file__).with_name("client") / "index.js"


FEATURE = Feature(id="agreement_focus", client_script=CLIENT_SCRIPT.read_bytes)
