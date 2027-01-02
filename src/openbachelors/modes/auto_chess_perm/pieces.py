"""act3autochess 卫戍协议:规程: operators and items as the tables describe them, found by `chessIdentifier`."""

from functools import cache
from typing import NamedTuple

from ...const.filepath import CHARACTER_TABLE
from ...resource.stock_base import base_version
from ...util.const_json_loader import const_json_loader
from .state import common_table, current_version, season_table


TOP_TIER = 6


class Trait(NamedTuple):
    id: str
    event: str
    kind: str
    params: dict


class Buff(NamedTuple):
    key: str
    params: dict


class Piece(NamedTuple):
    chess_id: str
    is_item: bool
    # The tier 1 to 6; a merged piece has the tier of its parts.
    tier: int
    golden: bool
    base: int  # identifier of the unmerged piece
    merged: int | None  # identifier of the merged piece
    merge_count: int
    copies: int  # what it takes from the stock
    price: int
    sold_price: int
    bonds: tuple = ()
    traits: tuple = ()
    slots: int = 0
    effect_id: str | None = None
    instant: bool = False  # an item that is used up when an operator takes it
    gives_bond: str | None = None
    turns_bond: bool = False  # its wearer joins the bond of the other item
    fuses_with: int | None = None
    fuses_to: int | None = None
    magic: bool = False


def params(blackboard):
    """{key: value} of a blackboard, whole numbers as int."""
    result = {}
    for row in blackboard or ():
        value = row["value"] if row["valueStr"] is None else row["valueStr"]
        result[row["key"]] = int(value) if isinstance(value, float) and value.is_integer() else value
    return result


def _operators(season):
    chess, shop = season["charChessDataDict"].copy(), season["charShopChessDatas"].copy()
    traits, prices = season["garrisonDataDict"].copy(), season["shopCharChessInfoData"].copy()
    for base_id, row in shop.items():
        base = chess[base_id]
        for chess_id in (base_id, row["goldenChessId"]):
            own = chess[chess_id]
            price = next(
                info for info in prices[str(row["chessLevel"])] if info["isGolden"] == own["isGolden"]
            )
            yield own["identifier"], Piece(
                chess_id, False, row["chessLevel"], own["isGolden"], base["identifier"],
                None if own["isGolden"] else chess[row["goldenChessId"]]["identifier"], own["upgradeNum"],
                base["upgradeNum"] if own["isGolden"] else 1, price["purchasePrice"], price["chessSoldPrice"],
                bonds=tuple(own["bondIds"]), slots=own["equipSlotNum"], traits=tuple(
                    Trait(key, traits[key]["eventType"], traits[key]["effectType"], params(traits[key]["blackboard"]))
                    for key in own["garrisonIds"] or ()
                ),
            )


def _items(season):
    traps, shop = season["trapChessDataDict"].copy(), season["trapShopChessDatas"].copy()
    for base_id, row in shop.items():
        base = traps[base_id]
        for chess_id in filter(None, (base_id, row["goldenItemId"])):
            own = traps[chess_id]
            merged = chess_id != base_id
            yield own["identifier"], Piece(
                chess_id, True, row["itemLevel"], own["isGolden"], base["identifier"],
                traps[base["upgradeChessId"]]["identifier"] if base["upgradeChessId"] and not merged else None,
                own["upgradeNum"], base["upgradeNum"] if merged else 1, own["purchasePrice"], 0,
                effect_id=own["effectId"], instant=own["trapDuration"] == 0, gives_bond=own["giveBondId"],
                turns_bond=own["canGiveBond"],
                fuses_with=traps[own["fuseWith"]]["identifier"] if own["canFuse"] else None,
                fuses_to=traps[own["fuseResult"]]["identifier"] if own["canFuse"] else None,
                magic=own["itemType"] == "MAGIC",
            )


@cache
def _tables(resources, version):
    season = season_table()
    pieces = {**dict(_operators(season)), **dict(_items(season))}
    buffs = {
        effect_id: tuple(Buff(row["key"], params(row["blackboard"])) for row in rows)
        for effect_id, rows in season["effectBuffInfoDataDict"].copy().items()
    }
    return pieces, buffs, {piece.chess_id: identifier for identifier, piece in pieces.items()}


def catalog():
    """{chessIdentifier: Piece} of the season."""
    return _tables(base_version(), current_version())[0]


def buffs(effect_id):
    """The rows an effect id stands for."""
    return _tables(base_version(), current_version())[1].get(effect_id, ())


def identifier_of(chess_id):
    return _tables(base_version(), current_version())[2][chess_id]


def shop_pieces():
    """(identifier, piece) of the unmerged operators the shop may sell, those of the player apart, and the items."""
    season = season_table()
    for group, hidden in (("charShopChessDatas", "isHidden"), ("trapShopChessDatas", "hideInShop")):
        for chess_id, row in season[group]:
            if not row[hidden] and not ("chessType" in row and row["chessType"] == "DIY"):
                identifier = identifier_of(chess_id)
                yield identifier, catalog()[identifier]


def own_bonds(char_id):
    """The core bonds of an own operator by its powers, as the client reads them; without any the fallback bond."""
    char = const_json_loader[CHARACTER_TABLE][char_id]
    info, active = common_table()["bondInfoDict"].copy(), season_table()["bondInfoDict"]
    powers = [
        power["teamId"] or power["groupId"] or power["nationId"]
        for power in (char["mainPower"].copy(), *(char["subPower"].copy() if char["subPower"] else ()))
    ]
    bonds = [bond for power in powers for bond in info if bond in active and power in info[bond]["powerIdList"]]
    return list(dict.fromkeys(bonds)) or [season_table()["constData"]["fallbackBondId"]]
