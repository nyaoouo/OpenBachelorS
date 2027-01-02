"""gachaRuleType LIMITED 限定寻访, with its free operator claim."""
import logging

from ..const.json_const import false, null
from ..const.filepath import CHARACTER_TABLE, GACHA_DATA
from ..util.const_json_loader import const_json_loader
from .schedule import pool_is_live as opening_pool_is_live
from ..user.operator_reward import award_opening_operator
from .base import AdvancedGachaSimpleManager, CharRarityRank, get_gacha_char_obj, gacha_error
from .pools import get_opening_pool


logger = logging.getLogger(__name__)


class AdvancedGachaLimitedManager(AdvancedGachaSimpleManager):
    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        gacha_data = const_json_loader[GACHA_DATA]

        self.is_valid_pool = True
        if pool_id not in gacha_data["limit_info"]:
            self.is_valid_pool = False

        if not self.is_valid_pool:
            logger.warning(f"limit pool {self.pool_id} misconfigured")

        if self.is_valid_pool:
            self.limit_info = gacha_data["limit_info"][pool_id]

    def get_basic_tier_6_pity_key(self):
        return f"advanced_gacha_limit_pity_{self.pool_id}"

    def get_avail_char_id_lst(self, char_rarity_rank):
        avail_char_id_lst = super().get_avail_char_id_lst(char_rarity_rank)
        if not self.is_valid_pool or self.progression_tiers is not None:
            return avail_char_id_lst

        if char_rarity_rank.name not in self.limit_info["weight_up_char_info"]:
            return avail_char_id_lst

        weight_up_char_id_lst = self.limit_info["weight_up_char_info"][
            char_rarity_rank.name
        ]["char_id_lst"].copy()
        cnt = (
            self.limit_info["weight_up_char_info"][char_rarity_rank.name]["weight"]
            // 100
        )
        for _ in range(cnt):
            avail_char_id_lst += weight_up_char_id_lst

        return avail_char_id_lst

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        if not self.is_valid_pool:
            return

        if self.pool_id not in self.player_data["gacha"]["limit"]:
            self.player_data["gacha"]["limit"][self.pool_id] = {
                "poolCnt": 0,
                "recruitedFreeChar": false,
                "leastFree": 0,
            }

        gacha_num = self.get_gacha_num()

        self.player_data["gacha"]["limit"][self.pool_id]["poolCnt"] = gacha_num

    def gacha_getFreeChar(self):
        if not self.is_valid_pool:
            return

        char_id = self.limit_info["limited_char_id"]

        gacha_char_obj = get_gacha_char_obj(char_id)

        self.player_data["gacha"]["limit"][self.pool_id]["recruitedFreeChar"] = True

        self.response.update(
            {
                "items": [
                    {
                        "id": char_id,
                        "type": "CHAR",
                        "count": 1,
                        "charGet": gacha_char_obj,
                    },
                ],
            }
        )

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()

        if self.is_valid_pool:
            self.response["detailInfo"]["limitedChar"] = [
                self.limit_info["limited_char_id"]
            ]

            weight_up_char_info_lst = []

            weighted = self.limit_info["weight_up_char_info"] if self.progression_tiers is None else ()
            for char_tier_name, char_tier_obj in weighted:
                weight_up_char_id_lst = char_tier_obj["char_id_lst"]
                weight = char_tier_obj["weight"]

                for _, char_id in weight_up_char_id_lst:
                    weight_up_char_info_lst.append(
                        {
                            "rarityRank": CharRarityRank[char_tier_name].value,
                            "charId": char_id,
                            "weight": weight,
                        },
                    )

            self.response["detailInfo"]["weightUpCharInfoList"] = (
                weight_up_char_info_lst
            )

        self.response["detailInfo"]["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 0, "imageType": 0, "param": "卡池干员列表"},
            {
                "gachaObject": "RATE_UP_6",
                "type": 0,
                "imageType": 0,
                "param": "限定寻访",
            },
            {"gachaObject": "TEXT", "type": 2, "imageType": 0, "param": "出现概率上升"},
            {
                "gachaObject": "UP_CHAR_WITH_LIMIT",
                "type": 0,
                "imageType": 0,
                "param": null,
            },
            {
                "gachaObject": "TEXT",
                "type": 1,
                "imageType": 0,
                "param": "全部可能出现的干员",
            },
            {"gachaObject": "AVAIL_CHAR", "type": 0, "imageType": 0, "param": null},
            {
                "gachaObject": "TEXT",
                "type": 0,
                "imageType": 0,
                "param": "该寻访为【限定寻访】",
            },
            {
                "gachaObject": "TEXT",
                "type": 5,
                "imageType": 0,
                "param": "【xxxx】为<@limtedGa.21>【限定寻访·xx】</>系列寻访。\r\n<@limtedGa.21>【限定寻访·xx】</>寻访为<@limtedGa.21>【限定寻访】</>。\r\n在所有<@limtedGa.21>【限定寻访】</>中，如果连续<@limtedGa.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@limtedGa.percent>2%</>提升至<@limtedGa.percent>4%</>，如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@limtedGa.percent>4%</>提升到<@limtedGa.percent>6%</>。依此类推，每次提高<@limtedGa.percent>2%</>获得6星干员的概率，直至达到<@limtedGa.percent>100%</>时必定获得6星干员。\r\n在任意两个不同的<@limtedGa.21>【限定寻访】</>中，没有获得6星干员的累计次数不会累计，该次数会因为<@limtedGa.21>【限定寻访】</>的结束而清零。因为累计次数而增加的获得概率，不会应用于接下来任意一次<@limtedGa.21>【限定寻访】</>。\r\n在所有<@limtedGa.21>【限定寻访】</>中，每进行一次寻访，可获取一张<@limtedGa.attention>【寻访数据契约】</>，寻访十次则可获取十张<@limtedGa.attention>【寻访数据契约】</>，<@limtedGa.attention>【寻访数据契约】</>可用于当期<@limtedGa.attention>【寻访数据契约交换所】</>兑换指定干员。\r\n在本期<@limtedGa.21>【限定寻访】</>中，累计寻访300次，可以额外获得限定干员斩业星熊（仅限一次）。该次6星限定干员的获取是额外赠送，不产出<@limtedGa.attention>【寻访数据契约】</>，同时也不会影响本期<@limtedGa.21>【限定寻访】</>获得下一个6星干员的概率。该累计次数会在本期<@limtedGa.21>【限定寻访】</>的结束时清零。\r\n<@limtedGa.attention>【注意1】</>任何时候在<@limtedGa.21>【限定寻访】</>中获得一位6星干员，则下一次在<@limtedGa.21>【限定寻访】</>中获得6星干员的概率将恢复到<@limtedGa.percent>2%</>。\r\n<@limtedGa.attention>【注意2】</>在当期<@limtedGa.21>【限定寻访】</>中所获得的<@limtedGa.attention>【寻访数据契约】</>存在使用期限。在当期<@limtedGa.attention>【寻访数据契约交换所】</>关闭后，剩余未兑换的<@limtedGa.attention>【寻访数据契约】</>将会被自动兑换成<@limtedGa.lAttention>【寻访参数模型】</>，每张<@limtedGa.attention>【寻访数据契约】</>自动兑换成六张<@limtedGa.lAttention>【寻访参数模型】</>。<@limtedGa.lAttention>【寻访参数模型】</>不存在使用期限，可用于<@limtedGa.lAttention>【寻访参数模型交换所】</>兑换指定物品。\r\n<@limtedGa.attention>【注意3】</><@limtedGa.percent>5</>倍权值指在6星干员概率分布中【xxx[限定]/xxx[限定]/xxx[限定]】的获得概率提高，而除【xxx[限定]/xxx】外的其他单个6星干员的获得概率相应降低，使得【xxx[限定]/xxx[限定]/xxx[限定]】单个干员的获得概率达到其他单个6星干员（除【xxx[限定]/xxx】外）的<@limtedGa.percent>5</>倍。",
            },
        ]

        if self.player_data.is_opening:
            pool = get_opening_pool(self.pool_id)
            if pool is not None and pool["gachaRuleType"] == "LIMITED":
                limit = pool["limitParam"]
                text = [
                    f'「{pool["gachaPoolName"]}」使用本池独立的六星保底和寻访计数。',
                    "每次寻访获得一张寻访数据契约。免费寻访、专用凭证和交换所沿用原档期。",
                ]
                if limit and limit["hasFreeChar"]:
                    operator = const_json_loader[CHARACTER_TABLE][limit["limitedCharId"]]["name"]
                    text.append(f'累计寻访 {limit["freeCount"]} 次可额外领取{operator}一次。')
                self.response["detailInfo"]["gachaObjList"][-1]["param"] = "\n".join(text)


def limited_claim(player_data, pool_id):
    pool = get_opening_pool(pool_id)
    if pool is None or pool["gachaRuleType"] != "LIMITED":
        return gacha_error(400, "gacha_pool_unavailable")
    if not opening_pool_is_live(pool):
        return gacha_error(400, "gacha_pool_closed")
    limit_param = pool["limitParam"]
    limited = player_data["gacha"]["limit"]
    if (
        not limit_param
        or not limit_param["hasFreeChar"]
        or pool_id not in limited
        or limited[pool_id]["poolCnt"] < limit_param["freeCount"]
        or limited[pool_id]["recruitedFreeChar"]
    ):
        return gacha_error(400, "gacha_free_char_unavailable")
    char_id = limit_param["limitedCharId"]
    reward = award_opening_operator(player_data, char_id)
    limited[pool_id]["recruitedFreeChar"] = True
    return {"items": [{"id": char_id, "type": "CHAR", "count": 1, "charGet": reward}]}
