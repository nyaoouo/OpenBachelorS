"""Removal of an operator who left the roster from the places where 生息演算 keeps bare roster numbers."""


# (parent, field) of the lists of numbers and of the objects keyed by them.
NUMBERS = {
    ("troop", "usedChar"), ("troop", "food"), ("rune", "char"), ("supply", "char"),
    ("defend", "sub"), ("defend", "mainIds"), ("defend", "otherIds"),
}
# Fields that hold them wherever they stand.
NUMBER_FIELDS = ("charList", "parentUsedChar", "usedDays")
# The saved states of 沙中之火. Those of 沙洲遗闻 number the crew of the expedition instead.
STATE_PREFIX = "opening_reclamation_v2"


def _without(numbers, inst_id):
    return [number for number in numbers if str(number) != inst_id]


def forget_operator(value, inst_id, parent=None):
    """Edit saved themes and their snapshots in place."""
    if isinstance(value, list):
        for child in value:
            forget_operator(child, inst_id, parent)
        return
    if not isinstance(value, dict):
        return
    for key, child in value.items():
        if key == "current":
            # A running expedition of 沙洲遗闻 numbers its crew from 1; only the posts name the roster.
            posts = child["troop"].get("defend") if child and "troop" in child else None
            forget_operator(posts, inst_id, "defend")
            continue
        if (parent, key) in NUMBERS or key in NUMBER_FIELDS:
            if isinstance(child, dict):
                child.pop(inst_id, None)
            elif isinstance(child, list):
                value[key] = _without(child, inst_id)
        elif (parent, key) == ("defend", "main") and str(child) == inst_id:
            value[key] = -1
        elif (parent, key) == ("mission", "squad") and isinstance(child, list):
            # The daily report lists the numbers of each expedition without a row around them.
            value[key] = [_without(row, inst_id) if isinstance(row, list) else row for row in child]
        forget_operator(value[key], inst_id, key)
    if parent == "supply" and value.get("char") == []:
        value["enable"] = False


def is_roster_state(key):
    return key.startswith(STATE_PREFIX)


def forget_in_profile(deltas, extra, inst_id):
    for delta in deltas:
        forget_operator(delta.get("sandboxPerm"), inst_id)
    for key, state in extra.items():
        if is_roster_state(key):
            forget_operator(state, inst_id)
