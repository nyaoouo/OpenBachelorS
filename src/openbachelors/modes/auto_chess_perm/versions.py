"""Resolve local solo rules against a newly published version of the season."""

from collections import defaultdict

from ...const.filepath import ACTIVITY_TABLE, DISPLAY_META_TABLE, ITEM_TABLE, SKIN_TABLE, STAGE_TABLE
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import ConstJson, const_json_loader
from .state import SEASON, saved, season_table


def _roster(table, rules, roster, missing):
    # Shop slots move between versions. The same slot once changed from Astgenne to Andreana.
    aliases = {}
    for kind, name in (("chess", "charShopChessDatas"), ("item", "trapShopChessDatas")):
        approved = roster[kind]
        slots = table[name]
        identities = set(approved.values())
        active = {}
        for key, row in list(slots.items()):
            identity = row["trapId"] if kind == "item" else row["tmplId"] or row["charId"] or key
            if key not in approved or identity not in identities:
                missing[kind].add(key)
                del slots[key]
            else:
                active[identity] = key
        for key, identity in approved.items():
            if identity in active:
                aliases[key] = active[identity]
            else:
                missing[kind].add(key)
    for row in rules["pools"].values():
        if "weights" in row:
            row["weights"] = {aliases[k]: w for k, w in row["weights"].items() if k in aliases}
    rules["itemStockOf"] = {aliases[k]: v for k, v in rules["itemStockOf"].items() if k in aliases}
    rules["unsoldItems"] = [aliases[k] for k in rules["unsoldItems"] if k in aliases]
    for pool in rules["extraPools"].values():
        if "items" in pool:
            pool["items"] = {aliases[k]: w for k, w in pool["items"].items() if k in aliases}
    for kind, name in (
        ("bond", "bondInfoDict"), ("band", "bandDataListDict"), ("mode", "modeDataDict"),
        ("stage", "stageDatasDict"), ("boss", "bossInfoDict"),
    ):
        rows = table[name]
        missing[kind].update(set(roster[kind]) ^ rows.keys())
        for key in rows.keys() - set(roster[kind]):
            del rows[key]


def _pieces(table, rules, missing):
    chars, items = table["charChessDataDict"], table["trapChessDataDict"]
    operators, equipment = table["charShopChessDatas"], table["trapShopChessDatas"]
    bonds, traits = table["bondInfoDict"], table["garrisonDataDict"]
    for key, row in list(operators.items()):
        pair = key, row["goldenChessId"]
        prices = table["shopCharChessInfoData"].get(str(row["chessLevel"]), [])
        if not all(k in chars for k in pair) or len(prices) < 2 or row["chessLevel"] > len(rules["chessStock"]):
            missing["chess"].add(key)
            del operators[key]
            continue
        for k in pair:
            piece = chars[k]
            for field, index, kind in (("bondIds", bonds, "bond"), ("garrisonIds", traits, "trait")):
                ids = piece[field] or []
                missing[kind].update(set(ids) - index.keys())
                piece[field] = [i for i in ids if i in index]

    def available(k):
        item = items.get(k)
        return item and item["effectId"] in table["effectBuffInfoDataDict"] and (
            not item["giveBondId"] or item["giveBondId"] in bonds
        )

    for key, row in list(equipment.items()):
        if not available(key) or row["itemLevel"] > len(rules["itemStock"]):
            missing["item"].add(key)
            del equipment[key]
        elif row["goldenItemId"] and not available(row["goldenItemId"]):
            missing["item"].add(row["goldenItemId"])
            row["goldenItemId"] = items[key]["upgradeChessId"] = None
    item_ids = set(equipment) | {row["goldenItemId"] for row in equipment.values() if row["goldenItemId"]}
    for key in item_ids:
        row = items[key]
        if row["canFuse"] and not {row["fuseWith"], row["fuseResult"]} <= item_ids:
            row["canFuse"] = False
            missing["item"].add(key)
    for key in list(rules["itemStockOf"]):
        if key not in equipment:
            missing["item"].add(key)
            del rules["itemStockOf"][key]
    missing["item"].update(set(rules["unsoldItems"]) - equipment.keys())
    rules["unsoldItems"] = [k for k in rules["unsoldItems"] if k in equipment]
    return item_ids | set(operators) | {r["goldenChessId"] for r in operators.values()}


def _pools(table, rules, ids, missing):
    pools = rules["pools"]
    for pool in pools.values():
        if "weights" in pool:
            missing["pool"].update(set(pool["weights"]) - ids)
            pool["weights"] = {k: w for k, w in pool["weights"].items() if k in ids}

    def fits(row):
        for entry in row["blackboard"] or ():
            key, value = entry["key"], entry["valueStr"]
            if not value:
                continue
            if value.startswith("pool_") and value not in pools:
                missing["pool"].add(value)
                return False
            if key == "chess" and value not in ids:
                missing["chess"].add(value)
                return False
            if key in ("bond", "bond2", "bond_list") and value != "SELF":
                absent = set(value.split(",")) - table["bondInfoDict"].keys()
                if absent:
                    missing["bond"].update(absent)
                    return False
        return True

    traits = {k for k, row in table["garrisonDataDict"].items() if fits(row)}
    for piece in table["charChessDataDict"].values():
        piece["garrisonIds"] = [k for k in piece["garrisonIds"] or () if k in traits]
    for key, rows in list(table["effectBuffInfoDataDict"].items()):
        if key not in table["effectInfoDataDict"] or not all(fits(row) for row in rows):
            del table["effectBuffInfoDataDict"][key]
            missing["effect"].add(key)


def _modes(common, table, rules, missing):
    bonds = table["bondInfoDict"]
    modes = table["modeDataDict"]
    starters = [band for k, band in table["bandDataListDict"].items() if not common["bandDataDict"][k]["conditionType"]]
    for key, mode in list(modes.items()):
        for field in ("activeBondIdList", "inactiveBondIdList"):
            mode[field] = [bond for bond in mode[field] or () if bond in bonds]
        if mode["modeType"] != "SINGLE":
            continue
        battles = table["battleDataDict"].get(key, {})
        bosses = [r for rows in battles.values() for r in rows if r["bossId"]]
        if not (bosses and all(r["bossId"] in table["bossInfoDict"] for r in bosses)
                and any(key not in band["inactiveModeIdList"] for band in starters)
                and table["shopLevelDataDict"].get(key)
                and any(key in stage["mode"] and stage["weight"] for stage in table["stageDatasDict"].values())):
            missing["mode"].add(key)
            del modes[key]
            continue
        seconds = rules["roundSeconds"]
        seconds.extend([seconds[-1]] * (len(battles) - len(seconds)))
        count = sum(rows[0]["isSpPrepare"] for rows in battles.values())
        orders = rules["extraOrder"]
        if count and str(count) not in orders:
            missing["choice"].add(key)
            for rows in battles.values():
                rows[0]["isSpPrepare"] = False

    effects = table["effectBuffInfoDataDict"]
    for name, pool in list(rules["extraPools"].items()):
        if pool["choiceId"] not in table["effectChoiceInfoDict"]:
            missing["choice"].add(pool["choiceId"])
            del rules["extraPools"][name]
            for orders in rules["extraOrder"].values():
                for weights in orders:
                    weights.pop(name, None)
        elif "units" in pool:
            missing["choice"].update(set(pool["units"]) - effects.keys())
            pool["units"] = [k for k in pool["units"] if k in effects]
            if pool.get("always") not in pool["units"]:
                pool.pop("always", None)
    for row in rules["enemyEffects"]:
        missing["mode"].update(set(row["modes"]) - modes.keys())
        row["modes"] = [k for k in row["modes"] if k in modes]
        if not row["modes"] or row["effectId"] not in effects:
            missing["enemy"].add(row["effectId"])
    rules["enemyEffects"] = [r for r in rules["enemyEffects"] if r["modes"] and r["effectId"] in effects]


def _bands(common, table, rules, missing):
    bands, skills = table["bandDataListDict"], table["skillInfoDataDict"]
    for key, band in list(bands.items()):
        command = band["effectId"]
        while command and command in skills and command in table["effectBuffInfoDataDict"]:
            command = skills[command]["unlockEffectId"]
        if command or key not in common["bandDataDict"] or set(band["relateBondList"] or ()) - table["bondInfoDict"].keys():
            missing["band"].add(key)
            del bands[key]
    for key, row in list(rules["bandUnlocks"].items()):
        if (key not in bands or "bond" in row and row["bond"] not in table["bondInfoDict"]
                or "mode" in row and row["mode"] not in table["modeDataDict"]):
            missing["band"].add(key)
            del rules["bandUnlocks"][key]


def _rewards(common, rules, missing):
    meta = const_json_loader[DISPLAY_META_TABLE]
    for skin, sticker in list(rules["skinWithSticker"].items()):
        if skin not in common["skinDataDict"] or sticker not in meta["stickerData"]["stickerMap"]:
            missing["skin"].add(skin)
            del rules["skinWithSticker"][skin]
    indices = {
        "CHAR_SKIN": const_json_loader[SKIN_TABLE]["charSkins"],
        "PLAYER_AVATAR": {r["avatarId"] for _, r in meta["playerAvatarData"]["avatarList"]},
    }
    goods = rules["permShop"]["goods"]
    for row in goods.copy():
        item = row["item"]
        if item["id"] not in indices.get(item["type"], const_json_loader[ITEM_TABLE]["items"]):
            missing["shop"].add(row["goodId"])
            goods.remove(row)


def adapt(common, seasons, known, version):
    """Use the latest local tuning and the active version's own catalog."""
    source = max(known, key=lambda pair: tuple(map(int, pair[0].lstrip("V").split("_"))))[0]
    table, rules = seasons[version].copy(), known[source].copy()
    missing = defaultdict(set)
    roster = const_json_loader["data/auto_chess_roster.json"][source].copy()
    _roster(table, rules, roster, missing)
    for key, bond in list(table["bondInfoDict"].items()):
        if key not in common["bondInfoDict"] or bond["effectId"] not in table["effectBuffInfoDataDict"]:
            missing["bond"].add(key)
            del table["bondInfoDict"][key]
    ids = _pieces(table, rules, missing)
    _pools(table, rules, ids, missing)
    _bands(common, table, rules, missing)
    _modes(common, table, rules, missing)
    _rewards(common, rules, missing)
    for kind, keys in missing.items():
        if keys:
            log_unsupported(f"auto-chess-{kind}:{version}", "卫戍协议略过不匹配的配置：" + "、".join(sorted(keys)))
    issue = f"auto-chess-version:{version}"
    stock = any(not row["isHidden"] and row["chessType"] != "DIY" for row in table["charShopChessDatas"].values())
    if (not stock or not any(r["modeType"] == "SINGLE" for r in table["modeDataDict"].values())
            or rules["entryStageId"] not in const_json_loader[STAGE_TABLE]["stages"]):
        log_unsupported(issue, "卫戍协议缺少可用的单人模式、干员、策略或入口关卡")
        return None, None
    log_unsupported(issue, f"卫戍协议沿用 {source} 的本地数值，请核对新版本的抽取、敌人强度和奖励")
    return ConstJson(table), ConstJson(rules)


def migrate(player_data, state):
    """End the old simulation without interpreting old piece identifiers in the new catalog."""
    from .settle import pay_rounds
    from .squad import ASSIST

    store = saved(player_data)
    run = store.pop("run", None)
    store.pop("settled", None)
    store.pop("withdrawn", None)
    store.pop("guide", None)
    table = season_table()
    if run and run["game"]:
        versions = const_json_loader[ACTIVITY_TABLE]["activity"]["AUTOCHESS"][SEASON]
        old = state["versionId"]
        modes = (versions[old] if old in versions else table)["modeDataDict"]
        factor = modes[run["modeId"]]["factor"] if run["modeId"] in modes else 1
        pay_rounds(player_data, run, factor)

    squad, roster = state["chessSquad"], table["charShopChessDatas"]
    preset = {r["tmplId"] or r["charId"] for _, r in roster if r["chessType"] == "PRESET"}
    for key, slot in list(squad):
        if key not in roster or (slot["tmplId"] or slot["charId"]) in preset and (
            roster[key]["chessType"] == "DIY" or slot["type"] == ASSIST
        ):
            del squad[key]
    for key, mode in state["mode"]:
        if key not in table["modeDataDict"]:
            mode["open"] = False
        else:
            mode["open"] = table["modeDataDict"][key]["modeType"] != "MULTI"
