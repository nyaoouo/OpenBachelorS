"""Experience of special operators, on their own table and without LMD."""
from ..const.filepath import CHARACTER_TABLE, SPECIAL_OPERATOR_DATA
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from ..char_build.upgrade import update_operator_skills_and_skin
from . import is_special_operator, table


def score_experience(score):
    return score * const_json_loader[SPECIAL_OPERATOR_DATA]["expPerScore"]


def add_experience(char, amount):
    """Add mode experience up to the level cap of the elite phase; the rest is lost."""
    phase = char["evolvePhase"]
    need = table()["operatorDetailData"][char["charId"]]["specialOperatorExpMap"][phase]
    cap = const_json_loader[CHARACTER_TABLE][char["charId"]]["phases"][phase]["maxLevel"]
    level, exp = char["level"], char["exp"] + amount
    while level < cap and exp >= need[level - 1]:
        exp -= need[level - 1]
        level += 1
    if level >= cap:
        exp = 0
    if exp != char["exp"]:
        char["exp"] = exp
    if level != char["level"]:
        char["level"] = level
        update_operator_skills_and_skin(char)


def is_full(char):
    """Whether the operator is at the cap of the last elite phase."""
    phases = const_json_loader[CHARACTER_TABLE][char["charId"]]["phases"]
    return char["evolvePhase"] == len(phases) - 1 and char["level"] >= phases[len(phases) - 1]["maxLevel"]


def pinned_operator(player_data):
    """The owned special operator the weekly experience goes to, else None."""
    mission = player_data["mission"]
    char_id = mission["pinnedSpecialOperator"] if "pinnedSpecialOperator" in mission else None
    if not char_id or not is_special_operator(char_id):
        return None
    chars = player_data["troop"]["chars"]
    inst_id = str(get_char_num_id(char_id))
    return chars[inst_id] if inst_id in chars else None
