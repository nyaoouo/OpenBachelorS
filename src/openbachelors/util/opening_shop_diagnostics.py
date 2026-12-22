from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, GACHA_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_furniture_shop import FURNITURE_SHOP, carousel_furniture_catalog, opening_furniture_catalog
from .opening_high_voucher_shop import SELECTION_RULE, STANDARD_CONTRACTS, high_voucher_issues, kernel_contracts
from .opening_shop import SHOP_CLIENT_TABLE
from .opening_shop_bundles import bundle_catalog, bundle_goods, carousel_bundle_issue, choose_pack_issue
from .opening_side_story_shop import historical_side_story_shop_issues
from .opening_voucher_shop import (
    CLASSIC_RULES, VOUCHER_SKIN_IDS, voucher_pool_window, voucher_skin_content_present, voucher_skin_item,
    voucher_skin_release_time,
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
    configured = bundle_goods()
    for good_id in UNREVIEWED_BUNDLE_IDS:
        if good_id in definitions and good_id not in configured:
            issues[f"shop-unreviewed-bundle:{good_id}"] = "Missing verified bundle contents and checkout data"
    _, _, furniture_issues = carousel_furniture_catalog(
        const_json_loader[FURNITURE_SHOP], const_json_loader[BUILDING_DATA]["customData"],
    )
    for key, reason in furniture_issues.items():
        issues[f"shop-furniture:{key}"] = reason
    _, _, current_furniture_issues = opening_furniture_catalog(int(faketime()))
    issues.update(current_furniture_issues)
    issues.update(high_voucher_issues(int(faketime())))
    current_update = voucher_skin_content_present()
    if current_update:
        release = voucher_skin_release_time()
        for skin_id in VOUCHER_SKIN_IDS:
            if release is None:
                issues[f"shop-voucher-skin:{skin_id}"] = "Missing current activity release time"
            elif voucher_skin_item(skin_id) is None:
                issues[f"shop-voucher-skin:{skin_id}"] = "Missing current skin definition"
    contracts = {**STANDARD_CONTRACTS, **kernel_contracts()}
    characters = const_json_loader[CHARACTER_TABLE]
    pools = {row["gachaPoolId"]: row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"]}
    checked_rules = {*CLASSIC_RULES, SELECTION_RULE}
    if current_update and "DOUBLE_80_0_2" not in pools:
        issues["shop-voucher-pool:DOUBLE_80_0_2"] = "Missing current standard headhunting pool"
    for pool_id, pool in pools.items():
        if pool_id not in contracts and (pool["gachaRuleType"] not in checked_rules or not pool["dynMeta"]):
            continue
        if voucher_pool_window(pool) is None:
            issues[f"shop-voucher-pool:{pool_id}"] = "Invalid current headhunting pool window"
            continue
        for char_id in contracts.get(pool_id, ()):
            if char_id not in characters:
                issues[f"shop-voucher-contract:{char_id}"] = "Missing current character definition"
    return [{"id": key, "state": "off", "reason": reason} for key, reason in issues.items()]
