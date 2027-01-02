"""act1autochess 盟约 (November 2025): the three solo simulations."""
from . import projection
from .editions import Edition


def _project(pins, local):
    return projection.solo(pins, local, base="V3_1_1", version=EDITION.version, title="盟约")


EDITION = Edition(id="act1autochess", name="盟约 · 2025 年 11 月", version="V1_1",
                  project=_project, rules_file="data/act1autochess.json")
