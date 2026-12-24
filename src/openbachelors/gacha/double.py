"""gachaRuleType DOUBLE and CLASSIC_DOUBLE 标准选调与中坚选调."""
import logging
import random

from ..const.json_const import null
from .base import AdvancedGachaSimpleManager, CharRarityRank


logger = logging.getLogger(__name__)


class AdvancedGachaDoubleManager(AdvancedGachaSimpleManager):
    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        up_char_info = self.get_original_up_char_info()

        self.is_valid_pool = True
        if (
            CharRarityRank.TIER_6.name not in up_char_info
            or len(up_char_info[CharRarityRank.TIER_6.name]["char_id_lst"]) != 2
        ):
            self.is_valid_pool = False

        if not self.is_valid_pool:
            logger.warning(f"double pool {self.pool_id} misconfigured")

    def get_double_char_id_lst(self):
        double_char_id_lst_key = f"advanced_gacha_double_char_id_lst_{self.pool_id}"
        if double_char_id_lst_key not in self.player_data.extra_save.save_obj:
            up_char_info = self.get_original_up_char_info()
            char_id_lst = up_char_info[CharRarityRank.TIER_6.name]["char_id_lst"].copy()
            random.shuffle(char_id_lst)
            self.player_data.extra_save.save_obj[double_char_id_lst_key] = char_id_lst
        return self.player_data.extra_save.save_obj[double_char_id_lst_key]

    def get_is_x_taken_key(self, x):
        return f"advanced_gacha_is_{x}_taken_{self.pool_id}"

    def get_is_x_taken(self, x):
        is_x_taken_key = self.get_is_x_taken_key(x)

        return self.player_data.extra_save.save_obj.get(is_x_taken_key, False)

    def set_is_x_taken(self, x, is_x_taken):
        is_x_taken_key = self.get_is_x_taken_key(x)

        self.player_data.extra_save.save_obj[is_x_taken_key] = is_x_taken

    def post_gacha_override(self, char_rarity_rank, char_id):
        char_rarity_rank, char_id = super().post_gacha_override(
            char_rarity_rank, char_id
        )

        if not self.is_valid_pool:
            return char_rarity_rank, char_id

        gacha_num = self.get_gacha_num()

        if char_rarity_rank == CharRarityRank.TIER_6:
            if gacha_num >= 150 and not self.get_is_x_taken(0):
                char_id = self.get_double_char_id_lst()[0]
                self.set_is_x_taken(0, True)
            elif gacha_num >= 300 and not self.get_is_x_taken(1):
                char_id = self.get_double_char_id_lst()[1]
                self.set_is_x_taken(1, True)
        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        if not self.is_valid_pool:
            return

        if self.pool_id not in self.player_data["gacha"]["double"]:
            self.player_data["gacha"]["double"][self.pool_id] = {
                "showCnt": 0,
                "hitCharState": 0,
                "hitCharId": null,
            }

        gacha_num = self.get_gacha_num()

        if gacha_num < 300:
            self.player_data["gacha"]["double"][self.pool_id]["showCnt"] = gacha_num
        else:
            self.player_data["gacha"]["double"][self.pool_id]["showCnt"] = -1

        if gacha_num == 150:
            self.player_data["gacha"]["double"][self.pool_id]["hitCharState"] = 1
        elif gacha_num == 300:
            self.player_data["gacha"]["double"][self.pool_id]["hitCharState"] = 2
            self.player_data["gacha"]["double"][self.pool_id]["hitCharId"] = (
                self.get_double_char_id_lst()[1]
            )
        elif char_rarity_rank == CharRarityRank.TIER_6:
            self.player_data["gacha"]["double"][self.pool_id]["hitCharState"] = 0
            self.player_data["gacha"]["double"][self.pool_id]["hitCharId"] = null

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()

        gacha_obj_list = self.response["detailInfo"]["gachaObjList"]

        if self.is_classic:
            gacha_obj_list += [
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "在所有<@ga.adGacha>【中坚寻访】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@ga.percent>4%</>提升到<@ga.percent>6%</>。依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。\n在任何一个<@ga.adGacha>【中坚寻访】</>中，没有获得6星干员时，都会累积次数，该次数不会因为<@ga.adGacha>【中坚寻访】</>的结束而清零。因为累积次数而增加的获得概率，也会应用于接下来任意一次<@ga.adGacha>【中坚寻访】</>。\n<@ga.attention>【注意】</>任何时候在任意一个<@ga.adGacha>【中坚寻访】</>中获得6星干员，后续在<@ga.adGacha>【中坚寻访】</>中获得6星干员的概率将恢复到<@ga.percent>2%</>。\n\n<@ga.attention>【中坚选调】</>在本期<@ga.adGacha>【中坚寻访】</>中，累计寻访<@ga.attention>150</>次后，则下次招募到的六星干员必定为本期出率上升的六星干员之一（仅限一次）。累计寻访<@ga.attention>300</>次后，则下次招募到的六星干员必定为本期出率上升的另一名六星干员（仅限一次）。\n<@ga.attention>【注意】</>该累计次数会在本期<@ga.adGacha>【中坚寻访】</>的结束时清零。",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "【通用凭证】获取规则",
                },
                {"gachaObject": "IMAGE", "type": 0, "imageType": 0, "param": null},
            ]

        else:
            gacha_obj_list.append(
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "在所有<@ga.adGacha>【标准寻访】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@ga.percent>4%</>提升到<@ga.percent>6%</>。依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。\n在任何一个<@ga.adGacha>【标准寻访】</>中，没有获得6星干员时，都会累积次数，该次数不会因为<@ga.adGacha>【标准寻访】</>的结束而清零。因为累积次数而增加的获得概率，也会应用于接下来任意一次<@ga.adGacha>【标准寻访】</>。\n<@ga.attention>【注意】</>任何时候在任意一个<@ga.adGacha>【标准寻访】</>中获得6星干员，后续在<@ga.adGacha>【标准寻访】</>中获得6星干员的概率将恢复到<@ga.percent>2%</>。\n\n<@ga.attention>【标准选调】</>在本期<@ga.adGacha>【标准寻访】</>中，累计寻访<@ga.attention>150</>次后，则下次招募到的六星干员必定为本期出率上升的六星干员之一（仅限一次）。累计寻访<@ga.attention>300</>次后，则下次招募到的六星干员必定为本期出率上升的另一名六星干员（仅限一次）。\n<@ga.attention>【注意】</>该累计次数会在本期<@ga.adGacha>【标准寻访】</>的结束时清零。",
                }
            )

        self.response["detailInfo"]["gachaObjList"] = gacha_obj_list
