"""Private letters: once an operator's letter is out, the client's potential page takes the letter only, not the tokens."""
from ..const.filepath import CHARACTER_TABLE, ITEM_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id


def _letters(timestamp):
    """(operator, token, letter) of every letter that is out."""
    operators = const_json_loader[CHARACTER_TABLE]
    for char_id, letter in const_json_loader[ITEM_TABLE]["fullPotentialCharacters"]:
        if 0 < letter["ts"] <= timestamp and char_id in operators:
            yield char_id, operators[char_id]["potentialItemId"], letter["itemId"]


def token_letter(token_id, timestamp):
    """The letter to offer in place of this token, None while the token itself can be used."""
    return next((letter for _, token, letter in _letters(timestamp) if token == token_id), None)


def _gap(player_data, char_id):
    """The potential levels an operator lacks; one not owned lacks them all."""
    levels = const_json_loader[CHARACTER_TABLE][char_id]["maxPotentialLevel"]
    inst_id, chars = str(get_char_num_id(char_id)), player_data["troop"]["chars"]
    return levels - chars[inst_id]["potentialRank"] if inst_id in chars else levels


def letter_gap(player_data, letter_id):
    vouchers = const_json_loader[ITEM_TABLE]["fullPotentialCharacters"]
    return _gap(player_data, next(char_id for char_id, letter in vouchers if letter["itemId"] == letter_id))


def exchange_tokens(player_data, timestamp):
    """Turn the tokens of an operator into its letter once they are enough for full potential."""
    inventory, chars = player_data["inventory"], player_data["troop"]["chars"]
    for char_id, token, letter in _letters(timestamp):
        held = inventory[token] if token in inventory else 0
        if not held or str(get_char_num_id(char_id)) not in chars or (letter in inventory and inventory[letter] > 0):
            continue
        needed = _gap(player_data, char_id)
        if 0 < needed <= held:
            inventory[token] = held - needed
            inventory[letter] = 1
