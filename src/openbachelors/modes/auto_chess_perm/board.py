"""act3autochess 卫戍协议:规程: the pieces of a game, where they are, their bonds, and the effects in force.

A piece is a row of game["chars"] or game["equips"]. Its position is `row << 16 | column` on the board, 0, -1, -2
and so on in its hand, None for a worn item and for a piece that waits for a free place in a full hand.
"""

from . import pieces
from .effects import EFFECTS, TRAITS, Active
from .state import season_table
from .wire import ITEM_CHAR, ITEM_EQUIP, ITEM_MAGIC, ITEM_TOKEN


OPERATOR_HAND, ITEM_HAND = "maxDeckChessCnt", "maxDeckEquipmentChessCnt"
# SharedConsts.Direction: the step (row, column) to the tile in front.
AHEAD = {0: (1, 0), 1: (0, 1), 2: (-1, 0), 3: (0, -1)}
MAX_LAYERS = 999
# The other `conditionkey` of a trait asks for its operator on the board alone.
SAME_ROW = "character_same_row"


def constant(name):
    return season_table()["constData"][name]


def piece_of(row):
    return pieces.catalog()[row["chessIdentifier"]]


def new_inst(run, count=1):
    """The first of `count` instance ids that were never used in this game."""
    first = run["game"]["nextInst"]
    run["game"]["nextInst"] += count
    return first


def find(rows, inst_id):
    return next((row for row in rows if row["instId"] == inst_id), None)


def on_board(char):
    return char["position"] is not None and char["position"] > 0


def fielded(run):
    """The operators on the board by column, then row."""
    chars = [char for char in run["game"]["chars"] if on_board(char)]
    return sorted(chars, key=lambda char: (char["position"] & 0xFFFF, char["position"] >> 16))


def in_hand(run):
    """The operators in the hand, by place."""
    chars = [char for char in run["game"]["chars"] if char["position"] is not None and char["position"] <= 0]
    return sorted(chars, key=lambda char: -char["position"])


def ahead(run, char, steps=1):
    """The operator `steps` tiles in front of one on the board, behind it for negative steps, or None."""
    row, column = AHEAD[char["direction"]]
    spot = char["position"] + steps * ((row << 16) + column)
    return next((other for other in run["game"]["chars"] if on_board(other) and other["position"] == spot), None)


def wearer(run, item):
    return next((char for char in run["game"]["chars"] if item["instId"] in char["equipInstIds"]), None)


def worn(run, char):
    return [find(run["game"]["equips"], inst_id) for inst_id in char["equipInstIds"]]


def free_places(run, items=False):
    rows = run["game"]["equips" if items else "chars"]
    held = {row["position"] for row in rows}
    return [spot for spot in range(0, -constant(ITEM_HAND if items else OPERATOR_HAND), -1) if spot not in held]


def tidy(run):
    """Give waiting pieces the places that became free; True when one moved."""
    moved = False
    for items, rows in ((False, run["game"]["chars"]), (True, run["game"]["equips"])):
        for row in rows:
            if row["position"] is None and not (items and wearer(run, row)):
                places = free_places(run, items)
                if not places:
                    break
                row["position"], moved = places[0], True
    return moved


def add(run, identifier, position=None, direction=0):
    """A new row for a piece, waiting for a place unless it has one."""
    piece = pieces.catalog()[identifier]
    row = {"instId": new_inst(run), "chessIdentifier": identifier, "position": position}
    if not piece.is_item:
        row.update(direction=direction, equipInstIds=[], soldPrice=piece.sold_price, bondMaxAdd=0)
    run["game"]["equips" if piece.is_item else "chars"].append(row)
    return row


def remove(run, row):
    """Take a piece away; the items of an operator go back to the hand."""
    game = run["game"]
    if "equipInstIds" in row:
        game["chars"].remove(row)
        game["tokens"] = [token for token in game["tokens"] if token["instId"] != row["instId"]]
    else:
        char = wearer(run, row)
        if char is not None:
            char["equipInstIds"].remove(row["instId"])
        game["equips"].remove(row)
    drop_marks(run, row["instId"])


def merge(run, rows, identifier):
    """Put `identifier` in the place of the pieces `rows`, an operator on the foremost of their tiles."""
    keep = max(rows, key=lambda row: float("-inf") if row["position"] is None else row["position"])
    place = (keep["position"], keep["direction"]) if "direction" in keep else (None, 0)
    for row in rows:
        remove(run, row)
    return add(run, identifier, *place)


def move(run, rows):
    """Take over the places the client reports, unless two pieces share one or too many operators stand."""
    game = run["game"]
    chars = {char["instId"]: dict(char) for char in game["chars"]}
    equips = {item["instId"]: dict(item) for item in game["equips"]}
    for row in rows:
        if row["chessType"] == ITEM_CHAR and row["instId"] in chars:
            chars[row["instId"]].update(position=row["position"], direction=row["direction"])
        elif row["chessType"] in (ITEM_EQUIP, ITEM_MAGIC) and row["instId"] in equips and not wearer(run, row):
            equips[row["instId"]]["position"] = row["position"]
    for moved in (chars, equips):
        spots = [row["position"] for row in moved.values() if row["position"] is not None]
        if len(set(spots)) < len(spots):
            return False
    if sum(map(on_board, chars.values())) > game["maxDeployment"] or any(map(on_board, equips.values())):
        return False
    game["chars"], game["equips"] = list(chars.values()), list(equips.values())
    # The client places the tokens of an operator itself and names them by the operator's id.
    game["tokens"] = [
        row for row in rows
        if row["chessType"] == ITEM_TOKEN and row["instId"] in chars and on_board(chars[row["instId"]])
    ]
    return True


# Bonds

def bonds_in_play(run):
    mode = season_table()["modeDataDict"][run["modeId"]]
    return [bond for bond in mode["activeBondIdList"].copy() if bond not in run["bannedBonds"]]


def bonds_of(run, row):
    """The bonds of an operator, with the one a worn item turns it to."""
    piece = piece_of(row)
    bonds = list(run["ownBonds"].get(str(piece.base), piece.bonds))
    items = [piece_of(item) for item in worn(run, row)]
    if any(item.turns_bond for item in items):
        bonds += [item.gives_bond for item in items if item.gives_bond and not item.turns_bond]
    return list(dict.fromkeys(bonds))


def _members(run, bond):
    """How many operators count for a bond."""
    info = season_table()["bondInfoDict"][bond]
    chars = fielded(run)
    if info["activeConditionTemplate"] == "count_threshold_upward_golden":
        return sum(piece_of(char).golden for char in chars)
    if info["activeCondition"] == "BOARD_AND_DECK":
        chars += in_hand(run)
    return len({piece_of(char).base for char in chars if bond in bonds_of(run, char)})


def _is_active(bond, count):
    info = season_table()["bondInfoDict"][bond]
    if info["activeConditionTemplate"] == "count_threshold_downward":
        # Lost when as many as the last parameter stand there: "在场2名及以上时失效".
        return info["activeCount"] <= count < int(info["activeParamList"].copy()[-1])
    return count >= info["activeCount"]


def bond_counts(run):
    """{bond: (operators that count for it, whether it is active)} of the bonds in play."""
    counts = {bond: _members(run, bond) for bond in bonds_in_play(run)}
    active = {bond for bond, count in counts.items() if _is_active(bond, count)}
    effects = [effect for bond in counts if bond in active for effect in _rows(_bond_effect(run, bond))]
    for effect in effects:
        entry = EFFECTS.get(effect.key)
        if entry is not None and entry.bond_count is not None:
            counts = {bond: entry.bond_count(run, effect, bond, count) for bond, count in counts.items()}
    return {bond: (count, _is_active(bond, count)) for bond, count in counts.items()}


def active_bonds(run):
    return [bond for bond, (_, active) in bond_counts(run).items() if active]


def add_layers(run, bonds, count, *, temporary=False, only_active=False):
    """Raise the layers of these bonds; `only_active` leaves out the ones that are not active."""
    game = run["game"]
    table, active = season_table()["bondInfoDict"], active_bonds(run) if only_active else None
    for bond in bonds:
        if table[bond]["noStack"] or bond not in bonds_in_play(run) or (only_active and bond not in active):
            continue
        layers = game["tempLayers" if temporary else "layers"]
        before = layers.get(bond, 0)
        after = layers[bond] = min(before + count, MAX_LAYERS)
        if not temporary and after > before:
            game["stats"]["maxLayers"][bond] = max(after, game["stats"]["maxLayers"].get(bond, 0))
            fire(run, "layers", bond, before, after)


# Marks and effects shown to the client

BOND_MARK, BAND_MARK, TRAIT_MARK, ITEM_MARK, SHOP_MARK = range(5)


def set_mark(run, inst_id, kind, tag, *values):
    """A counter the client shows at a piece or in a text: `tag` is the showTag of the effect or trait, the values
    are the present number and the one to reach. `kind` is one of the *_MARK constants."""
    marks = [mark for mark in run["game"]["marks"] if (mark["instId"], mark["tag"]) != (inst_id, tag)]
    run["game"]["marks"] = [*marks, {"instId": inst_id, "instType": kind, "tag": tag, "values": list(values)}]


def drop_marks(run, inst_id):
    game = run["game"]
    game["marks"] = [mark for mark in game["marks"] if mark["instId"] != inst_id]


def shown_counts(run):
    """The counters in the texts of operators, items and goods. The client finds them by kind and by instance id, or by
    slot for goods, and shows -1 where one is missing."""
    game = run["game"]
    goods = game["offers"][0]["goods"] if game["offers"] else game["goods"]
    rows = [(TRAIT_MARK, char["instId"], char) for char in game["chars"]]
    rows += [(ITEM_MARK, item["instId"], item) for item in game["equips"]]
    rows += [(SHOP_MARK, good["slotId"], good) for good in goods]
    marks = []
    for mark, inst_id, row in rows:
        piece = piece_of(row)
        hooks = [(TRAITS.get(trait.kind), (piece, trait)) for trait in piece.traits]
        hooks += [(EFFECTS.get(effect.key), (effect,)) for effect in _rows(piece.effect_id, item=row)]
        for entry, args in hooks:
            value = entry.shown(run, *args) if entry is not None and entry.shown is not None else None
            if value is not None:
                marks.append({"instId": inst_id, "instType": mark, "tag": "single", "values": [value]})
                break
    return marks


def add_special_effect(run, effect_id, param=0, *, once=False):
    """An effect the client applies in fights; `param` is the operator or tile it is meant for, `once` ends it after
    the next fight."""
    run["game"]["specialEffects"].append({"effectId": effect_id, "param": param, "once": once})


# Effects in force

def _bond_effect(run, bond):
    """The effect of a bond, or the one the strategy puts in its place."""
    effect_id = season_table()["bondInfoDict"][bond]["effectId"]
    for buff in pieces.buffs(run["game"]["skill"]["skillId"]):
        if buff.key == "auto_chess_effect_replace" and effect_id in buff.params:
            return buff.params[effect_id]
    return effect_id


def _rows(effect_id, **source):
    return [Active(effect_id, buff.key, buff.params, **source) for buff in pieces.buffs(effect_id)]


def item_effects(char, item):
    return _rows(piece_of(item).effect_id, char=char, item=item)


def in_force(run):
    """Every effect in force: the strategy, the active bonds, the items worn on the board and in the hand, extras."""
    effects = _rows(run["game"]["skill"]["skillId"])
    for bond in active_bonds(run):
        effects += _rows(_bond_effect(run, bond), bond=bond)
    for char in fielded(run) + in_hand(run):
        for item in worn(run, char):
            effects += item_effects(char, item)
    for extra in run["game"]["extras"]:
        effects += _rows(extra["effectId"], extra=extra)
    return effects


def fire(run, moment, *args, effects=None):
    """Call a hook of `Effect` for the effects in force, or for `effects` alone; returns the answers."""
    answers = []
    for effect in in_force(run) if effects is None else effects:
        entry = EFFECTS.get(effect.key)
        hook = getattr(entry, moment) if entry is not None else None
        if hook is not None:
            answers.append(hook(run, effect, *args))
    return answers


def fold(run, moment, value, *args):
    """Pass `value` through a hook of `Effect` that returns it changed."""
    for effect in in_force(run):
        entry = EFFECTS.get(effect.key)
        hook = getattr(entry, moment) if entry is not None else None
        if hook is not None:
            value = hook(run, effect, *args, value)
    return value


def _condition_holds(run, char, trait):
    condition = trait.params.get("conditionkey")
    if condition is None:
        return True
    if not on_board(char):
        return False
    if condition == SAME_ROW:
        row = char["position"] >> 16
        return sum(other["position"] >> 16 == row for other in fielded(run)) >= trait.params["check_count"]
    return True


def fire_traits(run, event, chars=None):
    """Fire the traits of `event` of these operators, by default of all: the board first, then the hand."""
    for char in fielded(run) + in_hand(run) if chars is None else chars:
        if chars is None and char not in run["game"]["chars"]:
            continue
        for trait in piece_of(char).traits:
            kind = TRAITS.get(trait.kind) if trait.event == event else None
            if kind is None or kind.fire is None or not _condition_holds(run, char, trait):
                continue
            for _ in range(fold(run, "trait_times", 1, char, event)):
                kind.fire(run, char, trait)
