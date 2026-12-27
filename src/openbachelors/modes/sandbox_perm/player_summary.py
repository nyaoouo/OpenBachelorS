"""sandboxPerm 生息演算: item tallies shared by the review pages."""
from ...const.filepath import SANDBOX_PERM_TABLE
from ...util.const_json_loader import const_json_loader


def count_item(records, key, item, count):
    counts = records.setdefault(key, {})
    counts[item] = counts.get(item, 0) + count


def favorite_items(counts, limit=1):
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    known = sorted((key for key in counts if key in items), key=counts.get, reverse=True)
    return [{"id": key, "name": items[key]["itemName"], "value": counts[key]} for key in known[:limit]]
