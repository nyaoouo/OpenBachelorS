"""Project a solo edition onto the permanent client's version schema."""
from copy import deepcopy

from ...util.const_json_loader import const_json_loader
from .state import RULES_DATA, SEASON


def solo(pins, local, *, base, version, title):
    table = deepcopy(pins["activity"]["AUTOCHESS"][SEASON][base])
    descriptor = dict(pins["autoChessData"]["versionInfoDict"][base])
    descriptor.update(versionId=version, seasonName=title, enrollId=None, contentType="BASIC")
    table.update(local["table"])
    # The shop logo of the base names the current season; the client hides an empty one.
    table["constData"]["permShopLogoId"] = ""
    table["constData"].update(local["constants"])
    modes = table["modeDataDict"]
    for mode in modes.values():
        if mode["modeType"] == "SINGLE":
            # The client always draws the button of the fast level. An edition has none and offers its solo levels there.
            mode["groupList"] = ["GROUP_SINGLE", "GROUP_FAST"]
    for group, row in table["modeGroupDataDict"].items():
        row["modeIds"] = [key for key, mode in modes.items() if group in mode["groupList"]]
    ids = set()
    for collection in ("charChessDataDict", "trapChessDataDict"):
        for key, piece in table[collection].items():
            if piece["chessId"] != key or piece["identifier"] in ids:
                raise ValueError(f"Invalid piece identity {key}")
            ids.add(piece["identifier"])
    rules = const_json_loader[RULES_DATA][base].copy()
    rules.update(local["rules"])
    return table, rules, descriptor
