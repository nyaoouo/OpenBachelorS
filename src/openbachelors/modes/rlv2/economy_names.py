"""What the rows of an investigation (深入调查) may name: a wrong name would change nothing and say nothing."""
from ...const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ..run_economy import SHARED, EconomyError, economy_rows, economy_seasons, preset_rows, preset_seasons
from .items import PICKUP_KINDS
from .relic_draw import CLASSES


FLOOR_KINDS = (
    "floor.kind_weights", "floor.first_weights", "floor.second_weights", "floor.kind_factor", "floor.end",
    "floor.before_end", "floor.columns",
)


def check_investigation_rows():
    """Stop the start at an unknown investigation, or at an unknown name in its rows of kinds and of weights."""
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    seasons = [economy_rows("rlv2", season) for season in (SHARED, *economy_seasons()["rlv2"])]
    known = {}
    for rows in seasons:
        for key, row in rows.items():
            known.setdefault(key, set()).update(_names(row.value))
    kinds = {"boss"}.union(*(known[key] for key in FLOOR_KINDS))
    known = {
        **{key: names for key, names in known.items() if key.endswith("weights")},
        **dict.fromkeys(FLOOR_KINDS, kinds),
        "shop.ticket_classes": CLASSES,
        "relic.favoured_weights": CLASSES.union(map(str.lower, PICKUP_KINDS)),
        "recruit.temp_chance": {row["rarity"] for _, row in const_json_loader[CHARACTER_TABLE]},
    }
    for season in preset_seasons("rlv2"):
        for preset, rows in preset_rows("rlv2", season).items():
            if season not in details or preset not in details[season]["challenges"]:
                raise EconomyError(f"{season}: {preset}: unknown investigation")
            for key, row in rows.items():
                numbers = key in known and any(map(str.isdecimal, known[key]))
                wrong = sorted(
                    name for name in _names(row.value) - known[key]
                    if name not in details[season]["items"] and not (numbers and name.isdecimal())
                ) if key in known else ()
                if wrong:
                    raise EconomyError(f"{season}: {preset}: {key}: unknown name {wrong[0]}")
                if key == "recruit.temp_chance" and sum(row.value.values()) > 1:
                    raise EconomyError(f"{season}: {preset}: {key}: the chances are more than 1 together")


def _names(value):
    """The texts in a value and the names of its tables, at any depth."""
    if isinstance(value, str):
        return {value}
    if isinstance(value, (int, float)):
        return set()
    names, items = (value, value.values()) if hasattr(value, "values") else ((), value)
    return set(map(str, names)).union(*map(_names, items))
