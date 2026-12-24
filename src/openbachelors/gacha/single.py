"""gachaRuleType SINGLE 定向选调."""
import logging

from ..const.json_const import false
from .base import AdvancedGachaSimpleManager, CharRarityRank


logger = logging.getLogger(__name__)


class AdvancedGachaSingleManager(AdvancedGachaSimpleManager):
    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        up_char_info = self.get_original_up_char_info()

        self.is_valid_pool = True
        if (
            CharRarityRank.TIER_6.name not in up_char_info
            or len(up_char_info[CharRarityRank.TIER_6.name]["char_id_lst"]) != 1
        ):
            self.is_valid_pool = False

        if not self.is_valid_pool:
            logger.warning(f"single pool {self.pool_id} misconfigured")

        if self.is_valid_pool:
            self.single_char_id = up_char_info[CharRarityRank.TIER_6.name][
                "char_id_lst"
            ][0]

    def get_single_pity_key(self):
        return f"advanced_gacha_single_pity_{self.pool_id}"

    def get_single_pity(self):
        single_pity_key = self.get_single_pity_key()

        return self.player_data.extra_save.save_obj.get(single_pity_key, 0)

    def set_single_pity(self, single_pity):
        single_pity_key = self.get_single_pity_key()

        self.player_data.extra_save.save_obj[single_pity_key] = single_pity

    def post_gacha_override(self, char_rarity_rank, char_id):
        char_rarity_rank, char_id = super().post_gacha_override(
            char_rarity_rank, char_id
        )

        if not self.is_valid_pool:
            return char_rarity_rank, char_id

        single_pity = self.get_single_pity()
        if single_pity >= 150 and char_rarity_rank == CharRarityRank.TIER_6:
            char_id = self.single_char_id

        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        if not self.is_valid_pool:
            return

        if self.pool_id not in self.player_data["gacha"]["single"]:
            self.player_data["gacha"]["single"][self.pool_id] = {
                "singleEnsureCnt": 0,
                "singleEnsureUse": false,
                "singleEnsureChar": self.single_char_id,
            }

        single_pity = self.get_single_pity()
        if single_pity != -1:
            if single_pity >= 150 and char_rarity_rank == CharRarityRank.TIER_6:
                single_pity = -1
            elif char_id == self.single_char_id:
                single_pity = 0
            else:
                single_pity += 1
            self.set_single_pity(single_pity)

        if single_pity >= 150:
            single_ensure_cnt = -1
        else:
            single_ensure_cnt = single_pity

        self.player_data["gacha"]["single"][self.pool_id]["singleEnsureCnt"] = (
            single_ensure_cnt
        )
        self.player_data["gacha"]["single"][self.pool_id]["singleEnsureUse"] = (
            single_pity == -1
        )

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()

        gacha_obj_list = self.response["detailInfo"]["gachaObjList"]

        gacha_obj_list.append(
            {
                "gachaObject": "TEXT",
                "type": 5,
                "imageType": 0,
                "param": "在所有<@ga.adGacha>【标准寻访】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@ga.percent>4%</>提升到<@ga.percent>6%</>。依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。\n在任何一个<@ga.adGacha>【标准寻访】</>中，没有获得6星干员时，都会累积次数，该次数不会因为<@ga.adGacha>【标准寻访】</>的结束而清零。因为累积次数而增加的获得概率，也会应用于接下来任意一次<@ga.adGacha>【标准寻访】</>。\n<@ga.attention>【注意】</>任何时候在任意一个<@ga.adGacha>【标准寻访】</>中获得6星干员，后续在<@ga.adGacha>【标准寻访】</>中获得6星干员的概率将恢复到<@ga.percent>2%</>。\n\n<@ga.attention>【定向选调】</>在本期寻访中，如果连续<@ga.percent>150</>次没有获得本期出率上升的六星干员，则下一次招募到的六星干员<@ga.attention>必定为本期出率上升的六星干员</>。该机制在本期寻访中仅生效一次。\n本期寻访的<@ga.attention>【定向选调】</>累计次数会在寻访结束时清零，不会累计到后续的其他<@ga.adGacha>【标准寻访】</>中。",
            }
        )

        self.response["detailInfo"]["gachaObjList"] = gacha_obj_list
