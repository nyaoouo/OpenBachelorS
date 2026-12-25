from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .furni import FURNITURE_SHOP, carousel_furniture_catalog, furniture_catalog
from .high import STANDARD_CONTRACTS, high_voucher_issues, kernel_contracts
from .goods import SHOP_CLIENT_TABLE
from .gp import bundle_catalog, bundle_goods, carousel_bundle_issue, choose_pack_issue
from .template_shop import historical_side_story_shop_issues
from .voucher import (
    CLASSIC_RULES, KERNEL_TICKET_RULES, VOUCHER_DATA, voucher_pool_window, voucher_skin_item,
)


UNREVIEWED_BUNDLE_IDS = (
    "GP_Once_526", "GP_Once_527", "GP_Once_528",
    *(f"GP_gM_{month}_M_{suffix}" for month in range(98, 110) for suffix in (1, 2, 4, 5, 6)),
)


def shop_overlay_items():
    issues = historical_side_story_shop_issues(int(faketime()))
    for good in bundle_catalog()["oneTimeGP"]:
        if good.get("carouselWindow") and (reason := carousel_bundle_issue(good)):
            issues[f"shop-bundle:{good['goodId']}"] = reason
    for good in bundle_catalog()["chooseGroup"]:
        if int(faketime()) <= good["endDateTime"] and (reason := choose_pack_issue(good)):
            issues[f"shop-bundle:{good['goodId']}"] = reason
    definitions = const_json_loader[SHOP_CLIENT_TABLE]["shopGPDataDict"]
    newcomer = {good["goodId"] for good in bundle_catalog()["conditionChooseGroup"]}
    for good_id, row in definitions:
        if row["condTrigPackageType"] == "CHOOSE_NEWBIE" and good_id not in newcomer:
            issues[f"shop-bundle:{good_id}"] = "当前商店表的新人组合包缺少本地内容和登记时间，未上架；新账号仍提供旧版。"
    configured = bundle_goods()
    unreviewed = [good_id for good_id in UNREVIEWED_BUNDLE_IDS if good_id in definitions and good_id not in configured]
    if unreviewed:
        first = unreviewed[0]
        issues["shop-unreviewed-bundle"] = (
            f"「{definitions[first]['displayName']}」（{first}）等 {len(unreviewed)} 个礼包缺少经核实的内容和售价，未上架。"
        )
    _, _, furniture_issues = carousel_furniture_catalog(
        const_json_loader[FURNITURE_SHOP], const_json_loader[BUILDING_DATA]["customData"],
    )
    for key, reason in furniture_issues.items():
        issues[f"shop-furniture:{key}"] = reason
    _, _, current_furniture_issues = furniture_catalog(int(faketime()))
    issues.update(current_furniture_issues)
    issues.update(high_voucher_issues(int(faketime())))
    for skin_id, _ in const_json_loader[VOUCHER_DATA]["pastSkins"].copy():
        if voucher_skin_item(skin_id) is None:
            issues[f"shop-voucher-skin:{skin_id}"] = "当前时装表没有此时装。"
    contracts = {**STANDARD_CONTRACTS, **kernel_contracts()}
    characters = const_json_loader[CHARACTER_TABLE]
    pools = {row["gachaPoolId"]: row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]}
    checked_rules = CLASSIC_RULES | KERNEL_TICKET_RULES
    for pool_id, pool in pools.items():
        if pool_id not in contracts and (pool["gachaRuleType"] not in checked_rules or not pool["dynMeta"]):
            continue
        if voucher_pool_window(pool) is None:
            issues[f"shop-voucher-pool:{pool_id}"] = "寻访卡池的开放时间数据无效。"
            continue
        for char_id in contracts.get(pool_id, ()):
            if char_id not in characters:
                issues[f"shop-voucher-contract:{char_id}"] = "当前干员表没有此干员。"
    return [{"id": key, "state": "off", "reason": reason} for key, reason in issues.items()]
