import logging

from ....util.helper import decode_battle_log
from ..battle_report import enemy_totals
from .rules import IDEA, held_fields


logger = logging.getLogger(__name__)

THORN = "trap_760_skztzs"
# 饮泣之刺 is an enemy: the client reports it among enemyStats, 年代之刺 among the units of charStats.
WEEPING_THORN = "enemy_2073_skzrck"
DROP_SOURCE = "TREASURE"
IDEAS_PER_THORN, IDEAS_PER_WEEPING_THORN = 1, 3
MAX_THORNS = 20
EXTRA_DROP = "battle_event_drop_extra"
THORN_DROP_EVENT = 1


def thorns_destroyed(player_data, payload):
    """(年代之刺, 饮泣之刺) destroyed by the encrypted battle stats; zeros when these are absent or unreadable."""
    if "data" not in payload:
        return 0, 0
    try:
        stats = decode_battle_log(player_data, payload["data"])["battleData"]["stats"]
        total = sum(
            entry["Value"] for entry in stats["charStats"]
            if entry["Key"]["charId"] == THORN and entry["Key"]["counterType"] == "DEAD"
            and type(entry["Value"]) is int and entry["Value"] > 0
        )
        weeping = enemy_totals(stats, "HP_ZERO", 0).get(WEEPING_THORN, 0)
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        logger.warning("Unreadable battle stats in the thorn reward data: %s", type(error).__name__)
        return 0, 0
    return min(total, MAX_THORNS), min(weeping, MAX_THORNS)


def thorn_drop_groups(theme, inventory, thorns, weeping, first_index):
    """One idea group per thorn, then the squad's extra drops for 年代之刺 summed into a single group."""
    ideas = [IDEAS_PER_THORN] * thorns + [IDEAS_PER_WEEPING_THORN] * weeping
    groups = [
        {
            "index": first_index + number, "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [{"sub": 0, "id": IDEA, "count": count}],
        }
        for number, count in enumerate(ideas)
    ]
    extra = {}
    for fields in held_fields(theme, inventory, EXTRA_DROP):
        if "drop_event_index" in fields and int(fields["drop_event_index"]["value"]) == THORN_DROP_EVENT:
            item_id = fields["id"]["valueStr"]
            extra[item_id] = extra.get(item_id, 0) + int(fields["count"]["value"]) * thorns
    if extra and thorns:
        groups.append({
            "index": first_index + len(ideas), "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [
                {"sub": sub, "id": item_id, "count": count} for sub, (item_id, count) in enumerate(extra.items())
            ],
        })
    return groups
