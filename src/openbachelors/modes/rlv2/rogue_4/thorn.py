import logging

from ....util.helper import decode_battle_log
from .rules import IDEA, held_fields


logger = logging.getLogger(__name__)

THORN = "trap_760_skztzs"
DROP_SOURCE = "TREASURE"
IDEAS_PER_THORN = 1
MAX_THORNS = 20
EXTRA_DROP = "battle_event_drop_extra"
THORN_DROP_EVENT = 1


def thorns_destroyed(player_data, payload):
    """Count thorn deaths in the encrypted battle stats; 0 when the field is absent or unreadable."""
    if "data" not in payload:
        return 0
    try:
        entries = decode_battle_log(player_data, payload["data"])["battleData"]["stats"]["charStats"]
        total = sum(
            entry["Value"] for entry in entries
            if entry["Key"]["charId"] == THORN and entry["Key"]["counterType"] == "DEAD"
            and type(entry["Value"]) is int and entry["Value"] > 0
        )
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        logger.warning("Unreadable battle stats in the thorn reward data: %s", type(error).__name__)
        return 0
    return min(total, MAX_THORNS)


def thorn_drop_groups(theme, inventory, thorns, first_index):
    """One idea group per thorn, then the squad's extra drops summed into a single group."""
    groups = [
        {
            "index": first_index + number, "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [{"sub": 0, "id": IDEA, "count": IDEAS_PER_THORN}],
        }
        for number in range(thorns)
    ]
    extra = {}
    for fields in held_fields(theme, inventory, EXTRA_DROP):
        if "drop_event_index" in fields and int(fields["drop_event_index"]["value"]) == THORN_DROP_EVENT:
            item_id = fields["id"]["valueStr"]
            extra[item_id] = extra.get(item_id, 0) + int(fields["count"]["value"]) * thorns
    if extra and thorns:
        groups.append({
            "index": first_index + thorns, "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [
                {"sub": sub, "id": item_id, "count": count} for sub, (item_id, count) in enumerate(extra.items())
            ],
        })
    return groups
