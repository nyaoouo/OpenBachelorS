"""Local headhunting pools 本地寻访: by profession and by stage progression."""
import random

from ..const.json_const import null
from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader, ConstJson
from . import professions
from . import progression
from .base import AdvancedGachaSimpleManager, CharRarityRank


def _set_profession_display_count(player_data, pool_id, count):
    # The double-pool widget reads this state. Keep its target-selector state inactive.
    player_data["gacha"]["double"][pool_id] = {"showCnt": count, "hitCharState": 0, "hitCharId": null}


def sync_profession_pity(player_data):
    saved = player_data.extra_save.save_obj
    for pool_id in professions.LOCAL_POOLS:
        key = professions.pity_key(pool_id)
        if key in saved:
            _set_profession_display_count(player_data, pool_id, saved[key])


class LocalGachaManager(AdvancedGachaSimpleManager):
    def __init__(self, player_data, request_json, response, pool, tiers):
        super().__init__(player_data, request_json, response, pool.id, "normal")
        self.pool = pool
        self.tiers = tiers
        self.rates = [points / 100 for points in professions.rate_points(self.tiers)]

    def get_basic_tier_6_pity_key(self):
        return professions.pity_key(self.pool_id)

    def set_basic_tier_6_pity(self, basic_tier_6_pity):
        super().set_basic_tier_6_pity(basic_tier_6_pity)
        _set_profession_display_count(self.player_data, self.pool_id, basic_tier_6_pity)

    def get_avail_char_info(self):
        return ConstJson({
            rank.name: {"char_id_lst": self.tiers[rank], "total_percent": self.rates[rank]}
            for rank in CharRarityRank if self.tiers[rank]
        })

    def get_up_char_info(self):
        return ConstJson({
            rank.name: {"char_id_lst": self.tiers[rank], "percent": 1 / len(self.tiers[rank])}
            for rank in CharRarityRank if self.tiers[rank]
        })

    def get_char_rarity_rank(self):
        ranks = tuple(reversed(CharRarityRank))
        base_six = self.rates[CharRarityRank.TIER_6]
        six = min(self.get_actual_tier_6_percent(base_six), 1.0)
        scale = (1 - six) / (1 - base_six)
        weights = [rate * scale for rate in self.rates[:-1]] + [six]
        return random.choices(ranks, weights=weights)[0]

    def get_up_char_id_if_lucky(self, char_rarity_rank):
        return random.choice(self.tiers[char_rarity_rank])

    def pre_gacha_override(self):
        rank, char_id = super().pre_gacha_override()
        if rank is not None:
            rank = max(rank, self.get_char_rarity_rank())
        return rank, char_id


class ProfessionGachaManager(LocalGachaManager):
    def __init__(self, player_data, request_json, response, pool):
        super().__init__(player_data, request_json, response, pool, pool.roster())

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        detail = self.response["detailInfo"]
        # The native availability grid has no 1★/2★ cells. List those operators in text.
        low_tiers = [
            f"{rank + 1}★ " + "、".join(const_json_loader[CHARACTER_TABLE][char_id]["name"] for char_id in self.tiers[rank])
            for rank in (CharRarityRank.TIER_2, CharRarityRank.TIER_1) if self.tiers[rank]
        ]
        detail["availCharInfo"]["perAvailList"] = [
            row for row in detail["availCharInfo"]["perAvailList"] if row["rarityRank"] >= CharRarityRank.TIER_3
        ]
        rates = " · ".join(
            f"{rank + 1}★ {self.rates[rank]:.0%}" for rank in CharRarityRank if self.tiers[rank]
        )
        pity = self.get_basic_tier_6_pity()
        next_six = min(self.get_actual_tier_6_percent(self.rates[CharRarityRank.TIER_6]), 1.0)
        detail["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 0, "imageType": 0, "param": self.pool.title},
            {"gachaObject": "TEXT", "type": 5, "imageType": 0,
             "param": f"全{self.pool.label}干员出率提升，含非联动限定。同星级干员等概率。\n基础出率 {rates}"
                      "\n前10次至少获得一名5★或6★干员。连续50次未获得6★后，每次增加2个百分点。"
                      f"\n本池连续未出6★ {pity} 次，下一抽6★概率 {next_six:.0%}。"},
            {"gachaObject": "AVAIL_CHAR", "type": 0, "imageType": 0, "param": null},
        ]
        if low_tiers:
            detail["gachaObjList"].append({
                "gachaObject": "TEXT", "type": 5, "imageType": 0, "param": "\n".join(low_tiers),
            })


class ProgressionGachaManager(LocalGachaManager):
    def __init__(self, player_data, request_json, response):
        super().__init__(player_data, request_json, response, professions.PROGRESSION,
                         progression.eligible_tiers(player_data))

    def pre_gacha_override(self):
        # Older accounts may already have passed their tenth draw without an operator of 5★ or above.
        if self.get_gacha_num() >= self.BASIC_TIER_5_PITY_THRESHOLD and not self.get_basic_tier_5_pity():
            return max(CharRarityRank.TIER_5, self.get_char_rarity_rank()), None
        return super().pre_gacha_override()

    def get_up_char_id_if_lucky(self, char_rarity_rank):
        return random.choice(progression.priority_candidates(self.player_data, self.tiers[char_rarity_rank]))

    def get_avail_char_info(self):
        return ConstJson({})

    def get_up_char_info(self):
        return ConstJson({})

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        self.response["detailInfo"]["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 0, "imageType": 0, "param": professions.PROGRESSION.title},
            {"gachaObject": "TEXT", "type": 5, "imageType": 0,
             "param": "通关常驻或本地复刻活动首关，或解锁微型故事集任意一篇，可解锁对应干员。其余干员随主线版本解锁。"
                      "\n已本地复刻的联动寻访干员同样按活动首关解锁，活动赠送干员除外。"
                      "\n星级概率与保底沿用职业寻访规则。同星级优先获得未拥有的干员，其次优先仍缺潜能信物的干员。"},
        ]
