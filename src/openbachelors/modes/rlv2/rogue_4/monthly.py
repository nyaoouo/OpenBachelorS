"""rogue_4 萨卡兹的无终奇语: month squads and month tasks."""
from ..base import Monthly


MONTHLY = Monthly(
    squad_relics=("fight_11", "fight_5", "fight_2", "legacy_149", "legacy_76", "fight_19", "fight_3", "fight_15"),
    tasks={"UseAlchemy": lambda row: True},
)
