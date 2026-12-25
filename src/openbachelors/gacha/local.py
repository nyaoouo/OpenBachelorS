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

    def draw_refusal(self):
        return None if any(self.tiers) else "gacha_pool_unavailable"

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
            _text(0, professions.PROGRESSION.title),
            _text(5, "活动干员通关该活动首关后入池，微型故事集干员解锁任意一篇后入池，已本地复刻的联动活动相同"
                     "（活动赠送干员除外）。没有对应活动的干员随主线章节入池。"
                     "\n星级概率与保底沿用职业寻访规则。同星级优先获得未拥有的干员，其次优先仍缺潜能信物的干员。"),
            *_progression_list(self.player_data),
        ]
        # A group type other than the asked one (0) makes the client drop its cached page, so the marks stay current.
        self.response["gachaObjGroupType"] = 1


def _text(style, param):
    # TEXT styles of the client: 0 title, 1 grey section heading, 5 body.
    return {"gachaObject": "TEXT", "type": style, "imageType": 0, "param": param}


def _names(char_ids):
    return "、".join(const_json_loader[CHARACTER_TABLE][char_id]["name"] for char_id in char_ids)


def _progression_list(player_data):
    """The detail sections: locked events and story sets, the main story, then what is unlocked."""
    unlocks = progression.event_unlocks(player_data)
    rows = []
    for heading, kind, opened in (
        ("待解锁 · 通关活动首关", "stage", False),
        ("待解锁 · 微型故事集，解锁任意一篇", "story", False),
    ):
        lines = [
            f"<@ga.subtitle>{title}</>：{_names(char_ids)}"
            for row_kind, title, char_ids, row_opened in unlocks if (row_kind, row_opened) == (kind, opened)
        ]
        if lines:
            rows += [_text(1, heading), _text(5, "\n".join(lines))]
    locked, code, added = progression.next_chapter_unlock(player_data)
    main = "通关主线章节首关，加入下一主线版本之前推出的无活动干员；通关最新一章首关后全部加入。"
    if not locked:
        main = "无对应活动的干员已全部入池。"
    elif code:
        main += f"\n下一批：通关<@ga.subtitle>{code}</>，加入{len(added)}名：{_names(added)}"
    rows += [_text(1, "主线"), _text(5, main)]
    lines = [
        f"{title}：{_names(char_ids)}" if kind == "stage" else f"故事集 {title}：{_names(char_ids)}"
        for kind, title, char_ids, opened in unlocks if opened
    ]
    if lines:
        rows += [_text(1, "已解锁"), _text(5, "\n".join(lines))]
    return rows
