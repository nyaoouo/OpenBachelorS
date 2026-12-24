import json
from fractions import Fraction
from pathlib import Path

from ..const.filepath import CHAR_META_TABLE, RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..user.guide import opening_items


FAVOR_TABLE = RES_EXCEL_DIRPATH + "favor_table.json"
TRUST_SETTINGS_PATH = Path("admin_data/trust_settings.json")


def load_opening_trust_multiplier():
    try:
        settings = json.loads(TRUST_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return Fraction(1)
    return Fraction(str(settings["multiplier"]))


def opening_trust_threshold(percent):
    frames = const_json_loader[FAVOR_TABLE]["favorFrames"]
    return min(
        (row["data"]["favorPoint"] for _, row in frames if row["data"]["percent"] >= percent),
        default=None,
    )


def _alter_groups():
    if CHAR_META_TABLE not in const_json_loader:
        return
    table = const_json_loader[CHAR_META_TABLE]
    if "spCharGroups" in table:
        for _, members in table["spCharGroups"]:
            if len(members) > 1:
                yield tuple(members.copy())


def _alter_group(char_id):
    return next((group for group in _alter_groups() if char_id in group), ())


def inherited_opening_trust(troop, char_id):
    trust = troop["charGroup"]
    return max(
        (trust[member]["favorPoint"] for member in _alter_group(char_id) if member in trust),
        default=0,
    )


def _write_trust(troop, char, points):
    if char["favorPoint"] != points:
        char["favorPoint"] = points
    group = troop["charGroup"]
    char_id = char["charId"]
    if char_id not in group:
        group[char_id] = {"favorPoint": points}
    elif group[char_id]["favorPoint"] != points:
        group[char_id]["favorPoint"] = points


def add_opening_trust(troop, inst_id, amount, *, multiplier=1):
    amount = int(amount * multiplier)
    chars = troop["chars"]
    if amount <= 0 or inst_id not in chars:
        return 0
    char = chars[inst_id]
    group = _alter_group(char["charId"])
    members = [member for _, member in opening_items(chars) if member["charId"] in group] if group else [char]
    before = max(member["favorPoint"] for member in members)
    after = min(const_json_loader[FAVOR_TABLE]["maxFavor"], before + amount)
    for member in members:
        _write_trust(troop, member, after)
    return max(0, after - before)


def merge_opening_alter_trust(troop):
    owned = {char["charId"]: char for _, char in opening_items(troop["chars"])}
    cap = const_json_loader[FAVOR_TABLE]["maxFavor"]
    for group in _alter_groups():
        members = [owned[char_id] for char_id in group if char_id in owned]
        if len(members) < 2:
            continue
        # Before this migration, each form earned points independently.
        total = min(cap, sum(member["favorPoint"] for member in members))
        for member in members:
            _write_trust(troop, member, total)
