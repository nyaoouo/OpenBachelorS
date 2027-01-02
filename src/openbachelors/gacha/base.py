"""Base managers of advancedGacha with the shared pity, and the reply shapes 寻访基类."""
from enum import IntEnum
from functools import cached_property, lru_cache
import random

from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import CHARACTER_TABLE, GACHA_POOL_JSON, GACHA_DATA
from ..util.const_json_loader import const_json_loader, ConstJson
from ..util.helper import get_char_num_id, get_random_key
from . import progression
from .schedule import is_schedulable, schedule_supported
from .supplements import pool_supplements, pool_up_supplements
from ..user.operator_reward import get_gacha_bonus_item
from .pools import pool_id_is_classic_dict


def get_gacha_char_obj(char_id):
    gacha_item_lst = []

    gacha_bonus_item = get_gacha_bonus_item(char_id)
    gacha_item_lst.append(gacha_bonus_item)

    character_table = const_json_loader[CHARACTER_TABLE]
    item_id = character_table[char_id]["potentialItemId"]
    if item_id:
        gacha_item_lst.append({"type": "MATERIAL", "id": item_id, "count": 1})

    gacha_char_obj = {
        "charInstId": get_char_num_id(char_id),
        "charId": char_id,
        "isNew": 0,
        "itemGet": gacha_item_lst,
        "logInfo": {},
    }

    return gacha_char_obj


def gacha_error(result, message):
    return JSONResponse({"result": result, "msg": message, "message": "server error"})


LOW_RARITY_SUPPLEMENT_RATE = 0.01


@lru_cache(maxsize=1)
def permanent_rosters():
    """Return the standard and Kernel rosters; a Kernel token in the character table marks a Kernel operator."""
    gacha_data = const_json_loader[GACHA_DATA]
    kernel = {}
    for char_id, character in const_json_loader[CHARACTER_TABLE]:
        if character["classicPotentialItemId"]:
            kernel.setdefault(character["rarity"], []).append(char_id)
    standard = gacha_data["normal_avail_char_info"].copy()
    for tier in ("TIER_6", "TIER_5"):
        # Kernel operators of 3 and 4 stars stay in the standard pools.
        standard[tier]["char_id_lst"] = [
            char_id for char_id in standard[tier]["char_id_lst"] if char_id not in kernel[tier]
        ]
    classic = {
        tier: {"char_id_lst": kernel[tier], **rate} for tier, rate in gacha_data["classic_avail_char_info"].copy().items()
    }
    return ConstJson(standard), ConstJson(classic)


class CharRarityRank(IntEnum):
    TIER_6 = 5
    TIER_5 = 4
    TIER_4 = 3
    TIER_3 = 2
    TIER_2 = 1
    TIER_1 = 0


class AdvancedGachaBasicManager:
    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        self.player_data = player_data
        self.request_json = request_json
        self.response = response

        self.pool_id = pool_id

        self.gacha_type = gacha_type

        self.is_classic = pool_id_is_classic_dict[pool_id]

    # override this
    def get_advanced_gacha_result(self):
        char_id = "char_1035_wisdel"

        return char_id

    def gacha_advancedGacha(self):
        char_id = self.get_advanced_gacha_result()

        gacha_char_obj = get_gacha_char_obj(char_id)

        self.response.update(
            {
                "result": 0,
                "charGet": gacha_char_obj,
            }
        )

    def gacha_tenAdvancedGacha(self):
        char_id_lst = [self.get_advanced_gacha_result() for i in range(10)]

        gacha_char_obj_lst = [get_gacha_char_obj(char_id) for char_id in char_id_lst]

        self.response.update(
            {
                "result": 0,
                "gachaResultList": gacha_char_obj_lst,
            }
        )

    # override this
    def gacha_getPoolDetail(self):
        gacha_pool = const_json_loader[GACHA_POOL_JSON]

        self.response.update(gacha_pool.copy())

    def gacha_choosePoolUp(self):
        self.player_data["gacha"][self.gacha_type][self.pool_id] = {
            "upChar": self.request_json["chooseChar"]
        }
        self.response.update(
            {
                "result": 0,
            }
        )

    def gacha_getFreeChar(self):
        pass

    def draw_refusal(self):
        """Why the pool takes no pull now, else None."""


class AdvancedGachaSimpleManager(AdvancedGachaBasicManager):
    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        self.override_avail_char_info = self.get_override_avail_char_info()

        self.override_up_char_info = self.get_override_up_char_info()
        self.opening_avail_char_info = None
        self.opening_up_char_info = None
        if self.player_data.is_opening and schedule_supported():
            up_supplements = pool_up_supplements(pool_id)
            self.opening_avail_char_info = self.get_opening_avail_char_info(
                (*pool_supplements(pool_id), *up_supplements)
            )
            self.opening_up_char_info = self.get_opening_up_char_info(up_supplements)

    def get_override_avail_char_info(self):
        gacha_data = const_json_loader[GACHA_DATA]
        if self.pool_id not in gacha_data["override_avail_char_info"]:
            return None

        override_avail_char_info = self.get_basic_avail_char_info().copy()
        override_avail_char_info.update(
            gacha_data["override_avail_char_info"][self.pool_id].copy()
        )
        return ConstJson(override_avail_char_info)

    def get_override_up_char_info(self):
        if self.gacha_type not in self.player_data["gacha"]:
            return None

        if self.pool_id not in self.player_data["gacha"][self.gacha_type]:
            return None

        if "upChar" not in self.player_data["gacha"][self.gacha_type][self.pool_id]:
            return None

        override_up_char_info = {}

        k_p_lst = [("5", 0.5), ("4", 0.5)]

        for k, p in k_p_lst:
            if k in self.player_data["gacha"][self.gacha_type][self.pool_id]["upChar"]:
                char_id_lst = self.player_data["gacha"][self.gacha_type][self.pool_id][
                    "upChar"
                ][k].copy()

                override_up_char_info[f"TIER_{int(k) + 1}"] = {
                    "char_id_lst": char_id_lst,
                    "percent": p / len(char_id_lst),
                }

        return ConstJson(override_up_char_info)

    def get_basic_tier_6_pity_key(self):
        if self.is_classic:
            return "advanced_gacha_classic_basic_tier_6_pity"
        else:
            return "advanced_gacha_normal_basic_tier_6_pity"

    def get_basic_tier_6_pity(self):
        basic_tier_6_pity_key = self.get_basic_tier_6_pity_key()

        return self.player_data.extra_save.save_obj.get(basic_tier_6_pity_key, 0)

    def set_basic_tier_6_pity(self, basic_tier_6_pity):
        basic_tier_6_pity_key = self.get_basic_tier_6_pity_key()
        self.player_data.extra_save.save_obj[basic_tier_6_pity_key] = basic_tier_6_pity

    BASIC_TIER_6_PITY_THRESHOLD = 50
    BASIC_TIER_6_PITY_PERCENT = 0.02

    def get_actual_tier_6_percent(self, orig_tier_6_percent):
        if not orig_tier_6_percent:
            return orig_tier_6_percent
        basic_tier_6_pity = self.get_basic_tier_6_pity()
        if basic_tier_6_pity < self.BASIC_TIER_6_PITY_THRESHOLD:
            return orig_tier_6_percent
        return orig_tier_6_percent + self.BASIC_TIER_6_PITY_PERCENT * (
            basic_tier_6_pity - self.BASIC_TIER_6_PITY_THRESHOLD + 1
        )

    def get_basic_avail_char_info(self):
        standard, classic = permanent_rosters()
        return classic if self.is_classic else standard

    def get_opening_avail_char_info(self, supplement_ids):
        if not supplement_ids:
            return None

        source = self.override_avail_char_info
        if source is None:
            source = self.get_basic_avail_char_info()
        available = source.copy()
        characters = const_json_loader[CHARACTER_TABLE]
        for char_id in supplement_ids:
            tier = characters[char_id]["rarity"]
            if tier not in available:
                available[tier] = {"char_id_lst": [], "total_percent": LOW_RARITY_SUPPLEMENT_RATE}
                available["TIER_3"]["total_percent"] -= LOW_RARITY_SUPPLEMENT_RATE
            ids = available[tier]["char_id_lst"]
            if char_id not in ids:
                ids.append(char_id)
        return ConstJson(available)

    def get_opening_up_char_info(self, supplement_ids):
        if not supplement_ids:
            return None

        characters = const_json_loader[CHARACTER_TABLE]
        by_tier = {}
        for char_id in supplement_ids:
            by_tier.setdefault(characters[char_id]["rarity"], []).append(char_id)

        rate_up = self.get_original_up_char_info().copy()
        for tier, char_ids in by_tier.items():
            original = rate_up.get(tier)
            if original:
                original_ids = original["char_id_lst"]
                share = original["percent"] * len(original_ids)
                char_ids = list(dict.fromkeys((*original_ids, *char_ids)))
            else:
                available = self.opening_avail_char_info[tier]["char_id_lst"].copy()
                share = 1.0 if set(char_ids) == set(available) else 0.5
            rate_up[tier] = {"char_id_lst": char_ids, "percent": share / len(char_ids)}
        return ConstJson(rate_up)

    @cached_property
    def progression_tiers(self):
        """The unlocked operators of 循迹寻访 by rarity while they replace those without rate-up, else None."""
        if not self.player_data.is_opening or not progression.load_progression_off_rate():
            return None
        return progression.eligible_tiers(self.player_data)

    def with_progression(self, avail_char_info):
        """The list as the setting of 循迹寻访 wants it; a rarity without an unlocked operator keeps its own."""
        if self.progression_tiers is None:
            return avail_char_info
        replaced, up_char_info = avail_char_info.copy(), self.get_up_char_info()
        for rank in CharRarityRank:
            if rank.name not in replaced:
                continue
            featured = up_char_info[rank.name]["char_id_lst"].copy() if rank.name in up_char_info else []
            if others := [char_id for char_id in self.progression_tiers[rank] if char_id not in featured]:
                replaced[rank.name]["char_id_lst"] = featured + others
        return ConstJson(replaced)

    def get_avail_char_info(self):
        if self.opening_avail_char_info is not None:
            return self.with_progression(self.opening_avail_char_info)
        if self.override_avail_char_info is not None:
            return self.with_progression(self.override_avail_char_info)
        return self.with_progression(self.get_basic_avail_char_info())

    def get_up_char_info(self):
        if self.opening_up_char_info is not None:
            return self.opening_up_char_info
        return self.get_original_up_char_info()

    def get_original_up_char_info(self):
        if self.override_up_char_info is not None:
            return self.override_up_char_info
        gacha_data = const_json_loader[GACHA_DATA]
        if self.pool_id in gacha_data["up_char_info"]:
            return gacha_data["up_char_info"][self.pool_id]
        return ConstJson({})

    def get_char_rarity_rank(self):
        avail_char_info = self.get_avail_char_info()
        char_rarity_rank_percent_dict = {}

        for char_rarity_rank in CharRarityRank:
            if char_rarity_rank.name in avail_char_info:
                char_rarity_rank_percent = avail_char_info[char_rarity_rank.name][
                    "total_percent"
                ]
            else:
                char_rarity_rank_percent = 0

            char_rarity_rank_percent_dict[char_rarity_rank] = char_rarity_rank_percent

        orig_tier_6_percent = char_rarity_rank_percent_dict[CharRarityRank.TIER_6]
        actual_tier_6_percent = self.get_actual_tier_6_percent(orig_tier_6_percent)
        char_rarity_rank_percent_dict[CharRarityRank.TIER_6] = actual_tier_6_percent

        char_rarity_rank = get_random_key(char_rarity_rank_percent_dict)

        if char_rarity_rank is None:
            char_rarity_rank = CharRarityRank.TIER_3

        return char_rarity_rank

    def get_up_char_id_if_lucky(self, char_rarity_rank):
        up_char_info = self.get_up_char_info()

        if char_rarity_rank.name not in up_char_info:
            return None

        up_char_id_percent_dict = {}
        for i, char_id in up_char_info[char_rarity_rank.name]["char_id_lst"]:
            up_char_id_percent_dict[char_id] = up_char_info[char_rarity_rank.name][
                "percent"
            ]

        return get_random_key(up_char_id_percent_dict)

    def get_avail_char_id_lst(self, char_rarity_rank):
        avail_char_info = self.get_avail_char_info()
        avail_char_id_lst = avail_char_info[char_rarity_rank.name]["char_id_lst"].copy()
        return avail_char_id_lst

    def get_avail_char_id(self, char_rarity_rank):
        avail_char_id_lst = self.get_avail_char_id_lst(char_rarity_rank)
        # Classic double pools share a client banner, so the schedule cannot identify them.
        is_classic_double = self.is_classic and self.gacha_type == "double"
        if is_classic_double or (self.player_data.is_opening and is_schedulable(self.pool_id)):
            up_char_info = self.get_up_char_info()
            if char_rarity_rank.name in up_char_info:
                featured = {
                    char_id for _, char_id in up_char_info[char_rarity_rank.name]["char_id_lst"]
                }
                avail_char_id_lst = [char_id for char_id in avail_char_id_lst if char_id not in featured]
        return random.choice(avail_char_id_lst)

    def get_gacha_num(self):
        return self.player_data.extra_save.save_obj.get(
            f"advanced_gacha_num_{self.pool_id}", 0
        )

    def set_gacha_num(self, gacha_num):
        self.player_data.extra_save.save_obj[f"advanced_gacha_num_{self.pool_id}"] = (
            gacha_num
        )

    BASIC_TIER_5_PITY_THRESHOLD = 10

    def get_basic_tier_5_pity_key(self):
        return f"advanced_gacha_basic_tier_5_pity_{self.pool_id}"

    def get_basic_tier_5_pity(self):
        basic_tier_5_pity_key = self.get_basic_tier_5_pity_key()

        return self.player_data.extra_save.save_obj.get(basic_tier_5_pity_key, False)

    def set_basic_tier_5_pity(self):
        basic_tier_5_pity_key = self.get_basic_tier_5_pity_key()
        self.player_data.extra_save.save_obj[basic_tier_5_pity_key] = True

    def post_gacha_operations(self, char_rarity_rank, char_id):
        if char_rarity_rank == CharRarityRank.TIER_6:
            basic_tier_6_pity = 0
        else:
            basic_tier_6_pity = self.get_basic_tier_6_pity() + 1

        self.set_basic_tier_6_pity(basic_tier_6_pity)

        gacha_num = self.get_gacha_num() + 1
        self.set_gacha_num(gacha_num)

        if char_rarity_rank >= CharRarityRank.TIER_5:
            self.set_basic_tier_5_pity()

        if self.pool_id not in self.player_data["gacha"]["normal"]:
            self.player_data["gacha"]["normal"][self.pool_id] = {
                "cnt": 0,
                "maxCnt": 10,
                "rarity": 4,
                "avail": true,
            }

        self.player_data["gacha"]["normal"][self.pool_id]["cnt"] = gacha_num
        self.player_data["gacha"]["normal"][self.pool_id][
            "avail"
        ] = not self.get_basic_tier_5_pity()

    def pre_gacha_override(self):
        char_rarity_rank = None
        char_id = None

        gacha_num = self.get_gacha_num()

        if gacha_num + 1 == self.BASIC_TIER_5_PITY_THRESHOLD:
            basic_tier_5_pity = self.get_basic_tier_5_pity()

            if not basic_tier_5_pity:
                char_rarity_rank = max(CharRarityRank.TIER_5, self.get_char_rarity_rank())

        return char_rarity_rank, char_id

    def post_gacha_override(self, char_rarity_rank, char_id):
        return char_rarity_rank, char_id

    def get_advanced_gacha_result(self):
        char_rarity_rank, char_id = self.pre_gacha_override()

        if char_rarity_rank is None:
            char_rarity_rank = self.get_char_rarity_rank()

        if char_id is None:
            char_id = self.get_up_char_id_if_lucky(char_rarity_rank)

        if char_id is None:
            char_id = self.get_avail_char_id(char_rarity_rank)

        char_rarity_rank, char_id = self.post_gacha_override(char_rarity_rank, char_id)

        self.post_gacha_operations(char_rarity_rank, char_id)

        return char_id

    def gacha_getPoolDetail(self):
        avail_char_info = self.get_avail_char_info()

        per_avail_list = []

        for char_tier_name, char_tier_obj in avail_char_info:
            per_avail_list.append(
                {
                    "rarityRank": CharRarityRank[char_tier_name].value,
                    "charIdList": char_tier_obj["char_id_lst"].copy(),
                    "totalPercent": char_tier_obj["total_percent"],
                }
            )

        up_char_info = self.get_up_char_info()

        per_char_list = []
        for char_tier_name, char_tier_obj in up_char_info:
            per_char_list.append(
                {
                    "rarityRank": CharRarityRank[char_tier_name].value,
                    "charIdList": char_tier_obj["char_id_lst"].copy(),
                    "percent": char_tier_obj["percent"],
                    "count": len(char_tier_obj["char_id_lst"]),
                }
            )

        if self.is_classic:
            gacha_obj_list = [
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "卡池干员列表",
                },
                {
                    "gachaObject": "RATE_UP_6",
                    "type": 0,
                    "imageType": 0,
                    "param": "中坚寻访",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 2,
                    "imageType": 0,
                    "param": "出现概率上升",
                },
                {"gachaObject": "UP_CHAR", "type": 0, "imageType": 0, "param": null},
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
                    "param": "该寻访为【中坚寻访】",
                },
            ]
        else:
            gacha_obj_list = [
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "卡池干员列表",
                },
                {
                    "gachaObject": "RATE_UP_6",
                    "type": 0,
                    "imageType": 0,
                    "param": "标准寻访",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 2,
                    "imageType": 0,
                    "param": "出现概率上升",
                },
                {"gachaObject": "UP_CHAR", "type": 0, "imageType": 0, "param": null},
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
                    "param": "该寻访为【标准寻访】",
                },
            ]

        self.response.update(
            {
                "detailInfo": {
                    "gachaObjGroups": null,
                    "availCharInfo": {"perAvailList": per_avail_list},
                    "upCharInfo": {"perCharList": per_char_list},
                    "limitedChar": null,
                    "weightUpCharInfoList": null,
                    "gachaObjList": gacha_obj_list,
                },
                "gachaObjGroupType": 0,
                "hasRateUp": false,
            }
        )
