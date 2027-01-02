"""gachaRuleType ATTAIN and CLASSIC_ATTAIN 新年寻访."""
from functools import lru_cache
import logging
import random

from ..const.filepath import GACHA_TABLE
from ..features.stage_cutoff.resolver import release_times
from ..util.const_json_loader import const_json_loader, ConstJson
from ..util.helper import get_char_num_id
from .base import CharRarityRank
from .normal import AdvancedGachaNormalManager


logger = logging.getLogger(__name__)


@lru_cache
def attain_pool_param(pool_id):
    """(6-star ids, how many of the first 6-stars must be new) from the pool's table row."""
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if pool["gachaPoolId"] == pool_id:
            meta = pool["dynMeta"].copy() if pool["dynMeta"] else {}
            return tuple(meta.get("attainRare6CharList") or ()), meta.get("attainRare6Num", 1)
    return (), 1


def attain_pity_key(pool_id):
    return f"advanced_gacha_attain_basic_tier_6_pity_{pool_id}"


class AdvancedGachaAttainManager(AdvancedGachaNormalManager):
    """New Year headhunting: the first 6-star is one the player does not own yet."""

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)
        self.attain_char_ids, self.attain_count = attain_pool_param(pool_id)
        if not self.attain_char_ids:
            logger.warning(f"attain pool {pool_id} misconfigured")

    def get_basic_tier_6_pity_key(self):
        return attain_pity_key(self.pool_id)

    def get_avail_char_info(self):
        available = self.with_progression(self.get_basic_avail_char_info()).copy()
        if not self.attain_char_ids:
            return ConstJson(available)
        available["TIER_6"]["char_id_lst"] = list(self.attain_char_ids)
        if not self.is_classic and self.progression_tiers is None:
            # The standard roster stops at the release of the newest listed 6-star.
            releases = release_times()
            newest = max((releases[char_id] for char_id in self.attain_char_ids if char_id in releases), default=None)
            if newest is not None:
                for tier in ("TIER_5", "TIER_4", "TIER_3"):
                    available[tier]["char_id_lst"] = [
                        char_id for char_id in available[tier]["char_id_lst"]
                        if char_id in releases and releases[char_id] <= newest
                    ] or available[tier]["char_id_lst"]
        return ConstJson(available)

    def get_attain_count(self):
        attained = self.player_data["gacha"]["attain"]
        return attained[self.pool_id]["attain6Count"] if self.pool_id in attained else self.attain_count

    def get_avail_char_id(self, char_rarity_rank):
        if char_rarity_rank == CharRarityRank.TIER_6 and self.get_attain_count() > 0:
            owned = self.player_data["troop"]["chars"]
            missing = [
                char_id for char_id in self.get_avail_char_id_lst(char_rarity_rank)
                if str(get_char_num_id(char_id)) not in owned
            ]
            if missing:
                return random.choice(missing)
        return super().get_avail_char_id(char_rarity_rank)

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)
        # The client counts down: it shows the guarantee until attain6Count reaches 0.
        count = self.get_attain_count()
        if char_rarity_rank == CharRarityRank.TIER_6:
            count = max(count - 1, 0)
        self.player_data["gacha"]["attain"][self.pool_id] = {"attain6Count": count}

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        name = next(
            pool["gachaPoolName"] for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
            if pool["gachaPoolId"] == self.pool_id
        )
        scope = "中坚寻访" if self.is_classic else "标准寻访"
        rules = (
            f"在<@ga.adGacha>【{name}】</>中，首次获得的6星干员<@ga.attention>必定为可出现的干员中未获得过的6星干员</>。"
            "如果可出现的6星干员均已获得，则首次获得的6星干员为可出现的6星干员中的一位。\n"
            f"在<@ga.adGacha>【{name}】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，"
            "则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。"
            "依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。"
            "获得6星干员后，概率恢复到<@ga.percent>2%</>。\n"
            f"<@ga.attention>【注意】</>没有获得6星干员的累计次数只在本次寻访中有效，寻访结束时清零，"
            f"不与<@ga.adGacha>【{scope}】</>及其他寻访互相累计。"
        )
        rows = [
            {**row, "param": rules} if row["type"] == 5
            else {**row, "param": f"该寻访为【{name}】"} if (row["param"] or "").startswith("该寻访为") else row
            for row in self.response["detailInfo"]["gachaObjList"]
        ]
        # The client splits the two titles at the semicolon and lists the pool's 6-stars the player lacks.
        rows.insert(1, {
            "gachaObject": "ATTAIN_CHAR", "type": 0, "imageType": 0,
            "param": "首次获得的6星干员;必定为以下未获得过的干员之一",
        })
        self.response["detailInfo"]["gachaObjList"] = rows
