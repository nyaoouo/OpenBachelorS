"""One-click graduation: each module brings its own part of an account to the finished state."""
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass

from .const.filepath import ITEM_TABLE
from .registry import Entry, Registry
from .util.const_json_loader import ConstJson, ConstJsonLike, const_json_loader


@dataclass(frozen=True, kw_only=True)
class Graduation(Entry):
    """What a module does when the admin graduates an account; it only raises, and a second run changes nothing."""

    name: str  # in the admin page
    note: str = ""  # behind the info icon of the page
    # before `graduated`, after the entries before it: (player_data) -> False leaves the account as it is and reports it
    opened: Callable[[object], bool] | None = None
    # the admin graduates the account: (player_data, timestamp)
    graduated: Callable[[object, int], None]


def _entries():
    # In call order: missions are judged by what the player did himself, stages open the modes, operators come before
    # their growth, medals see what the others reached.
    from .building import graduation as building
    from .campaign_v2 import graduation as campaign_v2
    from .char_build import graduation as char_build
    from .crisis_v2 import graduation as crisis_v2
    from .medals import graduation as medals
    from .mission import graduation as mission
    from .modes.auto_chess_perm import graduation as auto_chess_perm
    from .modes.rlv2 import graduation as rlv2
    from .modes.sandbox_perm import graduation as sandbox_perm
    from .quest import graduation as quest
    from .recal_rune import graduation as recal_rune
    from .retro import graduation as retro
    from .special_operator import graduation as special_operator
    from .storyreview import graduation as storyreview
    from .tower import graduation as tower
    from .user import graduation as user

    status, cosmetics = user.ENTRIES
    mainline, enemy_handbook = quest.ENTRIES
    return (
        mission.ENTRY,
        status,
        mainline,
        retro.ENTRY,
        campaign_v2.ENTRY,
        *char_build.ENTRIES,
        special_operator.ENTRY,
        building.ENTRY,
        cosmetics,
        rlv2.ENTRY,
        sandbox_perm.ENTRY,
        tower.ENTRY,
        crisis_v2.ENTRY,
        recal_rune.ENTRY,
        auto_chess_perm.ENTRY,
        storyreview.ENTRY,
        enemy_handbook,
        medals.ENTRY,
    )


GRADUATIONS: Registry[Graduation] = Registry("graduation", _entries)


def graduate(player_data, ids, timestamp):
    """Run the chosen entries, all of them for None; the reply names those the account has not opened yet."""
    chosen = {entry.id for entry in GRADUATIONS} if ids is None else set(ids)
    if not chosen or any(GRADUATIONS.get(entry_id) is None for entry_id in chosen):
        raise ValueError("请选择要毕业的功能。")
    result = {"done": [], "locked": []}
    for entry in GRADUATIONS:
        if entry.id not in chosen:
            continue
        if entry.opened is not None and not entry.opened(player_data):
            result["locked"].append(entry.id)
            continue
        entry.graduated(player_data, timestamp)
        result["done"].append(entry.id)
    return result


def raise_rows(own, finished, timestamp, *, ready=None):
    """Raise saved rows to the finished ones and never lower them; dates that are set stay.

    A row with a lower `state` takes all fields of the finished row. `ready(row)` keeps a row the player can still claim.
    """
    for key, value in finished.items():
        current = own[key] if key in own else None
        if current is None:
            if value is not None or key not in own:
                own[key] = deepcopy(value)
        elif isinstance(value, dict):
            if not isinstance(current, ConstJsonLike) or (ready is not None and ready(current)):
                continue
            if type(value.get("state")) is int and "state" in current and type(current["state"]) is int:
                if current["state"] < value["state"]:
                    for field, item in value.items():
                        current[field] = deepcopy(item)
            else:
                raise_rows(current, value, timestamp, ready=ready)
        elif isinstance(value, list):
            if isinstance(current, ConstJson):
                rows = current.copy()
                missing = [item for item in value if item not in rows]
                if missing and (not rows or all(isinstance(item, str) for item in rows + value)):
                    own[key] = rows + deepcopy(missing)
        elif isinstance(value, int | float) and isinstance(current, int | float):
            if value > current and not (value == timestamp and current > 0):
                own[key] = value


def keep_unique(player_data, rewards, timestamp):
    """Give what an account gets only once from the rewards of a skipped step; amounts are not paid."""
    # Imported here: content modules import this file, and the reward code imports them.
    from .retro.rewards import grant_retro_reward
    from .special_operator.nodes import operator_obtained
    from .user.profile_cosmetics import COSMETIC_TYPES
    from .user.template import add_opening_operator
    from .util.helper import get_char_num_id

    operators = {"CHAR", "ACTIVITY_POTENTIAL"}
    unique = COSMETIC_TYPES | operators | {
        "CHAR_SKIN", "FURN", "UNI_COLLECTION", "STICKER", "MAGAZINE_LEAF", "CHARM", "PLOT_ITEM", "ET_STAGE",
        "VOUCHER_FULL_POTENTIAL",
    }
    for reward in rewards:
        kind = reward["type"]
        if kind not in unique:
            continue
        char_id = reward["id"]
        if kind == "ACTIVITY_POTENTIAL":
            char_id = const_json_loader[ITEM_TABLE]["activityPotentialCharacters"][char_id]["charId"]
        if kind in operators and str(get_char_num_id(char_id)) not in player_data["troop"]["chars"]:
            add_opening_operator(player_data, char_id, timestamp)
            operator_obtained(player_data, char_id)
        elif kind != "CHAR":
            grant_retro_reward(player_data, reward, [], timestamp)
