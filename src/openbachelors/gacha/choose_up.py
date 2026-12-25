"""gachaRuleType FESCLASSIC 中坚甄选 and SPECIAL 定向甄选: rate-up operators the account chooses once."""
import random

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from ..const.json_const import null
from ..util.const_json_loader import const_json_loader, ConstJson
from .base import AdvancedGachaSimpleManager, CharRarityRank, gacha_error
from .pools import get_opening_pool
from .schedule import pool_is_live, pool_live_window


# The client's keys of chooseChar and upChar are rarity ranks as strings, the 6-stars first.
RANKS = ("5", "4")


def _text(style, param):
    return {"gachaObject": "TEXT", "type": style, "imageType": 0, "param": param}


def _view(kind, param=null):
    return {"gachaObject": kind, "type": 0, "imageType": 0, "param": param}


class ChooseUpGachaManager(AdvancedGachaSimpleManager):
    counts: dict[str, int]
    # Reply gachaObjGroupType before the choice; the one after it is the next number.
    group_type: int

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        self.pool = get_opening_pool(pool_id)
        self.meta = self.pool["dynMeta"].copy()
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

    def candidates(self, rank):
        return self.meta["rarityPickCharDict"][CharRarityRank(int(rank)).name]

    def chosen(self):
        """The saved choice as rank -> operator ids, else None."""
        gacha = self.player_data["gacha"]
        if self.gacha_type not in gacha or self.pool_id not in gacha[self.gacha_type]:
            return None
        up_char = gacha[self.gacha_type][self.pool_id]["upChar"]
        return {rank: list(up_char[rank].copy()) for rank in RANKS}

    def per_char_percent(self, rank):
        raise NotImplementedError

    def choose(self, choice):
        """Save the choice once; the reason when it is refused."""
        if self.chosen() is not None:
            return "gacha_up_char_already_chosen"
        if not isinstance(choice, dict) or set(choice) != set(RANKS):
            return "gacha_up_char_invalid"
        for rank in RANKS:
            ids = choice[rank]
            if (
                not isinstance(ids, list) or len(ids) != self.counts[rank]
                or not all(isinstance(char_id, str) and char_id in self.candidates(rank) for char_id in ids)
                or len(set(ids)) != len(ids)
            ):
                return "gacha_up_char_invalid"
        gacha = self.player_data["gacha"]
        if self.gacha_type not in gacha:
            gacha[self.gacha_type] = {}
        gacha[self.gacha_type][self.pool_id] = {"upChar": {rank: choice[rank] for rank in RANKS}}
        return None

    def draw_refusal(self):
        return "gacha_up_char_not_chosen" if self.chosen() is None else None

    def get_override_up_char_info(self):
        chosen = self.chosen()
        if chosen is None:
            return ConstJson({})
        return ConstJson({
            CharRarityRank(int(rank)).name: {"char_id_lst": ids, "percent": self.per_char_percent(rank)}
            for rank, ids in chosen.items()
        })

    def get_avail_char_info(self):
        available = super().get_avail_char_info().copy()
        for rank, ids in (self.chosen() or {}).items():
            listed = available[CharRarityRank(int(rank)).name]["char_id_lst"]
            listed.extend(char_id for char_id in ids if char_id not in listed)
        return ConstJson(available)

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        chosen = self.chosen() is not None
        self.response["detailInfo"]["gachaObjList"] = self.detail_rows(chosen)
        self.response["gachaObjGroupType"] = self.group_type + chosen

    def detail_rows(self, chosen):
        raise NotImplementedError


class FesClassicGachaManager(ChooseUpGachaManager):
    counts = {"5": 2, "4": 3}
    group_type = 1

    def per_char_percent(self, rank):
        return self.meta["pickUpPerCharPercent"][CharRarityRank(int(rank)).name]

    def detail_rows(self, chosen):
        up = (
            [_text(2, "出现概率上升"), _view("FES_CLASSIC_UP_CHAR", self.pool_id)] if chosen
            else [_text(1, "甄选范围"), _view("FES_CLASSIC_CHAR", self.pool_id)]
        )
        return [
            _text(0, "卡池干员列表"),
            _view("RATE_UP_6", "中坚甄选"),
            *up,
            _text(1, "全部可能出现的干员"),
            _view("AVAIL_CHAR"),
            _text(0, "该寻访为【中坚甄选】"),
            _text(5, self.meta["chooseRuleConst"] + "\n【中坚甄选】继承【中坚寻访】的6星干员获得概率。"
                     "连续50次未获得6星干员后，每次提高2%。"),
            _text(0, "【通用凭证】获取规则"),
            _view("IMAGE"),
        ]


class SpecialGachaManager(ChooseUpGachaManager):
    counts = {"5": 3, "4": 3}
    group_type = 3

    def per_char_percent(self, rank):
        return const_json_loader[GACHA_TABLE]["specialGachaPercentDict"][rank] / self.counts[rank]

    def get_avail_char_info(self):
        available = super().get_avail_char_info().copy()
        # Only the chosen 6-stars can appear; before the choice the page lists every candidate.
        chosen = self.chosen()
        available["TIER_6"]["char_id_lst"] = chosen["5"] if chosen else list(self.candidates("5").copy())
        return ConstJson(available)

    def get_up_char_id_if_lucky(self, char_rarity_rank):
        chosen = self.chosen()
        # A full share must not fall through to the unfeatured list, which is empty.
        if char_rarity_rank == CharRarityRank.TIER_6 and self.per_char_percent("5") * self.counts["5"] > 0.999:
            return random.choice(chosen["5"])
        return super().get_up_char_id_if_lucky(char_rarity_rank)

    def detail_rows(self, chosen):
        shared = "\n本寻访为【标准寻访】，与其他【标准寻访】共用6星干员获得概率的累计次数。"
        rules = _text(5, self.meta["detailInfo"] + shared)
        if not chosen:
            return [_text(0, "卡池干员列表"), _view("SPECIAL_PICKUP_CHAR", self.pool_id), rules]
        return [
            _text(0, "卡池干员列表"),
            _text(2, "出现概率上升"),
            _view("SPECIAL_PICKUP_SELECT_CHAR", self.pool_id),
            _text(1, "全部可能出现的干员"),
            _view("SPECIAL_PICKUP_AVAIL_CHAR", self.pool_id),
            _text(0, "该寻访为【定向甄选】"),
            rules,
        ]


CHOOSE_UP_MANAGERS = {"FESCLASSIC": FesClassicGachaManager, "SPECIAL": SpecialGachaManager}


def choose_pool_up(player_data, request_json):
    """/gacha/choosePoolUp of an opening account."""
    pool_id = request_json.get("poolId")
    pool = get_opening_pool(pool_id) if isinstance(pool_id, str) else None
    if pool is None or pool["gachaRuleType"] not in CHOOSE_UP_MANAGERS:
        return gacha_error(400, "gacha_pool_unavailable")
    if not pool_is_live(pool):
        return gacha_error(400, "gacha_pool_closed")
    gacha_type = "fesClassic" if pool["gachaRuleType"] == "FESCLASSIC" else "special"
    manager = CHOOSE_UP_MANAGERS[pool["gachaRuleType"]](player_data, request_json, {}, pool_id, gacha_type)
    reason = manager.choose(request_json.get("chooseChar"))
    if reason is not None:
        return gacha_error(400, reason)
    return {"result": 0}


def fes_classic_pairs(player_data, timestamp):
    """(pool id, (6-star, 5-star), start, end) each live 中坚甄选 puts in the certificate shops."""
    for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]:
        if pool["gachaRuleType"] != "FESCLASSIC":
            continue
        window = pool_live_window(pool, timestamp)
        if window is None:
            continue
        saved = player_data["gacha"]["fesClassic"] if "fesClassic" in player_data["gacha"] else {}
        if pool["gachaPoolId"] not in saved:
            continue
        up_char = saved[pool["gachaPoolId"]]["upChar"]
        pair = tuple(up_char[rank][0] for rank in RANKS)
        if all(char_id in const_json_loader[CHARACTER_TABLE] for char_id in pair):
            yield pool["gachaPoolId"], pair, *window
