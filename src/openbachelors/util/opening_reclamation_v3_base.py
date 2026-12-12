import re
from decimal import Decimal

from ..const.filepath import SANDBOX_PERM_TABLE, SANDBOX_TMPL_JSON
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_mission import grant_mission_reward
from .opening_reclamation_v3 import ReclamationExpeditionError
from .opening_reclamation_v3_achievements import project_achievements, record_base_activity
from .opening_reclamation_v3_progress import project_bands, project_base_progress, project_difficulties
from .opening_reclamation_v3_settlement import node_cleared, project_world, value_of


SECONDS_PER_HOUR = 3600
DEBRIS_SCORE_ID = "trap_594_xb2ostn"


def property_count(value):
    if type(value) is not int or value <= 0:
        raise ReclamationExpeditionError("Count must be a positive integer")
    return value


def coin_item(config, coin_type):
    return config["shopCoinTypeData"][coin_type]["itemId"]


def debit(wallet, item_id, amount):
    current = value_of(wallet, item_id)
    if current < amount:
        raise ReclamationExpeditionError("Not enough currency or stock")
    if amount:
        wallet[item_id] = current - amount


def credit_base_coin(wallet, config, item_id, count):
    current = value_of(wallet, item_id)
    amount = min(count, max(0, config["gameConst"]["baseCoinMax"] - current))
    if amount:
        wallet[item_id] = current + amount
    return amount


def _base_available(theme, config):
    return theme["base"]["level"] >= config["gameConst"]["basementMapUnlockLevel"]


def _require_base(theme, config):
    if not _base_available(theme, config):
        raise ReclamationExpeditionError("Upgrade the base before using these facilities")


def _initial_debris(topic_id):
    return const_json_loader[SANDBOX_TMPL_JSON]["template"]["SANDBOX_V3"][topic_id]["base"]["debris"].copy()


def _item_definition(config, item_id):
    items = config["itemExtraData"]
    traps = config["baseTrapData"]
    if item_id in items:
        trap_id = items[item_id]["trapCfgId"]
        if trap_id in traps:
            return traps[trap_id]
    return None


def _core_items(config):
    return [
        item_id for item_id, transfer in config["electricTransferData"]
        if transfer["calType"] == "FUNCTION"
    ]


def _ensure_initial_core(theme, config, metadata):
    if metadata.get("baseCoreIssued") or not _base_available(theme, config):
        return
    core_items = _core_items(config)
    stock = theme["inventory"]["trap"]
    buildings = theme["base"]["building"]
    if not any(value_of(stock, item_id) or (item_id in buildings and len(buildings[item_id]))
               for item_id in core_items):
        starter = next(
            (item_id for item_id in core_items if _item_definition(config, item_id)["trapLevel"] == 1),
            None,
        )
        if starter is None:
            return
        stock[starter] = 1
    metadata["baseCoreIssued"] = True


def _base_score(config, buildings, debris, initial_debris):
    total = 0
    layout = {}
    for item_id, placements in buildings.items():
        definition = _item_definition(config, item_id)
        if definition is None:
            continue
        total += definition["buildScore"] * len(placements)
        for item in placements:
            layout[tuple(item["pos"])] = definition["buildType"]
    for (x, y), kind in layout.items():
        neighbors = (layout.get((x + 1, y)), layout.get((x, y + 1)))
        for neighbor in neighbors:
            if neighbor is None:
                continue
            for _, rule in config["buildRuleData"]:
                second = rule["buildType2"].copy()
                first = rule["buildType1"]
                if (kind == first and neighbor in second) or (neighbor == first and kind in second):
                    total += rule["extraBuildScore"]
    cleared = len(set(map(tuple, initial_debris)) - set(map(tuple, debris)))
    return total + cleared * config["buildScoreData"][DEBRIS_SCORE_ID]["buildScore"]


def _in_range(origin, target, transfer):
    col = target[0] - origin[0]
    row = target[1] - origin[1]
    return any(
        grid["col"] == col and grid["row"] == row
        for _, grid in transfer["attackRangeData"]["grids"]
    )


def _power_components(config, buildings):
    transfers = config["electricTransferData"]
    return [
        (transfers[item_id], placement["pos"])
        for item_id, placements in buildings.items() if item_id in transfers
        for placement in placements
    ]


def _base_energy(config, components, cores):
    supplies = [(transfer, pos) for transfer, pos in components if transfer["calType"] == "SUPPLY"]
    amplifiers = [(transfer, pos) for transfer, pos in components if transfer["calType"] == "AMPLIFY"]
    energy = sum(Decimal(transfer["skillParam"]) for transfer in cores)
    for transfer, pos in components:
        if transfer["calType"] != "ADDITION":
            continue
        adjacent = {
            kind for supply, point in supplies if _in_range(pos, point, transfer)
            for _, kind in supply["supplyType"]
        }
        if not set(transfer["supplyType"].copy()) <= adjacent:
            continue
        power = Decimal(transfer["skillParam"])
        for amp, target in amplifiers:
            if _in_range(target, pos, amp):
                power *= Decimal(amp["skillParam"])
        energy += power
    return min(energy, config["gameConst"]["electricPowerMax"])


def base_energy(config, buildings):
    components = _power_components(config, buildings)
    cores = [transfer for transfer, _ in components if transfer["calType"] == "FUNCTION"]
    return _base_energy(config, components, cores)


def _base_rate(config, buildings):
    components = _power_components(config, buildings)
    cores = [transfer for transfer, _ in components if transfer["calType"] == "FUNCTION"]
    energy = _base_energy(config, components, cores)
    constants = config["gameConst"]
    rates = {constants["basementGoldItemId"]: 0, constants["basementGoldExItemId"]: 0}
    # The native rate time unit is not available; use a local hourly rate.
    if cores:
        for item_id in rates:
            conversion = max(
                Decimal(str(value_of(core["powerOutput"], item_id))) for core in cores
            )
            rates[item_id] = int(energy * conversion)
    return rates


def _production_state(theme, config, metadata, now, buildings=None):
    base = theme["base"]
    if buildings is None:
        buildings = base["building"].copy()
    rates = _base_rate(config, buildings)
    if not _base_available(theme, config):
        rates = dict.fromkeys(rates, 0)
    accrued = metadata.get("baseAccrual", {}).copy()
    initial = {"harvestTs": now, "refreshTs": now, "rate": rates, "unlock": any(rates.values())}
    if "production" not in base:
        return initial, accrued
    old = base["production"].copy()
    if not old["unlock"] or (
        old["harvestTs"] > now and old["refreshTs"] > now and not any(old["rate"].values())
    ):
        return initial, accrued
    until = min(now, old["harvestTs"] + config["gameConst"]["collectionMaxTime"])
    elapsed = max(0, until - old["refreshTs"])
    for item_id, rate in old["rate"].items():
        accrued[item_id] = accrued.get(item_id, 0) + elapsed * rate
    old.update(refreshTs=max(old["refreshTs"], until), rate=rates)
    return old, accrued


def _save_production(theme, metadata, production, accrued):
    theme["base"]["production"] = production
    metadata["baseAccrual"] = accrued


def home_enter(player, request, theme, summary, config, metadata):
    project_world(theme, config)
    project_base_progress(theme, config)
    project_bands(theme, config, metadata)
    project_difficulties(theme, config, metadata)
    _ensure_initial_core(theme, config, metadata)
    base = theme["base"]
    if "debris" not in base:
        base["debris"] = _initial_debris(request["topicId"])
    if "shop" not in base:
        base["shop"] = {"good": {}}
    project_achievements(theme, config)
    production, accrued = _production_state(theme, config, metadata, int(faketime()))
    _save_production(theme, metadata, production, accrued)
    return {}


def production_refresh(player, request, theme, summary, config, metadata):
    production, accrued = _production_state(theme, config, metadata, int(faketime()))
    _save_production(theme, metadata, production, accrued)
    return {}


def production_harvest(player, request, theme, summary, config, metadata):
    now = int(faketime())
    production, accrued = _production_state(theme, config, metadata, now)
    minimum = config["gameConst"]["collectionMinTime"]
    if not production["unlock"] or now - production["harvestTs"] < minimum:
        raise ReclamationExpeditionError("Base production is not ready to harvest")
    coins = theme["inventory"]["coin"]
    produced = 0
    harvested = 0
    for item_id, subtotal in accrued.items():
        units, accrued[item_id] = divmod(subtotal, SECONDS_PER_HOUR)
        credited = credit_base_coin(coins, config, item_id, units)
        harvested += credited
        if item_id == config["gameConst"]["basementGoldItemId"]:
            produced = credited
    if harvested:
        record_base_activity(theme, config, metadata, harvests=1, produced=produced)
    production.update(harvestTs=now, refreshTs=now)
    _save_production(theme, metadata, production, accrued)
    return {}


def _good_unlocked(theme, config, good_id):
    condition = config["baseShopGoodExtraData"][good_id]["unlockDesc"]
    if condition.startswith("通关"):
        code = condition.removeprefix("通关")
        return any(
            node["stageId"] and config["stageData"][node["stageId"]]["code"] == code
            and node_cleared(theme, node_id)
            for node_id, node in config["mainMapData"]["nodes"]
        )
    level = re.fullmatch(r"基地等级([0-9]+)", condition)
    if level:
        return theme["base"]["level"] >= int(level[1])
    achievement = re.fullmatch(r"完成([0-9]+)个成就", condition)
    if achievement:
        complete = theme["collect"]["complete"]
        return "achievement" in complete and len(complete["achievement"]) >= int(achievement[1])
    return False


def _items_reply(item_id, count):
    return {"items": [{"id": item_id, "count": count}] if count else []}


def home_shop_buy(player, request, theme, summary, config, metadata):
    _require_base(theme, config)
    good_id = request.get("goodId")
    amount = property_count(request.get("count"))
    goods = config["baseShopGoodData"]
    if not isinstance(good_id, str) or good_id not in goods or not _good_unlocked(theme, config, good_id):
        raise ReclamationExpeditionError("Base good is locked")
    good = goods[good_id]
    base = theme["base"]
    purchased = base["shop"]["good"] if "shop" in base else {}
    bought = purchased[good_id]["count"] if good_id in purchased else 0
    if good["stock"] >= 0 and bought + amount > good["stock"]:
        raise ReclamationExpeditionError("Base good is sold out")
    item_id, total = good["itemId"], good["count"] * amount
    inventory = theme["inventory"]
    item_table = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    cookbook = item_table[item_id]["itemType"] == "COOKBOOK"
    if cookbook and (item_id in inventory["cookbook"].copy() or total != 1):
        raise ReclamationExpeditionError("Cookbook already owned")
    payment = coin_item(config, good["coinType"])
    cost = good["value"] * amount
    debit(inventory["coin"], payment, cost)
    if cookbook:
        inventory["cookbook"] = [*inventory["cookbook"].copy(), item_id]
    else:
        traps = inventory["trap"]
        traps[item_id] = value_of(traps, item_id) + total
    if "shop" not in base:
        base["shop"] = {"good": {}}
    base["shop"]["good"][good_id] = {"count": bought + amount}
    if payment == config["gameConst"]["basementGoldItemId"]:
        record_base_activity(theme, config, metadata, spent=cost)
    if cookbook:
        project_achievements(theme, config)
    return _items_reply(item_id, total)


def home_shop_sell(player, request, theme, summary, config, metadata):
    _require_base(theme, config)
    item_id = request.get("itemId")
    units = property_count(request.get("count"))
    catalog = config["baseShopSellData"]
    if not isinstance(item_id, str) or item_id not in catalog:
        raise ReclamationExpeditionError("Base item is not for sale")
    info = catalog[item_id]
    inventory = theme["inventory"]
    coins = inventory["coin"]
    coin = coin_item(config, info["sellCoinType"])
    amount = units * info["sellVal"]
    if value_of(coins, coin) + amount > config["gameConst"]["baseCoinMax"]:
        raise ReclamationExpeditionError("Base currency has no room for the sale")
    debit(inventory["trap"], item_id, units * info["countInUnit"])
    credit_base_coin(coins, config, coin, amount)
    return _items_reply(coin, amount)


def _placement(op):
    if not isinstance(op, dict):
        raise ReclamationExpeditionError("Invalid base operation")
    pos = op.get("pos")
    direction = op.get("dir", 3)
    if (
        not isinstance(pos, list) or len(pos) != 2 or any(type(coord) is not int for coord in pos)
        or type(direction) is not int or not 0 <= direction <= 4
    ):
        raise ReclamationExpeditionError("Invalid base position or direction")
    return {"pos": pos, "dir": direction}


def _placed_count(config, buildings, trap_id):
    return sum(
        len(rows) for item_id, rows in buildings.items()
        if (definition := _item_definition(config, item_id)) is not None and definition["trapId"] == trap_id
    )


def _apply_construction(config, operation, buildings, coins, traps, debris, level):
    placement = _placement(operation)
    item_id = operation.get("itemId")
    action = operation.get("type")
    pos = placement["pos"]
    if action == 4:
        cleaner = config["gameConst"]["baseCleanerItemId"]
        if item_id != cleaner or pos not in debris:
            raise ReclamationExpeditionError("No debris to clear at that position")
        debit(traps, cleaner, 1)
        debris.remove(pos)
        return
    definition = _item_definition(config, item_id) if isinstance(item_id, str) else None
    if definition is None:
        raise ReclamationExpeditionError("Unknown base building")
    placements = buildings.get(item_id, [])
    existing = next((row for row in placements if row["pos"] == pos), None)
    if action == 1:
        if pos in debris or any(row["pos"] == pos for group in buildings.values() for row in group):
            raise ReclamationExpeditionError("Base position is occupied")
        trap_id = definition["trapId"]
        limits = config["baseTrapDeployMap"]
        if trap_id in limits:
            maximum = max(
                (row["maxDeployCnt"] for _, row in limits[trap_id] if row["baseLevel"] <= level),
                default=0,
            )
            if _placed_count(config, buildings, trap_id) >= maximum:
                raise ReclamationExpeditionError("Base building deployment limit reached")
        debit(traps, item_id, 1)
        buildings[item_id] = [*placements, placement]
        return
    if action not in (2, 3) or existing is None:
        raise ReclamationExpeditionError("No matching base building at that position")
    if action == 2:
        upgrades = config["baseTrapUpgradeData"]
        if item_id not in upgrades:
            raise ReclamationExpeditionError("Base building cannot be upgraded")
        upgrade = upgrades[item_id]
        if upgrade["upgradeCondition"] != "BaseLevel" or level < int(upgrade["upgradeParamList"][0]):
            raise ReclamationExpeditionError("Base building upgrade is locked")
        for _, cost in upgrade["costCoinList"]:
            debit(coins, coin_item(config, cost["coinType"]), cost["coinCount"])
        buildings.setdefault(upgrade["upgradeItemId"], []).append(existing)
    else:
        traps[item_id] = value_of(traps, item_id) + 1
    placements.remove(existing)
    if not placements:
        buildings.pop(item_id)


def home_save(player, request, theme, summary, config, metadata):
    _require_base(theme, config)
    operations = request.get("operation")
    animals = request.get("catchedAnimals")
    if not isinstance(operations, list) or (animals is not None and not isinstance(animals, list)):
        raise ReclamationExpeditionError("Invalid base layout update")
    base = theme["base"]
    inventory = theme["inventory"]
    buildings = base["building"].copy()
    coins, traps = inventory["coin"].copy(), inventory["trap"].copy()
    initial_debris = _initial_debris(request["topicId"])
    debris = base["debris"].copy() if "debris" in base else initial_debris.copy()
    for operation in operations:
        _apply_construction(config, operation, buildings, coins, traps, debris, base["level"])
    production, accrued = _production_state(theme, config, metadata, int(faketime()), buildings)
    base["score"] = _base_score(config, buildings, debris, initial_debris)
    placed = base["building"]
    for item_id, _ in list(placed):
        if item_id not in buildings:
            del placed[item_id]
    base["building"], base["debris"] = buildings, debris
    if animals is not None:
        base["animal"] = animals
    gold = config["gameConst"]["basementGoldItemId"]
    spent = value_of(inventory["coin"], gold) - coins.get(gold, 0)
    inventory["coin"], inventory["trap"] = coins, traps
    _save_production(theme, metadata, production, accrued)
    record_base_activity(
        theme, config, metadata, placements=sum(op["type"] == 1 for op in operations), spent=spent,
    )
    cleared = len(set(map(tuple, initial_debris)) - set(map(tuple, debris)))
    project_achievements(theme, config, energy=base_energy(config, buildings), cleared=cleared)
    return {}


def _upgrade_ready(theme, config, upgrade, topic_id):
    base = theme["base"]
    buildings = base["building"].copy()
    for _, condition in upgrade["conditions"]:
        condition_type = condition["limitCond"]
        args = condition["param"]
        if condition_type == "BaseHasTrap":
            target = _item_definition(config, args[1])["trapId"]
            if _placed_count(config, buildings, target) < int(args[0]):
                return False
        elif condition_type == "FinishNode":
            if not node_cleared(theme, args[0]):
                return False
        elif condition_type == "BaseRating":
            initial = _initial_debris(topic_id)
            debris = base["debris"].copy() if "debris" in base else initial
            if _base_score(config, buildings, debris, initial) < int(args[0]):
                return False
        else:
            return False
    return True


def home_upgrade(player, request, theme, summary, config, metadata):
    base = theme["base"]
    upgrades = config["basementUpdateDatas"]
    if base["level"] >= len(upgrades):
        raise ReclamationExpeditionError("Base already at maximum level")
    upgrade = upgrades[base["level"]]
    if not _upgrade_ready(theme, config, upgrade, request["topicId"]):
        raise ReclamationExpeditionError("Base upgrade requirements not met")
    inventory = theme["inventory"]
    wallet = inventory["coin"].copy()
    for item_id, amount in upgrade["items"]:
        debit(wallet, item_id, amount)
    items = []
    for _, reward in upgrade["rewards"]:
        grant_mission_reward(player, reward, items)
    inventory["coin"] = wallet
    base["level"] = summary["baseLv"] = upgrade["baseLevel"]
    project_world(theme, config)
    project_base_progress(theme, config)
    project_difficulties(theme, config, metadata)
    spent = value_of(upgrade["items"], config["gameConst"]["basementGoldItemId"])
    record_base_activity(theme, config, metadata, spent=spent)
    project_achievements(theme, config)
    _ensure_initial_core(theme, config, metadata)
    return {"items": items}


def unlock_tech(player, request, theme, summary, config, metadata):
    tech_id = request.get("techId")
    catalog = config["developmentData"]
    if not isinstance(tech_id, str) or tech_id not in catalog:
        raise ReclamationExpeditionError("Unknown development node")
    tech = theme["tech"]
    unlocked = tech["unlock"].copy()
    if tech_id in unlocked:
        return {}
    rule = catalog[tech_id]
    front = rule["frontNodeId"]
    if (
        (front and front not in unlocked) or theme["base"]["level"] < rule["limitBaseLevel"]
        or tech["token"] < rule["tokenCost"]
    ):
        raise ReclamationExpeditionError("Development requirements not met")
    tech["unlock"] = [*unlocked, tech_id]
    tech["token"] -= rule["tokenCost"]
    project_bands(theme, config, metadata)
    project_achievements(theme, config)
    return {}
