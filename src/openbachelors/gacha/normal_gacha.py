"""normalGacha 公开招募: its setting, tags, slots and managers."""
from functools import lru_cache
import json
import logging
from math import ceil, isfinite
from pathlib import Path
import random
import re

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.player_data import char_id_lst as player_char_id_lst
from ..util.helper import get_char_str_tag_lst, get_str_tag_dict
from ..util.faketime import faketime
from ..building.clock import sync_opening_base_clock
from ..user.guide import is_opening_feature_unlocked
from ..building.hire import sync_opening_hire
from ..mission.missions import record_opening_mission_progress
from ..building.workforce import sync_workforce
from ..user.operator_reward import award_opening_operator
from .base import get_gacha_char_obj, gacha_error


RECRUIT_SETTINGS_PATH = Path("admin_data/recruit_settings.json")
RECRUIT_SPEED_PATH = Path("admin_data/recruit_speed.json")
MAX_RECRUIT_MULTIPLIER = 100
logger = logging.getLogger(__name__)


def recruit_multiplier():
    try:
        settings = json.loads(RECRUIT_SPEED_PATH.read_bytes())
    except FileNotFoundError:
        return 1
    except (OSError, ValueError) as error:
        logger.warning("Could not load recruitment speed: %s", error)
        return 1
    rate = settings.get("multiplier") if isinstance(settings, dict) else None
    if type(rate) in (int, float) and 1 <= rate <= MAX_RECRUIT_MULTIPLIER and isfinite(rate):
        return rate
    logger.warning("Invalid recruitment speed multiplier")
    return 1


def load_guaranteed_senior_tags() -> bool:
    try:
        settings = json.loads(RECRUIT_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as error:
        logger.warning("Could not load public recruitment settings: %s", error)
        return False
    if isinstance(settings, dict) and isinstance(settings.get("enabled"), bool):
        return settings["enabled"]
    logger.warning("Public recruitment settings must include a boolean enabled field")
    return False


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


def recruit_tag_overlay_items():
    if load_guaranteed_senior_tags() and len(get_senior_recruit_tag_ids()) < 2:
        return [{"id": "recruit-senior-tags", "state": "off", "reason": "当前招募表缺少可用的高级资深干员或资深干员标签。"}]
    return []


def get_guaranteed_senior_tag_ids():
    return get_senior_recruit_tag_ids() if load_guaranteed_senior_tags() else ()


def recruit_offer(guaranteed_tags, existing_tags=()):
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
            offer = recruit_offer(guaranteed_tags, existing_tags)
            if offer != existing_tags:
                slot["tags"] = offer


class OpeningNormalGachaManager(NormalGachaSimpleManager):
    def __init__(self, player_data, request_json, response):
        super().__init__(player_data, request_json, response)
        slots = player_data["recruit"]["normal"]["slots"]
        slot_id = str(self.slot_id)
        self.slot = slots[slot_id] if slot_id in slots else None

    def get_refreshed_tag_lst(self):
        return recruit_offer(get_guaranteed_senior_tag_ids())

    def slot_is_available(self):
        return (
            self.slot is not None
            and int(self.slot_id) < get_opening_recruit_slot_count(self.player_data)
        )

    def gacha_normalGacha(self):
        if not self.slot_is_available():
            return gacha_error(5754, "recruit_slot_locked")
        if self.slot["state"] not in (0, 1):
            return gacha_error(5754, "recruit_slot_busy")
        status = self.player_data["status"]
        if status["recruitLicense"] < 1:
            return gacha_error(400, "not enough recruit license")

        duration = self.request_json["duration"]
        rarity_table = const_json_loader[GACHA_TABLE]["recruitRarityTable"]
        if duration % 60 or str(duration // 60) not in rarity_table:
            return gacha_error(5754, "invalid recruit duration")
        tags = self.request_json["tagList"]
        selected = set(tags)
        offered = set(self.slot["tags"].copy())
        if len(tags) > 3 or len(selected) != len(tags) or not selected <= offered:
            return gacha_error(5754, "invalid recruit tags")

        now = int(faketime())
        status["recruitLicense"] -= 1
        self.slot["state"] = 2
        self.slot["startTs"] = now
        # Tag retention and the rarity range still use the time chosen on the dial.
        self.slot["durationInSec"] = duration
        finish = now + ceil(duration / recruit_multiplier())
        self.slot["maxFinishTs"] = finish
        self.slot["realFinishTs"] = finish
        self.slot["selectTags"] = [{"tagId": tag, "pick": 1} for tag in tags]
        record_opening_mission_progress(self.player_data, "NormalGacha")

    def gacha_boostNormalGacha(self):
        now = int(faketime())
        if self.slot is None or self.slot["state"] != 2:
            return gacha_error(5755, "recruit_slot_not_busy")
        if self.slot["realFinishTs"] <= now:
            return {"result": 1}
        status = self.player_data["status"]
        if status["instantFinishTicket"] < 1:
            return gacha_error(5012, "no instant finish ticket")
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
            return gacha_error(5754, "recruit_slot_not_busy")
        if self.slot["realFinishTs"] > int(faketime()):
            return gacha_error(5754, "recruit_not_finished")
        reward = award_opening_operator(self.player_data, self.get_recruited_char_id())
        char = self.player_data["troop"]["chars"][str(reward["charInstId"])]
        reward["potent"] = {"delta": 0, "now": char["potentialRank"]}
        self.reset_slot()
        self.response.update(result=0, charGet=reward)

    def gacha_cancelNormalGacha(self):
        if self.slot is None or self.slot["state"] != 2:
            return gacha_error(5754, "recruit_slot_not_busy")
        if self.slot["realFinishTs"] <= int(faketime()):
            return {"result": 1}
        self.reset_slot()
        self.response["result"] = 0

    def gacha_refreshTags(self):
        if not self.slot_is_available():
            return gacha_error(5754, "recruit_slot_locked")
        if self.slot["state"] not in (0, 1):
            return gacha_error(5754, "recruit_slot_busy")
        now = int(faketime())
        sync_opening_base_clock(self.player_data, now)
        _, office = get_opening_hire_room(self.player_data)
        if office is None or office["refreshCount"] < 1:
            return gacha_error(5754, "no recruit refresh point")
        office["refreshCount"] -= 1
        sync_opening_hire(self.player_data, now)
        sync_workforce(self.player_data, now)
        self.slot["state"] = 1
        self.refresh_tag_lst()


def get_normal_gacha_manager(player_data, request_json, response):
    if player_data.is_opening:
        return OpeningNormalGachaManager(player_data, request_json, response)
    return NormalGachaSimpleManager(player_data, request_json, response)
