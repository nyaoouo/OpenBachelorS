"""act2autochess 盟约 (March 2026): the four solo simulations."""
from . import projection
from .editions import Edition


def _project(pins, local):
    return projection.solo(pins, local, base="V3_1_1", version=EDITION.version, title="盟约")


EDITION = Edition(id="act2autochess", name="盟约 · 2026 年 3 月", version="V2_1",
                  project=_project, rules_file="data/act2autochess.json")
