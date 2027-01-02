"""Spells cast from the shared equipment hand during preparation."""

from . import board, choices, effects, pieces, rounds, shop, wire
from .effects import Effect
from .state import season_table


def cast(run, inst_id, positions):
    """A cast reports all positions, including the spell's temporary tile and direction."""
    game = run["game"]
    item = board.find(game["equips"], inst_id)
    if item is None or item["position"] is None or game["selfChoice"] is not None:
        return
    piece = board.piece_of(item)
    if not piece.magic or not effects.supported(piece.effect_id):
        return
    spells = [row for row in positions if row["chessType"] == wire.ITEM_MAGIC and row["instId"] == inst_id]
    if len(spells) != 1 or not board.on_board(spells[0]) or spells[0]["direction"] not in board.AHEAD:
        return
    tile = spells[0]
    # Keep the previous board if the reported move or the use itself fails. move replaces these three lists.
    before = game["chars"], game["equips"], game["tokens"]
    if not board.move(run, [row for row in positions if row is not tile]):
        return
    item = board.find(game["equips"], inst_id)
    if not any(row["position"] == tile["position"] for row in game["chars"] + game["tokens"]):
        answers = board.fire(run, "use", tile, effects=board.item_effects(None, item))
        if answers and all(answers):
            shop.discard(run, item)
            return
    game["chars"], game["equips"], game["tokens"] = before


def _copy_front(run, effect, tile):
    char = board.ahead(run, tile)
    return char is not None and shop.copy_with_equipment(run, char)


def _challenge(run, effect, tile):
    table = season_table()
    event = effect.params["choice_event"]
    choice = table["effectChoiceInfoDict"][event]
    if choice["choiceType"] != "PERSONAL_CHOOSE":
        return False
    # Local solo pool: matching one-fight challenges only. The choice row supplies no weights.
    closed = table["modeDataDict"][run["modeId"]]["inactiveEnemyKey"].copy()
    units = []
    for unit, info in table["effectInfoDataDict"]:
        if info["effectType"] != choice["effectType"]:
            continue
        buffs = pieces.buffs(unit)
        if len(buffs) != 1 or buffs[0].key != choices.PERFECT_BOUNTY:
            continue
        params = buffs[0].params
        if params.get("round") == 1 and params["enemy_id"] not in closed:
            units.append(unit)
    if len(units) < rounds.EXTRA_CHOICES:
        return False
    picked = effects.draws(run, "challenge").sample(units, rounds.EXTRA_CHOICES)
    run["game"]["selfChoice"] = {"id": event, "units": picked, "personal": True}
    return True


ENTRIES = (
    Effect(id="trap_copy_front_char", use=_copy_front),
    Effect(id="trap_create_self_choice", use=_challenge),
)
