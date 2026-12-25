"""The pools of the gacha table: rule types and the rows opening mode serves 卡池."""
from functools import lru_cache

from ..const.filepath import GACHA_DATA, GACHA_TABLE
from ..util.const_json_loader import const_json_loader, ConstJson
from . import professions


LINKAGE_ONCE_RULE = "LINKAGE_R6_01"
LINKAGE_HUNT_RULE = "LINKAGE_MH_01"
LINKAGE_LOOP_RULE = "LINKAGE_LOOP6_NEW5"
LINKAGE_ONCE_RULES = {LINKAGE_ONCE_RULE, LINKAGE_HUNT_RULE}
LINKAGE_RULES = LINKAGE_ONCE_RULES | {LINKAGE_LOOP_RULE}

GACHA_RULE_TYPE_DICT = ConstJson(
    {
        "NORMAL": "normal",
        "ATTAIN": "attain",
        "LIMITED": "limit",
        "SINGLE": "single",
        "FESCLASSIC": "fesClassic",
        "LINKAGE": "linkage",
        "SPECIAL": "special",
        "DOUBLE": "double",
        "GACHAWITHSPECIFIED6": "normal",
        "CLASSIC": "normal",
        "CLASSIC_ATTAIN": "attain",
        "CLASSIC_DOUBLE": "double",
    }
)


def init_pool_id_gacha_type_dict():
    pool_id_gacha_type_dict = {}
    pool_id_is_classic_dict = {}
    gacha_table = const_json_loader[GACHA_TABLE]

    for i, gacha_obj in gacha_table["gachaPoolClient"]:
        pool_id = gacha_obj["gachaPoolId"]
        gacha_rule_type = gacha_obj["gachaRuleType"]
        if gacha_rule_type in GACHA_RULE_TYPE_DICT:
            gacha_type = GACHA_RULE_TYPE_DICT[gacha_rule_type]

            pool_id_gacha_type_dict[pool_id] = gacha_type
            pool_id_is_classic_dict[pool_id] = "CLASSIC" in gacha_rule_type

    for i, newbee_gacha_obj in gacha_table["newbeeGachaPoolClient"]:
        pool_id = newbee_gacha_obj["gachaPoolId"]
        pool_id_gacha_type_dict[pool_id] = "newbee"
        pool_id_is_classic_dict[pool_id] = True

    for pool_id in professions.LOCAL_POOLS:
        pool_id_gacha_type_dict[pool_id] = "normal"
        pool_id_is_classic_dict[pool_id] = False
    return ConstJson(pool_id_gacha_type_dict), ConstJson(pool_id_is_classic_dict)


pool_id_gacha_type_dict, pool_id_is_classic_dict = init_pool_id_gacha_type_dict()
OPENING_ADVANCED_RULES = {
    "NORMAL", "SINGLE", "DOUBLE", "CLASSIC", "CLASSIC_DOUBLE", "LIMITED",
    "ATTAIN", "CLASSIC_ATTAIN", "FESCLASSIC", "SPECIAL", "GACHAWITHSPECIFIED6",
}


def linkage_problem(pool):
    """Why a LINKAGE pool takes no pulls, as a player-facing reason, else None."""
    rule, pool_id = pool["linkageRuleId"], pool["gachaPoolId"]
    if rule not in LINKAGE_RULES:
        return f"联动寻访方式 {rule} 尚未支持。"
    featured = const_json_loader[GACHA_DATA]["up_char_info"]
    tiers = featured[pool_id] if pool_id in featured else ()
    if "TIER_6" not in tiers or len(tiers["TIER_6"]["char_id_lst"]) != 1 or (
        rule == LINKAGE_LOOP_RULE and "TIER_5" not in tiers
    ):
        return "缺少这期联动寻访的概率提升名单（gacha_data.json 的 up_char_info）。"
    return None


@lru_cache
def get_opening_pool(pool_id):
    if pool_id in professions.LOCAL_POOLS:
        return professions.LOCAL_POOLS[pool_id].schedule_row()
    return next(
        (
            pool for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
            if pool["gachaPoolId"] == pool_id and (
                pool["gachaRuleType"] in OPENING_ADVANCED_RULES
                or pool["gachaRuleType"] == "LINKAGE" and linkage_problem(pool) is None
            )
        ),
        None,
    )
