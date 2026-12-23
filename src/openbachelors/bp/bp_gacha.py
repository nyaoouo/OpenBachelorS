from enum import IntEnum
from functools import lru_cache, partial
import random
import logging
import re

from fastapi import APIRouter, HTTPException
from fastapi import Request
from fastapi.responses import JSONResponse

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    CHARACTER_TABLE,
    GAMEDATA_CONST,
    GACHA_POOL_JSON,
    GACHA_TABLE,
    GACHA_DATA,
)
from ..features.stage_cutoff.resolver import release_times
from ..util.const_json_loader import const_json_loader, ConstJson
from ..util.player_data import player_data_decorator, char_id_lst as player_char_id_lst
from ..util.helper import (
    get_char_num_id,
    get_random_key,
    get_char_str_tag_lst,
    get_str_tag_dict,
)
from ..util.faketime import faketime
from ..util import gacha_professions as professions
from ..util import gacha_progression as progression
from ..util.gacha_schedule import RETIRED_POOLS, history_catalog, is_schedulable, schedule_supported
from ..util.gacha_schedule import pool_is_live as opening_pool_is_live
from ..util.gacha_supplements import pool_supplements, pool_up_supplements
from ..util.opening_base_clock import sync_opening_base_clock
from ..util.opening_draw_history import record_draw
from ..util.opening_guide import is_opening_feature_unlocked
from ..util.opening_hire import sync_opening_hire
from ..util.opening_mission import opening_mission_day, record_opening_mission_progress
from ..util.opening_recruitment import load_guaranteed_senior_tags
from ..util.opening_voucher_shop import refresh_contract_wallet
from ..util.opening_workforce import sync_workforce
from ..util.operator_reward import award_opening_operator, get_gacha_bonus_item
from ..util.admin_gacha import (
    ADMIN_POOL_RULE,
    drawable_override_rows,
    get_pool_override,
    roll_pool_override,
)

logger = logging.getLogger(__name__)

router = APIRouter()

LINKAGE_ONCE_RULE = "LINKAGE_R6_01"
LINKAGE_HUNT_RULE = "LINKAGE_MH_01"
LINKAGE_LOOP_RULE = "LINKAGE_LOOP6_NEW5"
LINKAGE_ONCE_RULES = {LINKAGE_ONCE_RULE, LINKAGE_HUNT_RULE}
LINKAGE_RULES = LINKAGE_ONCE_RULES | {LINKAGE_LOOP_RULE}


@router.post("/gacha/syncNormalGacha")
@player_data_decorator
async def gacha_syncNormalGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        sync_opening_recruit_slots(player_data)
        sync_opening_base_clock(player_data, int(faketime()))
        refresh_opening_free_pulls(player_data, int(faketime()))
    response = {}
    return response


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


class NormalGachaBasicManager:
    def __init__(self, player_data, request_json, response):
        self.player_data = player_data
        self.request_json = request_json
        self.response = response

        self.slot_id = self.request_json["slotId"]

    # override this
    def get_refreshed_tag_lst(self):
        refreshed_tag_lst = [11, 2, 10, 19]
        return refreshed_tag_lst

    def refresh_tag_lst(self):
        refreshed_tag_lst = self.get_refreshed_tag_lst()
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)]["tags"] = (
            refreshed_tag_lst
        )

    def gacha_normalGacha(self):
        t = int(faketime())

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)]["state"] = 2

        selected_tag_lst = []
        for tag_id in self.request_json["tagList"]:
            selected_tag_lst.append({"tagId": tag_id, "pick": 0})
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "selectTags"
        ] = selected_tag_lst

        duration = self.request_json["duration"]
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)]["startTs"] = t
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "durationInSec"
        ] = duration
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "maxFinishTs"
        ] = t + duration
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "realFinishTs"
        ] = t + duration

        self.refresh_tag_lst()

    # override this
    def get_gacha_raw_result(self):
        char_id = "char_1035_wisdel"
        picked_tag_lst = [11, 2, 10, 19]

        return char_id, picked_tag_lst

    def exec_gacha(self):
        char_id, picked_tag_lst = self.get_gacha_raw_result()

        selected_tag_lst = self.player_data["recruit"]["normal"]["slots"][
            str(self.slot_id)
        ]["selectTags"].copy()

        for selected_tag in selected_tag_lst:
            selected_tag_id = selected_tag["tagId"]
            if selected_tag_id in picked_tag_lst:
                selected_tag["pick"] = 1

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "selectTags"
        ] = selected_tag_lst

        self.player_data.extra_save.save_obj[f"normal_gacha_{self.slot_id}"] = char_id

    def get_gacha_result(self):
        k = f"normal_gacha_{self.slot_id}"
        if not self.player_data.extra_save.save_obj.get(k):
            self.exec_gacha()

        return self.player_data.extra_save.save_obj.get(k)

    def clear_gacha_result(self):
        self.player_data.extra_save.save_obj[f"normal_gacha_{self.slot_id}"] = None

    def gacha_boostNormalGacha(self):
        t = int(faketime())

        self.get_gacha_result()

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)]["state"] = 3

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "realFinishTs"
        ] = t

        self.response.update(
            {
                "result": 0,
            }
        )

    def reset_slot(self):
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)]["state"] = 1

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "selectTags"
        ] = []

        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "startTs"
        ] = -1
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "durationInSec"
        ] = -1
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "maxFinishTs"
        ] = -1
        self.player_data["recruit"]["normal"]["slots"][str(self.slot_id)][
            "realFinishTs"
        ] = -1

    def gacha_finishNormalGacha(self):
        char_id = self.get_gacha_result()
        self.clear_gacha_result()

        gacha_char_obj = get_gacha_char_obj(char_id)

        self.reset_slot()

        self.response.update(
            {
                "result": 0,
                "charGet": gacha_char_obj,
            }
        )

    def gacha_cancelNormalGacha(self):
        self.reset_slot()

        self.response.update(
            {
                "result": 0,
            }
        )

    def gacha_refreshTags(self):
        self.refresh_tag_lst()


def build_tag_id_char_id_set_dict():
    tag_id_char_id_set_dict = {}

    str_tag_tag_id_dict = {}

    gacha_table = const_json_loader[GACHA_TABLE]

    for i, tag_obj in gacha_table["gachaTags"]:
        tag_id = tag_obj["tagId"]
        str_tag = tag_obj["tagName"]
        str_tag_tag_id_dict[str_tag] = tag_id

    character_table = const_json_loader[CHARACTER_TABLE]
    for i, char_id in player_char_id_lst:
        char_obj = character_table[char_id]
        str_tag_lst = get_char_str_tag_lst(char_obj)

        for str_tag in str_tag_lst:
            if str_tag in str_tag_tag_id_dict:
                tag_id = str_tag_tag_id_dict[str_tag]
                if tag_id not in tag_id_char_id_set_dict:
                    tag_id_char_id_set_dict[tag_id] = set()
                tag_id_char_id_set_dict[tag_id].add(char_id)

    valid_tag_id_lst = list(tag_id_char_id_set_dict.keys())

    return tag_id_char_id_set_dict, valid_tag_id_lst


tag_id_char_id_set_dict, valid_tag_id_lst = build_tag_id_char_id_set_dict()


class NormalGachaSimpleManager(NormalGachaBasicManager):
    def get_refreshed_tag_lst(self):
        refreshed_tag_lst = random.sample(valid_tag_id_lst, 5)
        return refreshed_tag_lst

    def get_raw_tag_lst(self):
        raw_tag_lst = []
        for i, tag_obj in self.player_data["recruit"]["normal"]["slots"][
            str(self.slot_id)
        ]["selectTags"]:
            raw_tag_lst.append(tag_obj["tagId"])

        return raw_tag_lst

    def get_gacha_raw_result(self):
        picked_tag_lst = []

        raw_tag_lst = self.get_raw_tag_lst()
        random.shuffle(raw_tag_lst)

        char_id_set = set(player_char_id_lst.copy())

        for tag_id in raw_tag_lst:
            tmp_char_id_set = char_id_set.intersection(tag_id_char_id_set_dict[tag_id])

            if not tmp_char_id_set:
                break

            picked_tag_lst.append(tag_id)
            char_id_set = tmp_char_id_set

        char_id = random.choice(list(char_id_set))

        return char_id, picked_tag_lst


RECRUIT_RARITY_WEIGHTS = (4, 5, 50, 30, 10, 2)


@lru_cache(maxsize=1)
def get_opening_recruit_catalog():
    character_table = const_json_loader[CHARACTER_TABLE]
    char_id_by_name = {
        (character_table[char_id]["name"], character_table[char_id]["rarity"]): char_id
        for _, char_id in player_char_id_lst
    }
    description = const_json_loader[GACHA_TABLE]["recruitDetail"].replace("\\n", "\n")
    catalog = {}
    for stars, names in re.findall(r"^(★+)\n([^\r\n]+)", description, flags=re.M):
        rarity = len(stars) - 1
        names = re.sub(r"<[^>]+>", "", names).split(" / ")
        catalog[rarity] = [
            char_id_by_name[(name.strip(), f"TIER_{rarity + 1}")] for name in names
        ]
    return catalog


def get_opening_hire_room(player_data):
    building = player_data["building"]
    rooms = building["rooms"]
    if "HIRE" in rooms:
        for slot_id, room in rooms["HIRE"]:
            level = building["roomSlots"][slot_id]["level"]
            if level > 0:
                return level, room
    return 0, None


def get_opening_recruit_slot_count(player_data):
    if not is_opening_feature_unlocked(player_data, "recruitment"):
        return 0
    office_level, _ = get_opening_hire_room(player_data)
    return 2 + max(0, min(office_level, 3) - 1)


@lru_cache(maxsize=1)
def get_senior_recruit_tag_ids() -> tuple[int, ...]:
    tag_names = get_str_tag_dict()
    rarity_by_name = {tag_names["TIER_6"]: 5, tag_names["TIER_5"]: 4}
    table = const_json_loader[GACHA_TABLE]
    if "specialTagRarityTable" not in table:
        return ()
    special_tags = table["specialTagRarityTable"]
    return tuple(
        tag["tagId"] for _, tag in table["gachaTags"]
        if tag["tagName"] in rarity_by_name
        and tag["tagId"] in tag_id_char_id_set_dict
        and str(tag["tagId"]) in special_tags
        and special_tags[str(tag["tagId"])].copy() == [rarity_by_name[tag["tagName"]]]
    )


def opening_recruit_tag_overlay_items():
    if load_guaranteed_senior_tags() and len(get_senior_recruit_tag_ids()) < 2:
        return [{"id": "recruit-senior-tags", "state": "off", "reason": "当前招募表缺少可用的高级资深干员或资深干员标签。"}]
    return []


def get_guaranteed_senior_tag_ids():
    return get_senior_recruit_tag_ids() if load_guaranteed_senior_tags() else ()


def opening_recruit_offer(guaranteed_tags, existing_tags=()):
    if not guaranteed_tags:
        return existing_tags or random.sample(valid_tag_id_lst, 5)
    if len(existing_tags) == len(set(existing_tags)) == 5 and set(guaranteed_tags).issubset(existing_tags):
        return existing_tags

    tags = list(guaranteed_tags)
    tags.extend(dict.fromkeys(
        tag for tag in existing_tags if tag in tag_id_char_id_set_dict and tag not in guaranteed_tags
    ))
    tags = tags[:5]
    ordinary_tags = [tag for tag in valid_tag_id_lst if tag not in tags]
    tags.extend(random.sample(ordinary_tags, 5 - len(tags)))
    random.shuffle(tags)
    return tags


def sync_opening_recruit_slots(player_data):
    open_slots = get_opening_recruit_slot_count(player_data)
    guaranteed_tags = get_guaranteed_senior_tag_ids() if open_slots else ()
    for slot_id, slot in player_data["recruit"]["normal"]["slots"]:
        if slot["state"] not in (0, 1):
            continue
        state = int(int(slot_id) < open_slots)
        if slot["state"] != state:
            slot["state"] = state
        if state:
            existing_tags = slot["tags"].copy()
            offer = opening_recruit_offer(guaranteed_tags, existing_tags)
            if offer != existing_tags:
                slot["tags"] = offer


class OpeningNormalGachaManager(NormalGachaSimpleManager):
    def __init__(self, player_data, request_json, response):
        super().__init__(player_data, request_json, response)
        slots = player_data["recruit"]["normal"]["slots"]
        slot_id = str(self.slot_id)
        self.slot = slots[slot_id] if slot_id in slots else None

    def get_refreshed_tag_lst(self):
        return opening_recruit_offer(get_guaranteed_senior_tag_ids())

    def slot_is_available(self):
        return (
            self.slot is not None
            and int(self.slot_id) < get_opening_recruit_slot_count(self.player_data)
        )

    def gacha_normalGacha(self):
        if not self.slot_is_available():
            return opening_gacha_error(5754, "recruit_slot_locked")
        if self.slot["state"] not in (0, 1):
            return opening_gacha_error(5754, "recruit_slot_busy")
        status = self.player_data["status"]
        if status["recruitLicense"] < 1:
            return opening_gacha_error(400, "not enough recruit license")

        duration = self.request_json["duration"]
        rarity_table = const_json_loader[GACHA_TABLE]["recruitRarityTable"]
        if duration % 60 or str(duration // 60) not in rarity_table:
            return opening_gacha_error(5754, "invalid recruit duration")
        tags = self.request_json["tagList"]
        selected = set(tags)
        offered = set(self.slot["tags"].copy())
        if len(tags) > 3 or len(selected) != len(tags) or not selected <= offered:
            return opening_gacha_error(5754, "invalid recruit tags")

        now = int(faketime())
        status["recruitLicense"] -= 1
        self.slot["state"] = 2
        self.slot["startTs"] = now
        self.slot["durationInSec"] = duration
        self.slot["maxFinishTs"] = now + duration
        self.slot["realFinishTs"] = now + duration
        self.slot["selectTags"] = [{"tagId": tag, "pick": 1} for tag in tags]
        record_opening_mission_progress(self.player_data, "NormalGacha")

    def gacha_boostNormalGacha(self):
        now = int(faketime())
        if (
            self.slot is None
            or self.slot["state"] != 2
            or self.slot["realFinishTs"] <= now
        ):
            return opening_gacha_error(5755, "recruit_slot_not_busy")
        status = self.player_data["status"]
        if status["instantFinishTicket"] < 1:
            return opening_gacha_error(5012, "no instant finish ticket")
        status["instantFinishTicket"] -= 1
        self.slot["state"] = 3
        self.slot["realFinishTs"] = now
        self.slot["maxFinishTs"] = now
        self.response["result"] = 0

    def get_recruited_char_id(self):
        tags = self.get_raw_tag_lst()
        minutes = self.slot["durationInSec"] // 60
        gacha_table = const_json_loader[GACHA_TABLE]
        limits = gacha_table["recruitRarityTable"][str(minutes)]
        minimum = limits["rarityStart"]
        maximum = limits["rarityEnd"]
        if minutes == gacha_table["recruitPool"]["recruitConstants"]["maxRecruitTime"]:
            special_tags = gacha_table["specialTagRarityTable"]
            forced = [
                special_tags[str(tag)][0] for tag in tags if str(tag) in special_tags
            ]
            if forced:
                minimum = maximum = max(forced)

        catalog = get_opening_recruit_catalog()
        candidates = {
            rarity: entries
            for rarity, entries in catalog.items()
            if minimum <= rarity <= maximum
        }
        for tag in tags:
            allowed = tag_id_char_id_set_dict.get(tag, set())
            filtered = {
                rarity: [char_id for char_id in entries if char_id in allowed]
                for rarity, entries in candidates.items()
            }
            filtered = {rarity: entries for rarity, entries in filtered.items() if entries}
            if filtered:
                candidates = filtered

        # Use the reference server's rarity weights for the eligible buckets.
        rarities = list(candidates)
        weights = [RECRUIT_RARITY_WEIGHTS[rarity] for rarity in rarities]
        rarity = random.choices(rarities, weights=weights)[0]
        return random.choice(candidates[rarity])

    def reset_slot(self):
        super().reset_slot()
        self.clear_gacha_result()
        self.refresh_tag_lst()

    def gacha_finishNormalGacha(self):
        if self.slot is None or self.slot["state"] not in (2, 3):
            return opening_gacha_error(5754, "recruit_slot_not_busy")
        if self.slot["realFinishTs"] > int(faketime()):
            return opening_gacha_error(5754, "recruit_not_finished")
        reward = award_opening_operator(self.player_data, self.get_recruited_char_id())
        char = self.player_data["troop"]["chars"][str(reward["charInstId"])]
        reward["potent"] = {"delta": 0, "now": char["potentialRank"]}
        self.reset_slot()
        self.response.update(result=0, charGet=reward)

    def gacha_cancelNormalGacha(self):
        if self.slot is None or self.slot["state"] != 2 or (
            self.slot["realFinishTs"] <= int(faketime())
        ):
            return opening_gacha_error(5754, "recruit_slot_not_busy")
        self.reset_slot()
        self.response["result"] = 0

    def gacha_refreshTags(self):
        if not self.slot_is_available():
            return opening_gacha_error(5754, "recruit_slot_locked")
        if self.slot["state"] not in (0, 1):
            return opening_gacha_error(5754, "recruit_slot_busy")
        now = int(faketime())
        sync_opening_base_clock(self.player_data, now)
        _, office = get_opening_hire_room(self.player_data)
        if office is None or office["refreshCount"] < 1:
            return opening_gacha_error(5754, "no recruit refresh point")
        office["refreshCount"] -= 1
        sync_opening_hire(self.player_data, now)
        sync_workforce(self.player_data, now)
        self.slot["state"] = 1
        self.refresh_tag_lst()


def get_normal_gacha_manager(player_data, request_json, response):
    if player_data.is_opening:
        return OpeningNormalGachaManager(player_data, request_json, response)
    return NormalGachaSimpleManager(player_data, request_json, response)


@router.post("/gacha/normalGacha")
@player_data_decorator
async def gacha_normalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_normalGacha() or response


@router.post("/gacha/boostNormalGacha")
@player_data_decorator
async def gacha_boostNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_boostNormalGacha() or response


@router.post("/gacha/finishNormalGacha")
@player_data_decorator
async def gacha_finishNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_finishNormalGacha() or response


@router.post("/gacha/cancelNormalGacha")
@player_data_decorator
async def gacha_cancelNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_cancelNormalGacha() or response


@router.post("/gacha/refreshTags")
@player_data_decorator
async def gacha_refreshTags(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_refreshTags() or response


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

    def get_avail_char_info(self):
        if self.opening_avail_char_info is not None:
            return self.opening_avail_char_info
        if self.override_avail_char_info is not None:
            return self.override_avail_char_info
        return self.get_basic_avail_char_info()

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
                char_rarity_rank = CharRarityRank.TIER_5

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
        if not self.is_valid_pool:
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

            for char_tier_name, char_tier_obj in self.limit_info["weight_up_char_info"]:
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


class AdvancedGachaNormalManager(AdvancedGachaSimpleManager):
    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()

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
                    "type": 1,
                    "imageType": 0,
                    "param": "全部可能出现的干员",
                },
                {
                    "gachaObject": "PICKUP_WITH_56",
                    "type": 0,
                    "imageType": 0,
                    "param": null,
                },
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "该寻访为【中坚寻访】",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "在所有<@ga.adGacha>【中坚寻访】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@ga.percent>4%</>提升到<@ga.percent>6%</>。依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。\n在任何一个<@ga.adGacha>【中坚寻访】</>中，没有获得6星干员时，都会累积次数，该次数不会因为<@ga.adGacha>【中坚寻访】</>的结束而清零。因为累积次数而增加的获得概率，也会应用于接下来任意一次<@ga.adGacha>【中坚寻访】</>。\n<@ga.attention>【注意】</>任何时候在任意一个<@ga.adGacha>【中坚寻访】</>中获得6星干员，后续在<@ga.adGacha>【中坚寻访】</>中获得6星干员的概率将恢复到<@ga.percent>2%</>。",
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
                    "type": 1,
                    "imageType": 0,
                    "param": "全部可能出现的干员",
                },
                {
                    "gachaObject": "PICKUP_WITH_56",
                    "type": 0,
                    "imageType": 0,
                    "param": null,
                },
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "该寻访为【标准寻访】",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "在所有<@ga.adGacha>【标准寻访】</>中，如果连续<@ga.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@ga.percent>2%</>提升至<@ga.percent>4%</>。如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@ga.percent>4%</>提升到<@ga.percent>6%</>。依此类推，每次提高<@ga.percent>2%</>获得6星干员的概率，直至达到<@ga.percent>100%</>时必定获得6星干员。\n在任何一个<@ga.adGacha>【标准寻访】</>中，没有获得6星干员时，都会累积次数，该次数不会因为<@ga.adGacha>【标准寻访】</>的结束而清零。因为累积次数而增加的获得概率，也会应用于接下来任意一次<@ga.adGacha>【标准寻访】</>。\n<@ga.attention>【注意】</>任何时候在任意一个<@ga.adGacha>【标准寻访】</>中获得6星干员，后续在<@ga.adGacha>【标准寻访】</>中获得6星干员的概率将恢复到<@ga.percent>2%</>。",
                },
            ]

        self.response["detailInfo"]["gachaObjList"] = gacha_obj_list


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
        available = self.get_basic_avail_char_info().copy()
        if not self.attain_char_ids:
            return ConstJson(available)
        available["TIER_6"]["char_id_lst"] = list(self.attain_char_ids)
        if not self.is_classic:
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


class AdvancedGachaLinkageManager(AdvancedGachaSimpleManager):
    state_rule = LINKAGE_ONCE_RULE
    guarantee_count = 120

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        self.archived_pool = get_opening_pool(pool_id) if player_data.is_opening else None
        if (
            self.archived_pool is not None
            and self.archived_pool["linkageRuleId"] in LINKAGE_ONCE_RULES
        ):
            self.state_rule = self.archived_pool["linkageRuleId"]
            self.guarantee_count = self.archived_pool["linkageParam"]["guaranteeTarget6Count"]

        # Opening rate-up additions do not participate in the original guarantees.
        up_char_info = self.get_original_up_char_info()

        self.is_valid_pool = True
        if (
            CharRarityRank.TIER_6.name not in up_char_info
            or len(up_char_info[CharRarityRank.TIER_6.name]["char_id_lst"]) != 1
        ):
            self.is_valid_pool = False

        if not self.is_valid_pool:
            logger.warning(f"linkage pool {self.pool_id} misconfigured")

        if self.is_valid_pool:
            self.linkage_char_id = up_char_info[CharRarityRank.TIER_6.name][
                "char_id_lst"
            ][0]

            if CharRarityRank.TIER_5.name in up_char_info:
                self.linkage_tier_5_char_id_lst = up_char_info[
                    CharRarityRank.TIER_5.name
                ]["char_id_lst"].copy()
            else:
                self.linkage_tier_5_char_id_lst = []

    def get_basic_tier_6_pity_key(self):
        return f"advanced_gacha_linkage_basic_tier_6_pity_{self.pool_id}"

    def get_linkage_pity_key(self):
        return f"advanced_gacha_linkage_pity_{self.pool_id}"

    def get_linkage_pity(self):
        linkage_pity_key = self.get_linkage_pity_key()

        return self.player_data.extra_save.save_obj.get(linkage_pity_key, False)

    def set_linkage_pity(self):
        linkage_pity_key = self.get_linkage_pity_key()

        self.player_data.extra_save.save_obj[linkage_pity_key] = True

    def get_linkage_tier_5_pity_key(self):
        return f"advanced_gacha_linkage_tier_5_pity_{self.pool_id}"

    def get_linkage_tier_5_pity(self):
        linkage_tier_5_pity_key = self.get_linkage_tier_5_pity_key()

        return self.player_data.extra_save.save_obj.get(linkage_tier_5_pity_key, False)

    def set_linkage_tier_5_pity(self):
        linkage_tier_5_pity_key = self.get_linkage_tier_5_pity_key()

        self.player_data.extra_save.save_obj[linkage_tier_5_pity_key] = True

    def initial_linkage_state(self):
        state = {"next5": false, "next5Char": "", "must6Char": self.linkage_char_id, "must6Level": 5}
        self.update_once_guarantee(state)
        return state

    def update_once_guarantee(self, state):
        active = not self.get_linkage_pity()
        remaining = max(0, self.guarantee_count - self.get_gacha_num()) if active else 0
        state["must6"] = active
        state["must6Count"] = remaining

    def initialize_linkage_state(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id not in pools:
            pools[self.pool_id] = {}
        pool = pools[self.pool_id]
        if self.state_rule not in pool:
            pool[self.state_rule] = self.initial_linkage_state()
        return pool[self.state_rule]

    def try_get_linkage_tier_5_char_id(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id not in pools or self.state_rule not in pools[self.pool_id]:
            return None
        state = pools[self.pool_id][self.state_rule]
        return state["next5Char"] if state["next5"] else None

    def post_gacha_override(self, char_rarity_rank, char_id):
        char_rarity_rank, char_id = super().post_gacha_override(
            char_rarity_rank, char_id
        )

        if not self.is_valid_pool:
            return char_rarity_rank, char_id

        linkage_pity = self.get_linkage_pity()
        gacha_num = self.get_gacha_num()

        if not linkage_pity and gacha_num + 1 >= self.guarantee_count:
            char_rarity_rank = CharRarityRank.TIER_6
            char_id = self.linkage_char_id
            return char_rarity_rank, char_id

        if char_rarity_rank == CharRarityRank.TIER_5:
            linkage_tier_5_char_id = self.try_get_linkage_tier_5_char_id()
            if linkage_tier_5_char_id:
                char_id = linkage_tier_5_char_id
                return char_rarity_rank, char_id

        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        if not self.is_valid_pool:
            return

        state = self.initialize_linkage_state()

        if char_id == self.linkage_char_id:
            self.set_linkage_pity()

        if (
            not self.get_linkage_tier_5_pity()
            and char_id in self.linkage_tier_5_char_id_lst
            and len(self.linkage_tier_5_char_id_lst) > 1
        ):
            self.set_linkage_tier_5_pity()

            for next_char_id in self.linkage_tier_5_char_id_lst:
                if next_char_id != char_id:
                    break
            state["next5"] = true
            state["next5Char"] = next_char_id

        linkage_tier_5_char_id = self.try_get_linkage_tier_5_char_id()
        if char_id == linkage_tier_5_char_id:
            state["next5"] = false
            state["next5Char"] = ""

        self.update_once_guarantee(state)

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        title, description = self.describe_linkage()

        self.response["detailInfo"]["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 0, "imageType": 0, "param": "卡池干员列表"},
            {
                "gachaObject": "RATE_UP_6",
                "type": 0,
                "imageType": 0,
                "param": title,
            },
            {"gachaObject": "TEXT", "type": 2, "imageType": 0, "param": "出现概率上升"},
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
                "param": f"该寻访为【{title}】",
            },
            {
                "gachaObject": "TEXT",
                "type": 5,
                "imageType": 0,
                "param": description,
            },
        ]

    def opening_five_star_guarantee_names(self):
        tier = CharRarityRank.TIER_5.name
        if (
            not self.is_valid_pool or self.opening_up_char_info is None
            or tier not in self.opening_up_char_info
            or len(self.opening_up_char_info[tier]["char_id_lst"]) == len(self.linkage_tier_5_char_id_lst)
        ):
            return None
        characters = const_json_loader[CHARACTER_TABLE]
        return "或".join(characters[char_id]["name"] for char_id in self.linkage_tier_5_char_id_lst)

    def describe_five_star_pair(self, original):
        names = self.opening_five_star_guarantee_names()
        return f"首次获得{names}时，下一名五星必为另一人，仅限一次。" if names else original

    def describe_linkage(self):
        if (
            self.archived_pool is not None
            and self.is_valid_pool
            and self.pool_id != "LINKAGE_65_0_1"
        ):
            title = self.archived_pool["gachaPoolName"]
            target = const_json_loader[CHARACTER_TABLE][self.linkage_char_id]["name"]
            lines = [f"前{self.guarantee_count}次寻访必定能够获得干员【{target}】，仅限一次。"]
            if len(self.linkage_tier_5_char_id_lst) > 1:
                lines.append(self.describe_five_star_pair("首次获得其中一名当期概率上升的5星干员后，下一名5星干员必定为另一名，仅限一次。"))
            lines.append("连续50次未获得6星干员后，每次寻访提高2%的6星出率。该计数独立于其他寻访。")
            return title, "\n".join(lines)
        five_star_pair = self.describe_five_star_pair(
            "在<@linkageGa.title>【梦中舞会人偶寻访】</>中首次获得任意一名当期概率上升的5星干员后，下一次获得5星干员时必定是另一名当期概率上升的5星干员，仅限一次。"
        )
        return "梦中舞会人偶寻访", f"在<@linkageGa.title>【梦中舞会人偶寻访】</>中前<@limtedGa.percent>120</>次寻访必定能够获得干员<@linkageGa.charName>【丰川祥子】</>，仅限一次。\n{five_star_pair}\n在<@linkageGa.title>【梦中舞会人偶寻访】</>中，如果连续<@limtedGa.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@limtedGa.percent>2%</>提升至<@limtedGa.percent>4%</>，如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@limtedGa.percent>4%</>提升到<@limtedGa.percent>6%</>。依此类推，每次提高<@limtedGa.percent>2%</>获得6星干员的概率，直至达到<@limtedGa.percent>100%</>时必定获得6星干员。\n在<@linkageGa.title>【梦中舞会人偶寻访】</>中没有获得6星干员的累计次数不会累计到其他任意寻访，该次数会因为<@linkageGa.title>【梦中舞会人偶寻访】</>的结束而清零。因为累计次数而增加的获得概率，不会应用于接下来其他任意寻访。"


class AdvancedGachaLinkageLoopManager(AdvancedGachaLinkageManager):
    state_rule = LINKAGE_LOOP_RULE
    FEATURED_FIVE_THRESHOLD = 50

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)
        pool = get_opening_pool(pool_id)
        self.title = pool["gachaPoolName"]
        param = pool["linkageParam"]
        self.target = param["guaranteeTarget6Char"]
        self.interval = param["loopTarget6Count"]
        self.last_target_key = f"advanced_gacha_linkage_last_target6_draw_{pool_id}"

    def draws_since_target(self):
        last_target = self.player_data.extra_save.save_obj.get(self.last_target_key, 0)
        return self.get_gacha_num() - last_target

    def saved_next_five(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id in pools and LINKAGE_LOOP_RULE in pools[self.pool_id]:
            return pools[self.pool_id][LINKAGE_LOOP_RULE]["next5Char"]
        return ""

    def needs_featured_five(self):
        return (
            not self.get_linkage_tier_5_pity()
            and self.get_gacha_num() >= self.FEATURED_FIVE_THRESHOLD
        )

    def post_gacha_override(self, char_rarity_rank, char_id):
        if self.draws_since_target() + 1 >= self.interval:
            return CharRarityRank.TIER_6, self.target
        if char_rarity_rank == CharRarityRank.TIER_5:
            next_five = self.saved_next_five()
            if not next_five and self.needs_featured_five():
                next_five = random.choice(self.linkage_tier_5_char_id_lst)
            return char_rarity_rank, next_five or char_id
        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        # Apply ordinary rarity pity and draw counters without consuming the
        # one-time R6 guarantee inherited for the original linkage pools.
        AdvancedGachaSimpleManager.post_gacha_operations(self, char_rarity_rank, char_id)
        if char_id == self.target:
            self.player_data.extra_save.save_obj[self.last_target_key] = self.get_gacha_num()
        next_five = self.saved_next_five()
        if char_id in self.linkage_tier_5_char_id_lst:
            if not self.get_linkage_tier_5_pity():
                self.set_linkage_tier_5_pity()
                next_five = next((item for item in self.linkage_tier_5_char_id_lst if item != char_id), "")
            elif char_id == next_five:
                next_five = ""
        elif not next_five and self.needs_featured_five():
            next_five = random.choice(self.linkage_tier_5_char_id_lst)

        state = self.initialize_linkage_state()
        for key, value in self.initial_linkage_state(next_five).items():
            state[key] = value

    def initial_linkage_state(self, next_five=""):
        return {
            "must6": true,
            "must6Char": self.target,
            "must6Count": max(0, self.interval - self.draws_since_target()),
            "must6Level": 5,
            "next5": bool(next_five),
            "next5Char": next_five,
        }

    def describe_linkage(self):
        target = const_json_loader[CHARACTER_TABLE][self.target]["name"]
        five_star_targets = self.opening_five_star_guarantee_names() or "当期概率上升的5星干员"
        description = [
            f"每{self.interval}次寻访必定能获得干员【{target}】，每次获得后重新累计次数。",
            f"如果前{self.FEATURED_FIVE_THRESHOLD}次寻访没有获得{five_star_targets}，下一名5星干员必定为其中一名。",
        ]
        if len(self.linkage_tier_5_char_id_lst) > 1:
            description.append(self.describe_five_star_pair("首次获得其中一名当期概率上升的5星干员后，下一名5星干员必定为另一名，仅限一次。"))
        description.append("连续50次未获得6星干员后，每次寻访提高2%的6星出率。该计数独立于其他寻访。")
        return self.title, "\n".join(description)


def get_advanced_gacha_manager(player_data, request_json, response):
    pool_id = request_json["poolId"]
    if pool_id in professions.LOCAL_POOLS:
        if not player_data.is_opening:
            raise HTTPException(status_code=404, detail="gacha_pool_unavailable")
        if pool_id == professions.PROGRESSION.id:
            return ProgressionGachaManager(player_data, request_json, response)
        return ProfessionGachaManager(player_data, request_json, response, professions.LOCAL_POOLS[pool_id])
    gacha_type = pool_id_gacha_type_dict[pool_id]
    if gacha_type == "double":
        return AdvancedGachaDoubleManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "single":
        return AdvancedGachaSingleManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "newbee":
        return AdvancedGachaNewbeeManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "limit":
        return AdvancedGachaLimitedManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "normal":
        return AdvancedGachaNormalManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "attain":
        return AdvancedGachaAttainManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    if gacha_type == "linkage":
        pool = get_opening_pool(pool_id)
        if pool is not None and pool["linkageRuleId"] == LINKAGE_LOOP_RULE:
            return AdvancedGachaLinkageLoopManager(
                player_data, request_json, response, pool_id, gacha_type
            )
        return AdvancedGachaLinkageManager(
            player_data, request_json, response, pool_id, gacha_type
        )
    return AdvancedGachaSimpleManager(
        player_data, request_json, response, pool_id, gacha_type
    )


OPENING_NEWBEE_POOL_ID = "BOOT_0_1_3"
OPENING_ADVANCED_RULES = {
    "NORMAL", "SINGLE", "DOUBLE", "CLASSIC", "CLASSIC_DOUBLE", "LIMITED",
    "ATTAIN", "CLASSIC_ATTAIN",
}


# Client GachaType.LimitSingle: the daily free pull of a limited pool.
FREE_PULL_USE_TKT = 3
FREE_PULL_DAY_KEY = "opening_free_pull_day"
# Client GachaType.UseItem: a single pull paid with a pool-bound single ticket named by itemId.
SINGLE_TICKET_USE_TKT = 4
# Client RecruitDataConverter.GetAvailGachaSpecialTicket: ticket table per gachaRuleType.
POOL_TICKET_TABLES = {
    "LIMITED": "limitTenGachaItem",
    "LINKAGE": "linkageGachaItem",
    "SINGLE": "normalGachaItem",
}


def refresh_opening_free_pulls(player_data, timestamp):
    """Refresh limited free pulls once per 04:00 game day in official and recurring windows."""
    from datetime import datetime, timedelta, timezone
    from statistics import median

    from ..util.schedule_inertia import EveryMonths, anchor, repeat
    from ..util.stock_base import log_off

    table = const_json_loader[GACHA_TABLE]
    rows = [row for _, row in table["freeGacha"]]
    last_end = anchor((row["openTime"], row["endTime"]) for row in rows)
    recurring_count = 0
    if last_end is None or timestamp > last_end:
        recent = sorted(rows, key=lambda row: row["openTime"])[-4:]
        if len(recent) < 4:
            log_off("inertia-free-pulls", "Fewer than four freeGacha windows")
        else:
            china_time = timezone(timedelta(hours=8))
            starts = [datetime.fromtimestamp(row["openTime"], china_time) for row in recent]
            months = [start.year * 12 + start.month for start in starts]
            cadence = median(right - left for left, right in zip(months, months[1:]))
            last = recent[-1]
            if cadence <= 0:
                log_off("inertia-free-pulls", "No positive freeGacha month cadence")
            elif repeat([(last["openTime"], last["endTime"])], EveryMonths(cadence), timestamp, after=last_end):
                recurring_count = last["freeCount"]

    limited = player_data["gacha"]["limit"]
    refreshed = player_data.extra_save.save_obj.setdefault(FREE_PULL_DAY_KEY, {})
    day = opening_mission_day(timestamp)
    if recurring_count > 0:
        window_counts = {
            pool["gachaPoolId"]: recurring_count
            for _, pool in table["gachaPoolClient"]
            if pool["gachaRuleType"] == "LIMITED"
        }
        reset_ids = set(refreshed)
    else:
        window_counts = {
            row["poolId"]: row["freeCount"]
            for row in rows
            if row["freeCount"] > 0 and row["openTime"] <= timestamp <= row["endTime"]
        }
        reset_ids = refreshed.keys() | {row["poolId"] for row in rows}

    for _, pool in table["gachaPoolClient"]:
        pool_id = pool["gachaPoolId"]
        if pool_id not in window_counts or not opening_pool_is_live(pool):
            continue
        reset_ids.discard(pool_id)
        if refreshed.get(pool_id) == day:
            continue
        if pool_id not in limited:
            limited[pool_id] = {"poolCnt": 0, "recruitedFreeChar": false, "leastFree": 0}
        limited[pool_id]["leastFree"] = window_counts[pool_id]
        refreshed[pool_id] = day

    for pool_id in reset_ids:
        if recurring_count <= 0 and pool_id not in window_counts:
            refreshed.pop(pool_id, None)
        if pool_id in limited and limited[pool_id]["leastFree"]:
            limited[pool_id]["leastFree"] = 0


def opening_pool_tickets(pool, timestamp):
    """Special tickets the pool takes at `timestamp`: item id -> pulls one ticket covers."""
    rule = pool["gachaRuleType"]
    if rule not in POOL_TICKET_TABLES:
        return {}
    tickets = {}
    for _, row in const_json_loader[GACHA_TABLE][POOL_TICKET_TABLES[rule]]:
        if timestamp > row["endTime"]:
            continue
        if rule == "LIMITED":
            tickets[row["itemId"]] = 10
        elif row["gachaPoolId"] == pool["gachaPoolId"]:
            tickets[row["itemId"]] = 10 if row["isTen"] else 1
    return tickets


def opening_held(player_data, key, timestamp):
    if isinstance(key, str):
        return player_data["status"][key]
    bucket, item_id = key
    if bucket == "free":
        limited = player_data["gacha"]["limit"]
        return limited[item_id]["leastFree"] if item_id in limited else 0
    consumable = player_data["consumable"]
    if item_id not in consumable:
        return 0
    return sum(entry["count"] for _, entry in consumable[item_id] if entry["ts"] < 0 or entry["ts"] >= timestamp)


def opening_spend(player_data, key, count, timestamp):
    if isinstance(key, str):
        player_data["status"][key] -= count
        return
    bucket, item_id = key
    if bucket == "free":
        player_data["gacha"]["limit"][item_id]["leastFree"] -= count
        return
    live = [entry for _, entry in player_data["consumable"][item_id] if entry["ts"] < 0 or entry["ts"] >= timestamp]
    for entry in sorted(live, key=lambda entry: (entry["ts"] < 0, entry["ts"])):
        taken = min(count, entry["count"])
        entry["count"] -= taken
        count -= taken


def get_opening_gacha_cost(request_json, draw_count, price, *, classic=False, special=None, free_pool=None):
    """Cost as {key: count}: a status field name, or ("consumable", id) / ("free", pool id)."""
    special = special or {}
    tickets = {
        "7003": ("gachaTicket", 1),
        "7004": ("tenGachaTicket", 10),
    }
    if classic:
        tickets.update(
            classic_gacha=("classicGachaTicket", 1),
            classic_gacha_10=("classicTenGachaTicket", 10),
        )
    item_list = request_json.get("itemList")
    if draw_count == 10 and item_list:
        currency = {
            "4003": ("diamondShard", 1),
            **{
                item_id: (field, pulls * price)
                for item_id, (field, pulls) in tickets.items()
            },
            **{
                item_id: (("consumable", item_id), pulls * price)
                for item_id, pulls in special.items()
            },
        }
        cost = {}
        total = 0
        for item in item_list:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id"))
            count = item.get("count")
            if item_id not in currency or not isinstance(count, int) or count <= 0:
                return None
            field, value = currency[item_id]
            cost[field] = cost.get(field, 0) + count
            total += value * count
        return cost if total == draw_count * price else None

    use_tkt = request_json.get("useTkt", 0)
    if use_tkt == FREE_PULL_USE_TKT and draw_count == 1 and free_pool is not None:
        return {("free", free_pool): 1}
    if use_tkt == SINGLE_TICKET_USE_TKT and draw_count == 1:
        item_id = request_json.get("itemId")
        if isinstance(item_id, str) and special.get(item_id) == 1:
            return {("consumable", item_id): 1}
        return None
    if use_tkt == 0:
        return {"diamondShard": draw_count * price}
    if use_tkt in (1, 2):
        item_id = request_json.get("itemId")
        if item_id is None:
            if classic:
                item_id = "classic_gacha_10" if draw_count == 10 else "classic_gacha"
            else:
                item_id = "7004" if draw_count == 10 else "7003"
        for ticket_id, (field, pulls) in tickets.items():
            if draw_count == pulls and item_id in (ticket_id, field):
                return {field: 1}
    return None


def opening_gacha_error(result, message):
    return JSONResponse({"result": result, "msg": message, "message": "server error"})


def opening_newbee_draw(player_data, request_json, draw_count):
    pool_id = request_json.get("poolId")
    newbee = player_data["gacha"]["newbee"]
    if pool_id != OPENING_NEWBEE_POOL_ID or pool_id != newbee["poolId"]:
        return opening_gacha_error(400, "gacha_pool_unavailable")
    if not newbee["openFlag"] or newbee["cnt"] < draw_count:
        return opening_gacha_error(400, "gacha_pool_exhausted")

    price = next(
        pool["gachaPrice"]
        for _, pool in const_json_loader[GACHA_TABLE]["newbeeGachaPoolClient"]
        if pool["gachaPoolId"] == pool_id
    )
    cost = get_opening_gacha_cost(request_json, draw_count, price)
    status = player_data["status"]
    if cost is None or any(status[field] < count for field, count in cost.items()):
        if cost is not None and cost.keys() == {"diamondShard"}:
            return opening_gacha_error(5647, "not enough diamond shard")
        return opening_gacha_error(5771, "gacha_tkt_state_error")

    for field, count in cost.items():
        status[field] -= count

    response = {"result": 0}
    manager = get_advanced_gacha_manager(player_data, request_json, response)
    rewards = [
        award_opening_operator(player_data, manager.get_advanced_gacha_result())
        for _ in range(draw_count)
    ]
    record_opening_mission_progress(player_data, "AdvancedGacha", draw_count)
    record_draw(player_data, pool_id, rewards)
    if draw_count == 1:
        response["charGet"] = rewards[0]
    else:
        response["gachaResultList"] = rewards
    return response


@lru_cache
def get_opening_pool(pool_id):
    if pool_id in professions.LOCAL_POOLS:
        return professions.LOCAL_POOLS[pool_id].schedule_row()
    return next(
        (
            pool for _, pool in const_json_loader[GACHA_TABLE]["gachaPoolClient"]
            if pool["gachaPoolId"] == pool_id and (
                pool["gachaRuleType"] in OPENING_ADVANCED_RULES or (
                    pool["gachaRuleType"] == "LINKAGE"
                    and pool["linkageRuleId"] in LINKAGE_RULES
                    and (pool_id in RETIRED_POOLS or pool_id in history_catalog())
                )
            )
        ),
        None,
    )


def initialize_open_linkage_pity(player_data):
    """Set up live linkage pity and refresh limited free pulls; syncData calls this."""
    for pool_id in (*history_catalog(), *RETIRED_POOLS):
        pool = get_opening_pool(pool_id)
        if (
            pool is not None and pool["gachaRuleType"] == "LINKAGE"
            and opening_pool_is_live(pool)
        ):
            manager = get_advanced_gacha_manager(player_data, {"poolId": pool_id}, {})
            manager.initialize_linkage_state()
    refresh_opening_free_pulls(player_data, int(faketime()))


def opening_override_pool_detail(rows):
    character_table = const_json_loader[CHARACTER_TABLE]
    chars_by_rarity = {}
    weights_by_rarity = {}
    text = ["每次寻访按以下概率独立抽取，标准寻访保底进度暂停累计。"]
    rows = drawable_override_rows(rows)
    total = sum(row["weight"] for row in rows)
    for row in rows:
        char_id, weight = row["id"], row["weight"]
        character = character_table[char_id]
        rank = CharRarityRank[character["rarity"]].value
        chars_by_rarity.setdefault(rank, []).append(char_id)
        weights_by_rarity[rank] = weights_by_rarity.get(rank, 0) + weight
        percent, fraction = divmod((weight * 20000 + total) // (2 * total), 100)
        text.append(f'{character["name"]}（{rank + 1}星） {percent}.{fraction:02d}%')

    per_avail_list = [
        {
            "rarityRank": rank,
            "charIdList": chars_by_rarity[rank],
            "totalPercent": weights_by_rarity[rank] / total,
        }
        for rank in sorted(chars_by_rarity, reverse=True)
    ]
    return {
        "detailInfo": {
            "gachaObjGroups": null,
            "availCharInfo": {"perAvailList": per_avail_list},
            "upCharInfo": {"perCharList": []},
            "limitedChar": null,
            "weightUpCharInfoList": null,
            "gachaObjList": [
                {
                    "gachaObject": "TEXT",
                    "type": 0,
                    "imageType": 0,
                    "param": "自定义标准寻访",
                },
                {
                    "gachaObject": "TEXT",
                    "type": 5,
                    "imageType": 0,
                    "param": "\n".join(text),
                },
            ],
        },
        "gachaObjGroupType": 0,
        "hasRateUp": false,
    }


def opening_advanced_draw(player_data, request_json, draw_count):
    pool_id = request_json.get("poolId")
    if pool_id == OPENING_NEWBEE_POOL_ID:
        return opening_newbee_draw(player_data, request_json, draw_count)
    pool = get_opening_pool(pool_id)
    if pool is None:
        return opening_gacha_error(400, "gacha_pool_unavailable")
    if not opening_pool_is_live(pool):
        return opening_gacha_error(400, "gacha_pool_closed")

    classic = pool_id_is_classic_dict[pool_id]
    price = const_json_loader[GAMEDATA_CONST]["advancedGachaCrystalCost"]
    now = int(faketime())
    refresh_opening_free_pulls(player_data, now)
    cost = get_opening_gacha_cost(
        request_json, draw_count, price, classic=classic,
        special=opening_pool_tickets(pool, now), free_pool=pool_id if pool["gachaRuleType"] == "LIMITED" else None,
    )
    if cost is None or any(opening_held(player_data, key, now) < count for key, count in cost.items()):
        if cost is not None and cost.keys() == {"diamondShard"}:
            return opening_gacha_error(5647, "not enough diamond shard")
        return opening_gacha_error(5771, "gacha_tkt_state_error")

    override = (
        get_pool_override(pool_id) if pool["gachaRuleType"] == ADMIN_POOL_RULE and pool_id not in professions.LOCAL_POOLS else None
    )
    response = {"result": 0}
    manager = None
    if pool_id == professions.PROGRESSION.id:
        manager = ProgressionGachaManager(player_data, request_json, response)
        if not any(manager.tiers):
            return opening_gacha_error(400, "gacha_pool_unavailable")
    for key, count in cost.items():
        opening_spend(player_data, key, count, now)
    manager = manager or get_advanced_gacha_manager(player_data, request_json, response)
    draw_char = (
        partial(roll_pool_override, override)
        if override is not None
        else manager.get_advanced_gacha_result
    )
    rewards = [
        award_opening_operator(player_data, draw_char(), classic=classic)
        for _ in range(draw_count)
    ]
    if draw_count == 1:
        response["charGet"] = rewards[0]
    else:
        response["gachaResultList"] = rewards

    if pool["gachaRuleType"] == "LIMITED":
        limited = player_data["gacha"]["limit"]
        if pool_id not in limited:
            limited[pool_id] = {"poolCnt": 0, "recruitedFreeChar": False, "leastFree": 0}
        limited[pool_id]["poolCnt"] = manager.get_gacha_num()
        currency = pool["LMTGSID"]
        if currency:
            refresh_contract_wallet(player_data, int(faketime()), draw_currency=currency, draw_count=draw_count)
    record_draw(player_data, pool_id, rewards)
    return response


def opening_limited_claim(player_data, pool_id):
    pool = get_opening_pool(pool_id)
    if pool is None or pool["gachaRuleType"] != "LIMITED":
        return opening_gacha_error(400, "gacha_pool_unavailable")
    if not opening_pool_is_live(pool):
        return opening_gacha_error(400, "gacha_pool_closed")
    limit_param = pool["limitParam"]
    limited = player_data["gacha"]["limit"]
    if (
        not limit_param
        or not limit_param["hasFreeChar"]
        or pool_id not in limited
        or limited[pool_id]["poolCnt"] < limit_param["freeCount"]
        or limited[pool_id]["recruitedFreeChar"]
    ):
        return opening_gacha_error(400, "gacha_free_char_unavailable")
    char_id = limit_param["limitedCharId"]
    reward = award_opening_operator(player_data, char_id)
    limited[pool_id]["recruitedFreeChar"] = True
    return {"items": [{"id": char_id, "type": "CHAR", "count": 1, "charGet": reward}]}


@router.post("/gacha/advancedGacha")
@player_data_decorator
async def gacha_advancedGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_advanced_draw(player_data, request_json, 1)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_advancedGacha()

    return response


@router.post("/gacha/tenAdvancedGacha")
@player_data_decorator
async def gacha_tenAdvancedGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_advanced_draw(player_data, request_json, 10)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_tenAdvancedGacha()

    return response


@router.post("/gacha/getPoolDetail")
@player_data_decorator
async def gacha_getPoolDetail(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        pool_id = request_json.get("poolId")
        if pool_id not in pool_id_gacha_type_dict:
            return opening_gacha_error(400, "gacha_pool_unavailable")
        pool = get_opening_pool(pool_id)
        if pool_id in professions.LOCAL_POOLS and not opening_pool_is_live(pool):
            return opening_gacha_error(400, "gacha_pool_closed")
        if (
            pool is not None
            and pool["gachaRuleType"] == ADMIN_POOL_RULE
            and pool_id not in professions.LOCAL_POOLS
            and opening_pool_is_live(pool)
        ):
            override = get_pool_override(pool_id)
            if override is not None:
                return opening_override_pool_detail(override)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_getPoolDetail()

    return response


@router.post("/gacha/choosePoolUp")
@player_data_decorator
async def gacha_choosePoolUp(player_data, request: Request):
    if player_data.is_opening:
        return opening_gacha_error(400, "gacha_pool_unavailable")
    request_json = await request.json()
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_choosePoolUp()

    return response


@router.post("/gacha/getFreeChar")
@player_data_decorator
async def gacha_getFreeChar(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_limited_claim(player_data, request_json.get("poolId"))
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_getFreeChar()

    return response
