"""The newbee pool 新人特惠寻访."""
from ..const.json_const import null
from ..const.filepath import GACHA_DATA
from ..util.const_json_loader import const_json_loader
from .base import AdvancedGachaSimpleManager, CharRarityRank


OPENING_NEWBEE_POOL_ID = "BOOT_0_1_3"


class AdvancedGachaNewbeeManager(AdvancedGachaSimpleManager):
    def get_basic_tier_6_pity(self):
        return 0

    def set_basic_tier_6_pity(self, basic_tier_6_pity):
        return

    def get_basic_tier_5_pity(self):
        return True

    def set_basic_tier_5_pity(self):
        return

    def get_boot_tier_6_pity_key(self):
        return "advanced_gacha_boot_tier_6_pity"

    def get_boot_tier_6_pity(self):
        boot_tier_6_pity_key = self.get_boot_tier_6_pity_key()

        return self.player_data.extra_save.save_obj.get(boot_tier_6_pity_key, False)

    def set_boot_tier_6_pity(self):
        boot_tier_6_pity_key = self.get_boot_tier_6_pity_key()

        self.player_data.extra_save.save_obj[boot_tier_6_pity_key] = True

    def get_boot_tier_5_pity_key(self):
        return "advanced_gacha_boot_tier_5_pity"

    def get_boot_tier_5_pity(self):
        boot_tier_5_pity_key = self.get_boot_tier_5_pity_key()

        return self.player_data.extra_save.save_obj.get(boot_tier_5_pity_key, False)

    def set_boot_tier_5_pity(self):
        boot_tier_5_pity_key = self.get_boot_tier_5_pity_key()

        self.player_data.extra_save.save_obj[boot_tier_5_pity_key] = True

    def pre_gacha_override(self):
        char_rarity_rank, char_id = super().pre_gacha_override()

        gacha_num = self.get_gacha_num()

        if gacha_num + 1 == 10:
            if not self.get_boot_tier_6_pity():
                char_rarity_rank = CharRarityRank.TIER_6
        elif gacha_num + 1 == 20:
            if not self.get_boot_tier_5_pity():
                char_rarity_rank = CharRarityRank.TIER_5

        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        cnt = self.player_data["gacha"]["newbee"]["cnt"] - 1
        self.player_data["gacha"]["newbee"]["cnt"] = cnt

        self.player_data["gacha"]["newbee"]["openFlag"] = int(cnt != 0)

        if char_rarity_rank == CharRarityRank.TIER_6:
            if not self.get_boot_tier_6_pity():
                self.set_boot_tier_6_pity()
            else:
                self.set_boot_tier_5_pity()
        elif char_rarity_rank == CharRarityRank.TIER_5:
            self.set_boot_tier_5_pity()

    def get_avail_char_info(self):
        gacha_data = const_json_loader[GACHA_DATA]
        return gacha_data["newbee_avail_char_info"]

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()

        self.response["detailInfo"]["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 3, "imageType": 0, "param": "卡池干员列表"},
            {
                "gachaObject": "TEXT",
                "type": 4,
                "imageType": 0,
                "param": "只包含为新人特别挑选的干员",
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
                "type": 3,
                "imageType": 0,
                "param": "该寻访为【新人特惠寻访】",
            },
            {
                "gachaObject": "TEXT",
                "type": 5,
                "imageType": 0,
                "param": "<@ga.nbGacha>【新人特惠寻访】</>中，每次寻访的价格低于<@ga.adGacha>【标准寻访】</>，能够获得的干员为特别指定，如上所列。",
            },
        ]
