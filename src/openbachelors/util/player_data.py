from copy import deepcopy
from functools import wraps
import os
import json
from enum import Enum
import inspect
import asyncio
import logging
import time
from pathlib import Path
from stat import S_ISDIR, S_ISLNK, S_ISREG

from fastapi import Response
import orjson

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    SQUAD_JSON,
    TMPL_JSON,
    RLV2_TMPL_JSON,
    SANDBOX_TMPL_JSON,
    CRISIS_V2_TMPL_JSON,
    MESSAGE_JSON,
    SKIN_TABLE,
    CHARWORD_TABLE,
    UNIEQUIP_TABLE,
    CHARACTER_TABLE,
    STORY_TABLE,
    STAGE_TABLE,
    HANDBOOK_INFO_TABLE,
    RETRO_TABLE,
    DISPLAY_META_TABLE,
    MEDAL_TABLE,
    STORY_REVIEW_TABLE,
    STORY_REVIEW_META_TABLE,
    ENEMY_HANDBOOK_TABLE,
    ACTIVITY_TABLE,
    CHAR_PATCH_TABLE,
    CLIMB_TOWER_TABLE,
    BUILDING_DATA,
    SAV_DELTA_JSON,
    SAV_PENDING_DELTA_JSON,
    MULTI_USER_SAV_DIRPATH,
    OPENING_SAV_DIRPATH,
    REPLAY_DIRPATH,
    MULTI_REPLAY_DIRPATH,
    EXTRA_SAVE_FILEPATH,
    MULTI_EXTRA_SAVE_DIRPATH,
    ROGUELIKE_TOPIC_TABLE,
    CAMPAIGN_TABLE,
    CRISIS_V2_TABLE,
    CHAR_META_TABLE,
)
from .const_json_loader import const_json_loader, ConstJson, ConstJsonLike, SavableThing
from .opening_action_receipts import store_opening_action
from .opening_building_medals import opening_furniture_stock_increases, refresh_opening_furniture_acquisition_medals
from .opening_medal_progress import (
    opening_medal_progress_changed,
    opening_medal_progress_marker,
    publish_opening_medal_progress,
)
from .opening_medals import has_earned_medal
from .opening_reclamation_v2 import project_v2_for_client
from .opening_reclamation_v3_dispatch import project_v3_rest_for_client
from .battle_replay_manager import BattleReplayManager, DBBattleReplayManager
from . import battle_reports, item_audit
from .extra_save import BasicExtraSave, ExtraSave, DBExtraSave
from .faketime import faketime
from .helper import (
    is_char_id,
    get_char_num_id,
    load_delta_json_obj,
    save_delta_json_obj,
    get_username_by_token,
)
from .db_manager import IS_DB_READY, get_db_conn_or_pool, create_user_if_necessary
from .log_helper import IS_DEBUG
from .opening_cosmetic_progress import (
    opening_cosmetic_progress_changed,
    refresh_opening_cosmetic_progress,
)
from .opening_migrations import apply_opening_migrations
from .opening_save import (
    get_opening_profile_lock,
    get_opening_profile_path,
    load_opening_profile,
    save_opening_profile,
)
from .opening_save_layout import SaveLayoutError, migrate_opening_save_layout
from .opening_template import build_opening_player_data_template

logger = logging.getLogger(__name__)


def build_player_data_template():
    tmpl_json_obj = const_json_loader[TMPL_JSON].copy()

    # ----------

    skin_table = const_json_loader[SKIN_TABLE]
    charword_table = const_json_loader[CHARWORD_TABLE]
    uniequip_table = const_json_loader[UNIEQUIP_TABLE]
    character_table = const_json_loader[CHARACTER_TABLE]
    char_patch_table = const_json_loader[CHAR_PATCH_TABLE]

    char_id_skin_id_dict = {}

    for skin_id, skin_obj in skin_table["charSkins"]:
        if "@" not in skin_id:
            continue

        tmpl_json_obj["skin"]["characterSkins"][skin_id] = 1
        tmpl_json_obj["skin"]["skinTs"][skin_id] = 1700000000

        char_id = skin_obj["charId"]

        tmpl_id = skin_obj["tmplId"]
        if tmpl_id is not None:
            char_id = tmpl_id

        if char_id not in char_id_skin_id_dict:
            char_id_skin_id_dict[char_id] = skin_id
        else:
            prev_skin_id = char_id_skin_id_dict[char_id]
            if (
                skin_table["charSkins"][skin_id]["displaySkin"]["getTime"]
                >= skin_table["charSkins"][prev_skin_id]["displaySkin"]["getTime"]
            ):
                char_id_skin_id_dict[char_id] = skin_id

    char_id_lst = []

    max_char_num_id = 0

    for char_id, char_obj in character_table:
        if not is_char_id(char_id):
            continue

        if char_id == "char_512_aprot":
            continue

        char_id_lst.append(char_id)

        char_num_id = get_char_num_id(char_id)

        max_char_num_id = max(max_char_num_id, char_num_id)

        tmpl_json_obj["dexNav"]["character"][char_id] = {
            "charInstId": char_num_id,
            "count": 6,
            "classicCount": 0,
        }

        tmpl_json_obj["troop"]["charGroup"][char_id] = {"favorPoint": 25570}

        if char_id in char_id_skin_id_dict:
            skin_id = char_id_skin_id_dict[char_id]
        else:
            skin_id = None
            if char_id in skin_table["buildinEvolveMap"]:
                for i in range(2, -1, -1):
                    i = str(i)
                    if i in skin_table["buildinEvolveMap"][char_id]:
                        skin_id = skin_table["buildinEvolveMap"][char_id][i]
                        break

        if char_id in charword_table["charDefaultTypeDict"]:
            voice_lan = charword_table["charDefaultTypeDict"][char_id]
        else:
            voice_lan = "NONE"

        player_data_char_obj = {
            "instId": char_num_id,
            "charId": char_id,
            "favorPoint": 25570,
            "potentialRank": 5,
            "mainSkillLvl": 7,
            "skin": skin_id,
            "level": char_obj["phases"][-1]["maxLevel"],
            "exp": 0,
            "evolvePhase": len(char_obj["phases"]) - 1,
            "defaultSkillIndex": len(char_obj["skills"]) - 1,
            "gainTime": 1700000000,
            "skills": [],
            "voiceLan": voice_lan,
            "currentEquip": None,
            "equip": {},
            "starMark": 0,
        }

        for i, skill_obj in char_obj["skills"]:
            player_data_char_obj["skills"].append(
                {
                    "skillId": skill_obj["skillId"],
                    "unlock": 1,
                    "state": 0,
                    "specializeLevel": len(skill_obj["levelUpCostCond"]),
                    "completeUpgradeTime": -1,
                },
            )

        if char_id in uniequip_table["charEquip"]:
            for i, uniequip_id in uniequip_table["charEquip"][char_id]:
                if uniequip_id.startswith("uniequip_001_"):
                    uniequip_level = 1
                else:
                    uniequip_level = 3
                player_data_char_obj["equip"][uniequip_id] = {
                    "hide": 0,
                    "locked": 0,
                    "level": uniequip_level,
                }

            player_data_char_obj["currentEquip"] = uniequip_table["charEquip"][char_id][
                -1
            ]

        # --- amiya ---
        if char_id in char_patch_table["infos"]:
            player_data_char_obj["currentTmpl"] = char_id
            player_data_char_obj["tmpl"] = {}

            player_data_char_obj["tmpl"][char_id] = {
                "skinId": player_data_char_obj["skin"],
                "defaultSkillIndex": player_data_char_obj["defaultSkillIndex"],
                "skills": player_data_char_obj["skills"],
                "currentEquip": player_data_char_obj["currentEquip"],
                "equip": player_data_char_obj["equip"],
            }

            player_data_char_obj["skin"] = null
            player_data_char_obj["defaultSkillIndex"] = -1
            player_data_char_obj["skills"] = []
            player_data_char_obj["currentEquip"] = null
            player_data_char_obj["equip"] = {}

            for i, tmpl_id in char_patch_table["infos"][char_id]["tmplIds"]:
                if tmpl_id == char_id:
                    continue

                if tmpl_id in char_id_skin_id_dict:
                    skin_id = char_id_skin_id_dict[tmpl_id]
                else:
                    skin_id = skin_table["buildinPatchMap"][char_id][tmpl_id]

                player_data_char_tmpl_obj = {
                    "skinId": skin_id,
                    "defaultSkillIndex": len(
                        char_patch_table["patchChars"][tmpl_id]["skills"]
                    )
                    - 1,
                    "skills": [],
                    "currentEquip": None,
                    "equip": {},
                }

                for i, skill_obj in char_patch_table["patchChars"][tmpl_id]["skills"]:
                    player_data_char_tmpl_obj["skills"].append(
                        {
                            "skillId": skill_obj["skillId"],
                            "unlock": 1,
                            "state": 0,
                            "specializeLevel": len(skill_obj["levelUpCostCond"]),
                            "completeUpgradeTime": -1,
                        },
                    )

                if tmpl_id in uniequip_table["charEquip"]:
                    for i, uniequip_id in uniequip_table["charEquip"][tmpl_id]:
                        if uniequip_id.startswith("uniequip_001_"):
                            uniequip_level = 1
                        else:
                            uniequip_level = 3
                        player_data_char_tmpl_obj["equip"][uniequip_id] = {
                            "hide": 0,
                            "locked": 0,
                            "level": uniequip_level,
                        }

                    player_data_char_tmpl_obj["currentEquip"] = uniequip_table[
                        "charEquip"
                    ][tmpl_id][-1]

                player_data_char_obj["tmpl"][tmpl_id] = player_data_char_tmpl_obj

        tmpl_json_obj["troop"]["chars"][str(char_num_id)] = player_data_char_obj

    tmpl_json_obj["troop"]["curCharInstId"] = max_char_num_id + 1

    char_id_lst = ConstJson(char_id_lst)

    # ----------

    story_table = const_json_loader[STORY_TABLE]
    for story_id, story_obj in story_table:
        tmpl_json_obj["status"]["flags"][story_id] = 1

    # ----------

    stage_table = const_json_loader[STAGE_TABLE]
    for stage_id, stage_obj in stage_table["stages"]:
        tmpl_json_obj["dungeon"]["stages"][stage_id] = {
            "stageId": stage_id,
            "completeTimes": 1,
            "startTimes": 1,
            "practiceTimes": 0,
            "state": 3,
            "hasBattleReplay": 0,
            "noCostCnt": 0,
        }

        if stage_id.startswith("camp_"):
            tmpl_json_obj["campaignsV2"]["open"]["permanent"].append(stage_id)
            tmpl_json_obj["campaignsV2"]["instances"][stage_id] = {
                "maxKills": 400,
                "rewardStatus": [1, 1, 1, 1, 1, 1, 1, 1],
            }

    # ----------

    handbook_info_table = const_json_loader[HANDBOOK_INFO_TABLE]

    for char_id, handbook_obj in handbook_info_table["handbookDict"]:
        if char_id not in tmpl_json_obj["troop"]["addon"]:
            tmpl_json_obj["troop"]["addon"][char_id] = {}
        tmpl_json_obj["troop"]["addon"][char_id]["story"] = {}
        for i, story_set_obj in handbook_info_table["handbookDict"][char_id][
            "handbookAvgList"
        ]:
            story_set_id = story_set_obj["storySetId"]
            tmpl_json_obj["troop"]["addon"][char_id]["story"][story_set_id] = {
                "fts": 1700000000,
                "rts": 1700000000,
            }

    for char_id, handbook_stage_obj in handbook_info_table["handbookStageData"]:
        if char_id not in tmpl_json_obj["troop"]["addon"]:
            tmpl_json_obj["troop"]["addon"][char_id] = {}
        stage_id = handbook_stage_obj["stageId"]
        tmpl_json_obj["troop"]["addon"][char_id]["stage"] = {
            stage_id: {
                "startTimes": 1,
                "completeTimes": 1,
                "state": 3,
                "fts": 1700000000,
                "rts": 1700000000,
            }
        }

    # ----------

    retro_table = const_json_loader[RETRO_TABLE]

    for block_id, block_obj in retro_table["retroActList"]:
        tmpl_json_obj["retro"]["block"][block_id] = {"locked": 0, "open": 1}

    for trail_id, trail_obj in retro_table["retroTrailList"]:
        tmpl_json_obj["retro"]["trail"][trail_id] = {}
        for i, reward_obj in trail_obj["trailRewardList"]:
            reward_id = reward_obj["trailRewardId"]
            tmpl_json_obj["retro"]["trail"][trail_id][reward_id] = 1

    # ----------

    display_meta_table = const_json_loader[DISPLAY_META_TABLE]

    for i, avatar_obj in display_meta_table["playerAvatarData"]["avatarList"]:
        avatar_id = avatar_obj["avatarId"]
        tmpl_json_obj["avatar"]["avatar_icon"][avatar_id] = {
            "ts": 1700000000,
            "src": "initial",
        }

    for namecard_id, namecard_obj in display_meta_table["nameCardV2Data"]["skinData"]:
        tmpl_json_obj["nameCardStyle"]["skin"]["state"][namecard_id] = {
            "unlock": true,
            "progress": null,
        }

    for i, bg_obj in display_meta_table["homeBackgroundData"]["homeBgDataList"]:
        bg_id = bg_obj["bgId"]
        tmpl_json_obj["background"]["bgs"][bg_id] = {"unlock": 1700000000}

    for i, theme_obj in display_meta_table["homeBackgroundData"]["themeList"]:
        theme_id = theme_obj["id"]
        tmpl_json_obj["homeTheme"]["themes"][theme_id] = {"unlock": 1700000000}

    # ----------

    medal_table = const_json_loader[MEDAL_TABLE]
    for i, medal_obj in medal_table["medalList"]:
        medal_id = medal_obj["medalId"]
        tmpl_json_obj["medal"]["medals"][medal_id] = {
            "id": medal_id,
            "val": [],
            "fts": 1700000000,
            "rts": 1700000000,
        }

    # ----------

    story_review_table = const_json_loader[STORY_REVIEW_TABLE]
    story_review_meta_table = const_json_loader[STORY_REVIEW_META_TABLE]

    for story_review_id, story_review_obj in story_review_table:
        tmpl_json_obj["storyreview"]["groups"][story_review_id] = {
            "rts": 1700000000,
            "stories": [],
            "trailRewards": [],
        }
        for i, story_obj in story_review_table[story_review_id]["infoUnlockDatas"]:
            story_id = story_obj["storyId"]
            tmpl_json_obj["storyreview"]["groups"][story_review_id]["stories"].append(
                {"id": story_id, "uts": 1700000000, "rc": 1}
            )
        if (
            story_review_id
            in story_review_meta_table["miniActTrialData"]["miniActTrialDataMap"]
        ):
            for i, reward_obj in story_review_meta_table["miniActTrialData"][
                "miniActTrialDataMap"
            ][story_review_id]["rewardList"]:
                reward_id = reward_obj["trialRewardId"]
                tmpl_json_obj["storyreview"]["groups"][story_review_id][
                    "trailRewards"
                ].append(reward_id)

    # ----------

    enemy_handbook_table = const_json_loader[ENEMY_HANDBOOK_TABLE]
    for enemy_id, enemy_obj in enemy_handbook_table["enemyData"]:
        tmpl_json_obj["dexNav"]["enemy"]["enemies"][enemy_id] = 1

    # ----------

    activity_table = const_json_loader[ACTIVITY_TABLE]
    for activity_type_id, activity_type_obj in activity_table["activity"]:
        if activity_type_id not in tmpl_json_obj["activity"]:
            tmpl_json_obj["activity"][activity_type_id] = {}
        for activity_id, activity_obj in activity_table["activity"][activity_type_id]:
            if activity_id not in tmpl_json_obj["activity"][activity_type_id]:
                tmpl_json_obj["activity"][activity_type_id][activity_id] = {}

    # ----------

    april_fool_activity_id = "act5fun"

    for activity_id, activity_obj in activity_table["basicInfo"]:
        if activity_obj["type"] == "APRIL_FOOL":
            if (
                activity_obj["startTime"]
                > activity_table["basicInfo"][april_fool_activity_id]["startTime"]
            ):
                april_fool_activity_id = activity_id

    if "APRIL_FOOL" not in tmpl_json_obj["activity"]:
        tmpl_json_obj["activity"]["APRIL_FOOL"] = {}
    tmpl_json_obj["activity"]["APRIL_FOOL"][april_fool_activity_id] = {"isOpen": true}

    # ----------

    climb_tower_table = const_json_loader[CLIMB_TOWER_TABLE]

    tower_id_lst = []

    for tower_id, tower_obj in climb_tower_table["towers"]:
        if tower_obj["towerType"] == "TRAINING":
            continue

        tower_id_lst.append(tower_id)

        tmpl_json_obj["tower"]["outer"]["towers"][tower_id] = {
            "best": 6,
            "reward": [1, 2, 3, 4, 5, 6],
            "unlockHard": true,
            "hardBest": 6,
            "canSweep": true,
            "canSweepHard": true,
        }

    tower_id_lst = ConstJson(tower_id_lst)

    for card_id, card_obj in climb_tower_table["mainCards"]:
        tmpl_json_obj["tower"]["outer"]["pickedGodCard"][card_id] = card_obj[
            "subCardIds"
        ].copy()

        tmpl_json_obj["tower"]["season"]["passWithGodCard"][card_id] = (
            tower_id_lst.copy()
        )

    tower_season = const_json_loader[VERSION_JSON]["tower_season"]
    if not tower_season:
        tower_season_num_id = 1
        while True:
            cur_tower_season = f"tower_season_{tower_season_num_id}"
            if cur_tower_season in climb_tower_table["seasonInfos"]:
                tower_season = cur_tower_season
                tower_season_num_id += 1
            else:
                break
    tmpl_json_obj["tower"]["season"]["id"] = tower_season

    for mission_id, mission_obj in climb_tower_table["missionData"]:
        tmpl_json_obj["tower"]["season"]["missions"][mission_id] = {
            "value": 1,
            "target": 1,
            "hasRecv": true,
        }

    # ----------

    for i, char_id in char_id_lst:
        if character_table[char_id]["isNotObtainable"]:
            continue
        char_num_id = get_char_num_id(char_id)
        tmpl_json_obj["building"]["chars"][str(char_num_id)] = {
            "charId": char_id,
            "lastApAddTime": 1700000000,
            "ap": 8640000,
            "roomSlotId": "",
            "index": -1,
            "changeScale": 0,
            "bubble": {
                "normal": {"add": -1, "ts": 0},
                "assist": {"add": -1, "ts": 0},
                "private": {"add": -1, "ts": 0},
            },
            "workTime": 0,
            "privateRooms": [],
        }

    # place amiya in MEETING by default to avoid error msg
    tmpl_json_obj["building"]["roomSlots"]["slot_36"]["charInstIds"] = [2, -1]
    tmpl_json_obj["building"]["chars"]["2"]["roomSlotId"] = "slot_36"
    tmpl_json_obj["building"]["chars"]["2"]["index"] = 0

    building_data = const_json_loader[BUILDING_DATA]

    for furniture_id, furniture_obj in building_data["customData"]["furnitures"]:
        tmpl_json_obj["building"]["furniture"][furniture_id] = {
            "count": 9999,
            "inUse": 0,
        }

    for music_id, music_obj in building_data["musicData"]["musicDatas"]:
        tmpl_json_obj["building"]["music"]["state"][music_id] = {
            "progress": null,
            "unlock": true,
        }

    # ----------

    rlv2_tmpl_json_obj = const_json_loader[RLV2_TMPL_JSON].copy()

    roguelike_topic_table = const_json_loader[ROGUELIKE_TOPIC_TABLE]

    for theme_id, theme_obj in roguelike_topic_table["topics"]:
        if theme_id not in rlv2_tmpl_json_obj["outer"]:
            rlv2_tmpl_json_obj["outer"][theme_id] = {
                "collect": {
                    "mode": {
                        "NORMAL": {"state": 1, "progress": null},
                        "MONTH_TEAM": {"state": 1, "progress": null},
                        "CHALLENGE": {"state": 1, "progress": null},
                    },
                    "modeGrade": {
                        "NORMAL": {
                            "0": {"state": 2, "progress": null},
                            "1": {"state": 2, "progress": null},
                            "2": {"state": 2, "progress": null},
                            "3": {"state": 2, "progress": null},
                            "4": {"state": 2, "progress": null},
                            "5": {"state": 2, "progress": null},
                            "6": {"state": 2, "progress": null},
                            "7": {"state": 2, "progress": null},
                            "8": {"state": 2, "progress": null},
                            "9": {"state": 2, "progress": null},
                            "10": {"state": 2, "progress": null},
                            "11": {"state": 2, "progress": null},
                            "12": {"state": 2, "progress": null},
                            "13": {"state": 2, "progress": null},
                            "14": {"state": 2, "progress": null},
                            "15": {"state": 2, "progress": null},
                            "16": {"state": 2, "progress": null},
                            "17": {"state": 2, "progress": null},
                            "18": {"state": 2, "progress": null},
                        },
                        "MONTH_TEAM": {"0": {"state": 2, "progress": null}},
                        "CHALLENGE": {"0": {"state": 2, "progress": null}},
                    },
                },
                "record": {
                    "stageCnt": {},
                    "bandGrade": {},
                },
            }

            for stage_id, stage_obj in roguelike_topic_table["details"][theme_id][
                "stages"
            ]:
                rlv2_tmpl_json_obj["outer"][theme_id]["record"]["stageCnt"][
                    stage_id
                ] = 1

    tmpl_json_obj["rlv2"] = rlv2_tmpl_json_obj

    # ----------

    sandbox_tmpl_json_obj = const_json_loader[SANDBOX_TMPL_JSON].copy()

    tmpl_json_obj["sandboxPerm"] = sandbox_tmpl_json_obj

    # ----------

    crisis_v2_tmpl_json_obj = const_json_loader[CRISIS_V2_TMPL_JSON].copy()

    crisis_v2_season = const_json_loader[VERSION_JSON]["crisis_v2_season"]

    if not crisis_v2_season:
        crisis_v2_season = ""

    crisis_v2_tmpl_json_obj["current"] = crisis_v2_season

    tmpl_json_obj["crisisV2"] = crisis_v2_tmpl_json_obj

    # ----------

    squad_json = const_json_loader[SQUAD_JSON]

    default_squad = []

    for i, squad_char_obj in squad_json["default"]:
        default_squad.append(
            {
                "charInstId": get_char_num_id(squad_char_obj["char_id"]),
                "skillIndex": squad_char_obj["skill_index"],
                "currentEquip": squad_char_obj["current_equip"],
            }
        )

    for i in range(len(default_squad), 12):
        default_squad.append(null)

    for i in range(4):
        tmpl_json_obj["troop"]["squads"][str(i)]["slots"] = default_squad

    # ----------

    for slot_obj in tmpl_json_obj["recruit"]["normal"]["slots"].values():
        slot_obj["tags"] = [11, 2, 10, 19, 14]

    # ----------

    char_meta_table = const_json_loader[CHAR_META_TABLE]

    if "charMasterDataMap" in char_meta_table:
        for char_master_id, char_master_obj in char_meta_table["charMasterDataMap"]:
            char_id = char_master_obj["charId"]
            char_num_id = get_char_num_id(char_id)

            char_obj = tmpl_json_obj["troop"]["chars"][str(char_num_id)]

            if "master" not in char_obj:
                char_obj["master"] = {}

            char_obj["master"][char_master_id] = len(char_master_obj["levelList"])

    # ----------

    campaign_table = const_json_loader[CAMPAIGN_TABLE]

    tmpl_json_obj["campaignsV2"]["open"]["rGroup"] = campaign_table[
        "campaignRotateStageOpenTimes"
    ][-1]["groupId"]

    # ----------

    display_meta_table = const_json_loader[DISPLAY_META_TABLE]

    if "artGalleryCollectData" in display_meta_table:
        for _, collection_set_obj in display_meta_table["artGalleryCollectData"][
            "collectionSets"
        ]:
            for mission_id, _ in collection_set_obj["missionList"]:
                tmpl_json_obj["gallery"]["collectionRewards"][mission_id] = 1

    if "magazineLeafData" in display_meta_table:
        for leaf_id, _ in display_meta_table["magazineLeafData"]["leafMap"]:
            tmpl_json_obj["gallery"]["leafMap"][leaf_id] = {
                "leafId": leaf_id,
                "charSkin": null,
                "decorList": [],
                "getTs": 1700000000,
                "version": 0,
            }

    if "stickerData" in display_meta_table:
        for sticker_id, _ in display_meta_table["stickerData"]["stickerMap"]:
            tmpl_json_obj["gallery"]["stickerMap"][sticker_id] = 1700000000

    # ----------

    crisis_v2_table = const_json_loader[CRISIS_V2_TABLE]
    if "recalRuneData" in crisis_v2_table:
        for season_id, season_obj in crisis_v2_table["recalRuneData"]["seasons"]:
            tmpl_json_obj["recalRune"]["seasons"][season_id] = {
                "stage": {},
                "reward": {"junior": 1, "senior": 1},
            }

            for stage_id, stage_obj in season_obj["stages"]:
                rune_lst = [rune_id for rune_id, _ in stage_obj["runes"]]

                tmpl_json_obj["recalRune"]["seasons"][season_id]["stage"][stage_id] = {
                    "state": 1,
                    "record": 25,
                    "runes": rune_lst,
                }

    # ----------

    display_meta_table = const_json_loader[DISPLAY_META_TABLE]

    tmpl_json_obj["emoticon"]["unlockTheme"] = []

    for emoticon_id, emoticon_obj in display_meta_table["emoticonData"][
        "emoticonThemeDataDict"
    ]:
        tmpl_json_obj["emoticon"]["unlockTheme"].append(emoticon_id)

    # ----------

    player_data_template = ConstJson(tmpl_json_obj)
    return player_data_template, char_id_lst


player_data_template, char_id_lst = build_player_data_template()


class DeltaJsonBaseState(Enum):
    DEFAULT = 0
    DELETED = 1


class DeltaJsonOverlayState(Enum):
    MISSING = 0
    DICT = 1
    NON_DICT = 2


class _DeltaJsonDeleteOp:
    pass


DeltaJsonDeleteOp = _DeltaJsonDeleteOp()


class DeltaJson:
    def __init__(
        self,
        modified_dict=None,
        deleted_dict=None,
    ):
        if modified_dict is None:
            self.modified_dict = {}
        else:
            self.modified_dict = modified_dict
        if deleted_dict is None:
            self.deleted_dict = {}
        else:
            self.deleted_dict = deleted_dict

    def reset(self):
        self.modified_dict = {}
        self.deleted_dict = {}

    def reset_key(self, key):
        if key in self.modified_dict:
            del self.modified_dict[key]

        if key in self.deleted_dict:
            del self.deleted_dict[key]

    def get_child_delta_json(self, key):
        if key not in self.modified_dict:
            self.modified_dict[key] = {}

        if key not in self.deleted_dict:
            self.deleted_dict[key] = {}

        return DeltaJson(self.modified_dict[key], self.deleted_dict[key])

    def get_key_status(self, key):
        if key in self.deleted_dict and self.deleted_dict[key] is None:
            base_state = DeltaJsonBaseState.DELETED
        else:
            base_state = DeltaJsonBaseState.DEFAULT

        if key in self.modified_dict:
            if isinstance(self.modified_dict[key], dict):
                overlay_state = DeltaJsonOverlayState.DICT
            else:
                overlay_state = DeltaJsonOverlayState.NON_DICT
        else:
            overlay_state = DeltaJsonOverlayState.MISSING

        return base_state, overlay_state

    def get_key_value(self, key):
        return self.modified_dict[key]

    def set_key_primitive_value(self, key, primitive_value, is_in_base):
        if isinstance(primitive_value, dict) and primitive_value:
            raise ValueError(
                f"DeltaJson: internal err, non empty dict primitive_value {primitive_value}"
            )

        if primitive_value == DeltaJsonDeleteOp:
            self.modified_dict.pop(key, None)
        else:
            self.modified_dict[key] = primitive_value

        if is_in_base:
            self.deleted_dict[key] = None


EmptyConstJson = ConstJson({})


def recursive_delete(base_dict: dict, deleted_dict: dict):
    for key, value in deleted_dict.items():
        if isinstance(value, dict):
            # get_child_delta_json leaves an empty entry for keys the base never had.
            if key in base_dict:
                recursive_delete(base_dict[key], value)
        else:
            del base_dict[key]


def recursive_update(base_dict: dict, overlay_dict: dict):
    for key, value in overlay_dict.items():
        if (
            key in base_dict
            and isinstance(base_dict[key], dict)
            and isinstance(value, dict)
        ):
            recursive_update(base_dict[key], value)
        else:
            base_dict[key] = value


class OverlayJson(ConstJsonLike):
    def __init__(self, const_json_like: ConstJsonLike, delta_json: DeltaJson):
        self.const_json_like = const_json_like
        self.delta_json = delta_json

    def _contains(self, key, base_state, overlay_state):
        if base_state == DeltaJsonBaseState.DEFAULT:
            return key in self.const_json_like or key in self.delta_json.modified_dict
        else:
            if overlay_state == DeltaJsonOverlayState.MISSING:
                return False
            return True

    def __contains__(self, key):
        base_state, overlay_state = self.delta_json.get_key_status(key)

        return self._contains(key, base_state, overlay_state)

    def __getitem__(self, key):
        base_state, overlay_state = self.delta_json.get_key_status(key)

        if not self._contains(key, base_state, overlay_state):
            raise KeyError(f"OverlayJson: key {key} not found")

        if base_state == DeltaJsonBaseState.DEFAULT and key in self.const_json_like:
            value = self.const_json_like[key]
            if (isinstance(value, ConstJson) and value.is_dict) or isinstance(
                value, OverlayJson
            ):
                return OverlayJson(value, self.delta_json.get_child_delta_json(key))
            return value

        value = self.delta_json.get_key_value(key)

        if isinstance(value, dict):
            return OverlayJson(
                EmptyConstJson, self.delta_json.get_child_delta_json(key)
            )
        else:
            if isinstance(value, list):
                return ConstJson(value)
            return value

    def __iter__(self):
        done_key_set = set()
        for key, value in self.const_json_like:
            if key in self and key not in done_key_set:
                done_key_set.add(key)
                yield key, self[key]

        for key in self.delta_json.modified_dict:
            if key in self and key not in done_key_set:
                done_key_set.add(key)
                yield key, self[key]

    def __len__(self):
        i = 0
        for key, value in self:
            i += 1
        return i

    def copy(self):
        json_obj = self.const_json_like.copy()

        recursive_delete(json_obj, self.delta_json.deleted_dict)

        modified_dict = deepcopy(self.delta_json.modified_dict)
        recursive_update(json_obj, modified_dict)
        return json_obj

    def __setitem__(self, key, value):
        if isinstance(value, dict):
            if key not in self or not isinstance(self[key], OverlayJson):
                self.delta_json.set_key_primitive_value(
                    key, {}, key in self.const_json_like
                )
            child_overlay_json = self[key]
            for k, v in value.items():
                child_overlay_json[k] = v
        else:
            self.delta_json.set_key_primitive_value(
                key, value, key in self.const_json_like
            )

    def __delitem__(self, key):
        if key not in self:
            raise KeyError(f"OverlayJson: key {key} not found")
        self.delta_json.set_key_primitive_value(
            key, DeltaJsonDeleteOp, key in self.const_json_like
        )


def _flush_pending_replacements(overlay_json, delta_json, *, nested):
    deleted, modified = delta_json.deleted_dict, delta_json.modified_dict
    for key in deleted.keys() & modified.keys():
        value = modified[key]
        if deleted[key] is None:
            # The normal merge would otherwise recover the old keys of a replaced dictionary.
            if isinstance(value, dict):
                del overlay_json[key]
            del deleted[key]
        elif nested and isinstance(value, dict) and key in overlay_json:
            _flush_pending_replacements(overlay_json[key], delta_json.get_child_delta_json(key), nested=True)


def recursive_flush_deleted_dict(
    overlay_json: OverlayJson,
    delta_json: DeltaJson,
    parent_hg_deleted_dict: dict,
    parent_key: str,
):
    deleted_key_lst = [
        key for key, value in delta_json.deleted_dict.items()
        if value is None and key not in delta_json.modified_dict
    ]
    for key in deleted_key_lst:
        del overlay_json[key]
        del delta_json.deleted_dict[key]

    # A node with direct deletions is a wire list, but sibling replacements still publish now.
    _flush_pending_replacements(overlay_json, delta_json, nested=bool(deleted_key_lst))

    if deleted_key_lst:
        parent_hg_deleted_dict[parent_key] = deleted_key_lst
    else:
        parent_hg_deleted_dict[parent_key] = {}

        for key, value in delta_json.deleted_dict.items():
            if key in overlay_json:
                child_overlay_json = overlay_json[key]
                child_delta_json = delta_json.get_child_delta_json(key)
                recursive_flush_deleted_dict(
                    child_overlay_json,
                    child_delta_json,
                    parent_hg_deleted_dict[parent_key],
                    key,
                )


def recursive_collapse_deleted_dict(target_dict: dict):
    if isinstance(target_dict, list):
        return

    deleted_key_lst = []

    for key in target_dict:
        value = target_dict[key]
        if isinstance(value, dict):
            if value:
                recursive_collapse_deleted_dict(value)
            value = target_dict[key]

            if not value:
                deleted_key_lst.append(key)

    for key in deleted_key_lst:
        del target_dict[key]


class FileBasedDeltaJson(DeltaJson, SavableThing):
    @classmethod
    async def create(cls, path: str):
        json_obj = await load_delta_json_obj(path)

        delta_json = cls(
            modified_dict=json_obj["modified"], deleted_dict=json_obj["deleted"]
        )

        delta_json.path = path

        return delta_json

    async def save(self):
        await save_delta_json_obj(self.path, self.modified_dict, self.deleted_dict)


class DBBasedDeltaJson(DeltaJson, SavableThing):
    @classmethod
    async def create(
        cls,
        column_name: str,
        username: str,
        save_aggregator=None,
    ):
        if save_aggregator is None:
            json_obj = await cls.load_delta_json_obj_from_db(column_name, username)
        else:
            json_obj = save_aggregator.get(column_name)
        if not json_obj:
            json_obj = {"modified": {}, "deleted": {}}

        delta_json = cls(
            modified_dict=json_obj["modified"], deleted_dict=json_obj["deleted"]
        )

        delta_json.column_name = column_name
        delta_json.username = username
        delta_json.save_aggregator = save_aggregator

        return delta_json

    @classmethod
    async def load_delta_json_obj_from_db(cls, column_name: str, username: str):
        from psycopg import sql

        pool = get_db_conn_or_pool()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    sql.SQL(
                        "SELECT {column_name} FROM player_data WHERE username = %s",
                    ).format(column_name=sql.Identifier(column_name)),
                    (username,),
                )
                return (await cur.fetchone())[0]

    async def save(self):
        from psycopg import sql
        from psycopg.types.json import Json

        save_obj = Json(
            {
                "modified": self.modified_dict,
                "deleted": self.deleted_dict,
            }
        )
        if self.save_aggregator is not None:
            self.save_aggregator.set(
                self.column_name,
                save_obj,
            )
            return
        pool = get_db_conn_or_pool()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    sql.SQL(
                        "UPDATE player_data SET {column_name} = %s WHERE username = %s",
                    ).format(column_name=sql.Identifier(self.column_name)),
                    (
                        save_obj,
                        self.username,
                    ),
                )
                await conn.commit()


class DBSaveAggregator:
    def __init__(self, username):
        self.username = username
        self.kv_dict = {}

    def get(self, key):
        return self.kv_dict.pop(key)

    def set(self, key, value):
        self.kv_dict[key] = value

    async def load(self):
        pool = get_db_conn_or_pool()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT delta, pending_delta, extra FROM player_data WHERE username = %s",
                    (self.username,),
                )
                delta, pending_delta, extra = await cur.fetchone()

                self.set("delta", delta)
                self.set("pending_delta", pending_delta)
                self.set("extra", extra)

    async def save(self):
        pool = get_db_conn_or_pool()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE player_data SET delta = %s, pending_delta = %s, extra = %s WHERE username = %s",
                    (
                        self.get("delta"),
                        self.get("pending_delta"),
                        self.get("extra"),
                        self.username,
                    ),
                )
                await conn.commit()


def is_opening_mode():
    config = const_json_loader[CONFIG_JSON]
    return "opening_mode" in config and config["opening_mode"]


class PlayerData(OverlayJson, SavableThing):
    DEFAULT_TOKEN = "_"

    @classmethod
    def get_token(cls, player_id=None, request=None):
        if request is not None:
            return request.headers.get("secret", cls.DEFAULT_TOKEN)
        return cls.DEFAULT_TOKEN if player_id is None else player_id

    @classmethod
    def _from_save(
        cls,
        template,
        sav_delta_json,
        sav_pending_delta_json,
        extra_save,
        battle_replay_manager=None,
        *,
        opening_profile_path=None,
        save_aggregator=None,
    ):
        json_with_delta = OverlayJson(template, sav_delta_json)
        player_data = cls(json_with_delta, sav_pending_delta_json)
        player_data.opening_profile_path = opening_profile_path
        player_data.save_aggregator = save_aggregator
        player_data.sav_delta_json = sav_delta_json
        player_data.sav_pending_delta_json = sav_pending_delta_json
        player_data.battle_replay_manager = battle_replay_manager
        player_data.extra_save = extra_save
        player_data.json_with_delta = json_with_delta
        return player_data

    @classmethod
    def _from_opening_profile(cls, path, profile, timestamp):
        extra_save = BasicExtraSave()
        if profile is None:
            template = ConstJson(build_opening_player_data_template(timestamp))
            saved = DeltaJson()
            pending = DeltaJson()
            extra_save.reset()
        else:
            template = ConstJson(profile["template"])
            delta = profile["delta"]
            saved = DeltaJson(delta["modified"], delta["deleted"])
            delta = profile["pending_delta"]
            pending = DeltaJson(delta["modified"], delta["deleted"])
            extra_save.save_obj = profile["extra"]
        return cls._from_save(template, saved, pending, extra_save, opening_profile_path=path)

    @classmethod
    async def create(cls, player_id=None, request=None):
        token = cls.get_token(player_id, request)
        username = get_username_by_token(token)

        config = const_json_loader[CONFIG_JSON]
        template = player_data_template
        if is_opening_mode():
            path = get_opening_profile_path(OPENING_SAV_DIRPATH, username)
            profile = await load_opening_profile(path)
            timestamp = int(faketime())
            player_data = cls._from_opening_profile(path, profile, timestamp)
            apply_opening_migrations(player_data, timestamp)
            player_data.battle_replay_manager = BattleReplayManager(path.parent / "replay")
            return player_data

        if config["multi_user"]:
            if IS_DB_READY:
                await create_user_if_necessary(username)

                save_aggregator = DBSaveAggregator(username)

                await save_aggregator.load()

                (
                    sav_delta_json,
                    sav_pending_delta_json,
                    extra_save,
                ) = await asyncio.gather(
                    DBBasedDeltaJson.create(
                        "delta",
                        username,
                        save_aggregator,
                    ),
                    DBBasedDeltaJson.create(
                        "pending_delta",
                        username,
                        save_aggregator,
                    ),
                    DBExtraSave.create(
                        username,
                        save_aggregator,
                    ),
                )

                battle_replay_manager = DBBattleReplayManager(
                    username,
                )
            else:
                save_aggregator = None

                (
                    sav_delta_json,
                    sav_pending_delta_json,
                    extra_save,
                ) = await asyncio.gather(
                    FileBasedDeltaJson.create(
                        os.path.join(MULTI_USER_SAV_DIRPATH, username, "delta.json")
                    ),
                    FileBasedDeltaJson.create(
                        os.path.join(
                            MULTI_USER_SAV_DIRPATH, username, "pending_delta.json"
                        )
                    ),
                    ExtraSave.create(
                        os.path.join(MULTI_EXTRA_SAVE_DIRPATH, username, "extra.json")
                    ),
                )

                battle_replay_manager = BattleReplayManager(
                    os.path.join(MULTI_REPLAY_DIRPATH, username)
                )
        else:
            save_aggregator = None

            (
                sav_delta_json,
                sav_pending_delta_json,
                extra_save,
            ) = await asyncio.gather(
                FileBasedDeltaJson.create(SAV_DELTA_JSON),
                FileBasedDeltaJson.create(SAV_PENDING_DELTA_JSON),
                ExtraSave.create(EXTRA_SAVE_FILEPATH),
            )

            battle_replay_manager = BattleReplayManager(REPLAY_DIRPATH)

        return cls._from_save(
            template,
            sav_delta_json,
            sav_pending_delta_json,
            extra_save,
            battle_replay_manager,
            save_aggregator=save_aggregator,
        )

    @property
    def is_opening(self):
        return self.opening_profile_path is not None

    async def save(self):
        if self.is_opening:
            # Keep the publish within the request lock even if the request is cancelled.
            save_opening_profile(
                self.opening_profile_path,
                self.json_with_delta.const_json_like.json_obj,
                self.sav_delta_json,
                self.sav_pending_delta_json,
                self.extra_save.save_obj,
            )
            return

        await asyncio.gather(
            self.sav_delta_json.save(),
            self.sav_pending_delta_json.save(),
            self.extra_save.save(),
        )

        if self.save_aggregator is not None:
            await self.save_aggregator.save()

    def reset(self):
        self.sav_delta_json.reset()
        self.sav_pending_delta_json.reset()
        self.extra_save.reset()

    def reset_key(self, key):
        self.sav_delta_json.reset_key(key)
        self.sav_pending_delta_json.reset_key(key)

    def build_delta_response(self):
        if self.is_opening and opening_cosmetic_progress_changed(
            self.sav_pending_delta_json.modified_dict
        ):
            refresh_opening_cosmetic_progress(self, int(faketime()))
        helper_dict = {}
        helper_str = "_"
        recursive_flush_deleted_dict(
            self.json_with_delta, self.sav_pending_delta_json, helper_dict, helper_str
        )
        hg_deleted_dict = helper_dict[helper_str]

        hg_modifed_dict = deepcopy(self.sav_pending_delta_json.modified_dict)
        for key, value in self.sav_pending_delta_json.modified_dict.items():
            self.json_with_delta[key] = value
        self.sav_pending_delta_json.modified_dict = {}

        recursive_collapse_deleted_dict(self.sav_delta_json.deleted_dict)
        recursive_collapse_deleted_dict(self.sav_pending_delta_json.deleted_dict)

        recursive_collapse_deleted_dict(hg_deleted_dict)

        return {"modified": hg_modifed_dict, "deleted": hg_deleted_dict}


def _strict_opening_profile_paths(root, failures):
    try:
        entries = sorted(root.iterdir())
    except OSError as error:
        logger.exception("Could not scan opening profile directory %s", root)
        failures.append({"stage": "scan", "profile": None, "error": type(error).__name__})
        return

    for index, entry in enumerate(entries, start=1):
        try:
            mode = entry.lstat().st_mode
            if S_ISLNK(mode):
                raise ValueError("Opening profile directory is a symlink")
            if not S_ISDIR(mode):
                continue
            path = entry / "profile.json"
            try:
                profile_mode = path.lstat().st_mode
            except FileNotFoundError:
                entry.lstat()
                continue
            if not S_ISREG(profile_mode):
                raise ValueError("Opening profile is not a regular file")
        except (OSError, ValueError) as error:
            logger.exception("Could not scan opening profile entry %s", entry)
            failures.append({"stage": "scan", "profile": index, "error": type(error).__name__})
            continue
        yield index, path


def _validate_opening_profile_structure(profile):
    if type(profile["template_version"]) is not int:
        raise ValueError("Invalid opening profile template version")
    if not isinstance(profile["template"], dict) or not isinstance(profile["extra"], dict):
        raise ValueError("Invalid opening profile template or metadata")
    core_sections = ("status", "dungeon", "inventory", "consumable")
    for name in core_sections:
        if not isinstance(profile["template"].get(name), dict):
            raise ValueError(f"Invalid opening profile template section: {name}")
    for name in ("delta", "pending_delta"):
        delta = profile[name]
        if not isinstance(delta, dict) or not all(
            isinstance(delta.get(key), dict) for key in ("modified", "deleted")
        ):
            raise ValueError(f"Invalid opening profile delta: {name}")
        modified = delta["modified"]
        if any(
            section in modified and not isinstance(modified[section], dict)
            for section in core_sections
        ):
            raise ValueError(f"Invalid opening profile delta section: {name}")


def _validate_opening_login_status(player_data):
    # Materialize only the login's AP state without altering either saved delta.
    section = "status"
    view = player_data.json_with_delta.const_json_like
    for delta in (player_data.sav_delta_json, player_data.sav_pending_delta_json):
        modified = {section: deepcopy(delta.modified_dict[section])} if section in delta.modified_dict else {}
        deleted = {section: deepcopy(delta.deleted_dict[section])} if section in delta.deleted_dict else {}
        recursive_collapse_deleted_dict(deleted)
        view = OverlayJson(view, DeltaJson(modified, deleted))
    status = view[section].copy()
    for key in ("ap", "maxAp", "lastApAddTime"):
        if type(status.get(key)) is not int:
            raise ValueError(f"Invalid opening login status: {key}")


async def migrate_opening_profiles(*, strict=False):
    report = {"verified": 0, "migrated": 0, "failures": []} if strict else None
    if not is_opening_mode():
        if strict:
            report["failures"].append(
                {"stage": "configuration", "profile": None, "error": "OpeningModeRequired"}
            )
        return report

    layout = migrate_opening_save_layout()
    if layout["failures"]:
        if not strict:
            raise SaveLayoutError(layout["failures"])
        report["failures"].extend(
            {"stage": "layout", "profile": None, "error": failure["error"]} for failure in layout["failures"]
        )
        return report

    root = Path(OPENING_SAV_DIRPATH)
    paths = (
        _strict_opening_profile_paths(root, report["failures"])
        if strict else enumerate(root.glob("*/profile.json"), start=1)
    )
    for index, path in paths:
        stage = "read"
        try:
            async with get_opening_profile_lock(path):
                profile = await load_opening_profile(path)
                if profile is None:
                    if strict:
                        raise FileNotFoundError(path)
                    continue
                if strict:
                    _validate_opening_profile_structure(profile)
                stage = "migrate"
                timestamp = int(faketime())
                player_data = PlayerData._from_opening_profile(path, profile, timestamp)
                changed = apply_opening_migrations(player_data, timestamp)
                if strict:
                    stage = "verify"
                    _validate_opening_login_status(player_data)
                    if not S_ISREG(path.lstat().st_mode):
                        raise ValueError("Opening profile is not a regular file")
                if not changed:
                    if strict:
                        report["verified"] += 1
                    continue
                # Keep pending player changes available to the next response.
                recursive_collapse_deleted_dict(player_data.sav_delta_json.deleted_dict)
                recursive_collapse_deleted_dict(player_data.sav_pending_delta_json.deleted_dict)
                stage = "write"
                await player_data.save()
                if strict:
                    report["migrated"] += 1
        except Exception as error:
            if not strict and not isinstance(error, (OSError, TypeError, ValueError, KeyError)):
                raise
            logger.exception("Could not migrate opening profile %s", path)
            if strict:
                report["failures"].append(
                    {"stage": stage, "profile": index, "error": type(error).__name__}
                )
    return report


MESSAGE_COOLDOWN = 60


def handle_message(player_data, json_response):
    cur_ts = time.time()
    last_message_ts = player_data.extra_save.save_obj.get("last_message_ts", 0)

    if cur_ts - last_message_ts < MESSAGE_COOLDOWN:
        return

    message_json = const_json_loader[MESSAGE_JSON]

    received_message_lst = player_data.extra_save.save_obj["received_message_lst"]

    for message_idx, message_obj in message_json["message_lst"]:
        message_id = message_obj["message_id"]
        if message_id not in received_message_lst:
            received_message_lst.append(message_id)

            message_str = message_obj["message_str"]
            payload_obj = {
                "content": message_str,
                "loop": 3,
                "majorVersion": "369",
            }

            json_response.setdefault("pushMessage", []).append(
                {
                    "path": "flushAlerts",
                    "payload": {"data": json.dumps(payload_obj)},
                }
            )

            player_data.extra_save.save_obj["last_message_ts"] = cur_ts

            break


def pending_opening_medal_awards(player_data):
    if not player_data.is_opening:
        return []
    pending_medals = player_data.sav_pending_delta_json.modified_dict.get("medal", {}).get("medals", {})
    return [medal_id for medal_id, record in pending_medals.items() if record.get("fts", -1) > 0]


def handle_opening_medal_message(player_data, json_response, previous_pending_awards):
    if "errorCode" in json_response:
        return
    pending_awards = [
        medal_id for medal_id in pending_opening_medal_awards(player_data) if medal_id not in previous_pending_awards
    ]
    if not pending_awards:
        return
    # The saved layer does not contain this request's pending medal writes.
    saved_medals = player_data.json_with_delta["medal"]["medals"]
    medal_ids = [medal_id for medal_id in pending_awards if not has_earned_medal(saved_medals, medal_id)]
    if medal_ids:
        json_response.setdefault("pushMessage", []).append(
            {"path": "medalFinish", "payload": {"idList": medal_ids}}
        )


def serialize_opening_player_request(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        if not is_opening_mode():
            return await func(*args, **kwargs)

        username = get_username_by_token(
            PlayerData.get_token(request=kwargs.get("request"))
        )
        path = get_opening_profile_path(OPENING_SAV_DIRPATH, username)
        async with get_opening_profile_lock(path):
            return await func(*args, **kwargs)

    return wrapper


def serialize_legacy_player_request(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        if is_opening_mode():
            return await func(*args, **kwargs)

        multi_user = const_json_loader[CONFIG_JSON]["multi_user"]
        save_path = SAV_DELTA_JSON
        if multi_user:
            username = get_username_by_token(
                PlayerData.get_token(request=kwargs.get("request"))
            )
            save_path = os.path.join(MULTI_USER_SAV_DIRPATH, username, "delta.json")
        if multi_user and IS_DB_READY:
            key = ("legacy_db", username)
        else:
            key = os.path.normcase(os.path.realpath(save_path))
        async with get_opening_profile_lock(key):
            return await func(*args, **kwargs)

    return wrapper


def player_data_decorator(func):
    func_sig = inspect.signature(func)
    func_param_lst = [
        i for i in func_sig.parameters.values() if i.name != "player_data"
    ]

    @wraps(func)
    async def wrapper(*args, **kwargs):
        request = kwargs.get("request")
        player_data = await PlayerData.create(request=request)
        # Migrated awards can already be pending when the handler starts.
        previous_pending_awards = set(pending_opening_medal_awards(player_data))
        previous_furniture = opening_furniture_stock_increases(player_data)
        previous_progress = opening_medal_progress_marker(player_data) if player_data.is_opening else None
        battle = battle_reports.prepare(request, player_data)
        audit = item_audit.begin(request, player_data)
        try:
            json_response = await func(player_data, *args, **kwargs)
        except Exception as error:
            await battle_reports.record(battle, player_data, error=error)
            raise

        if not isinstance(json_response, dict):
            await battle_reports.record(battle, player_data, response=json_response)
            return json_response

        # Receipt-bearing handlers can reuse their stored return value on retry.
        json_response = json_response.copy()
        if "pushMessage" in json_response:
            json_response["pushMessage"] = json_response["pushMessage"].copy()
        if player_data.is_opening:
            refresh_opening_furniture_acquisition_medals(player_data, int(faketime()), previous_furniture)
            stale_writers = opening_medal_progress_changed(player_data, previous_progress)
            if stale_writers:
                publish_opening_medal_progress(player_data, int(faketime()), stale_writers)
        handle_message(player_data, json_response)
        handle_opening_medal_message(player_data, json_response, previous_pending_awards)

        delta_response = player_data.build_delta_response()
        if player_data.is_opening:
            project_v2_for_client(
                delta_response["modified"], profile=player_data, deleted=delta_response["deleted"],
            )
            project_v3_rest_for_client(delta_response["modified"], profile=player_data)
        json_response["playerDataDelta"] = delta_response
        if player_data.is_opening and request is not None:
            # Publish the receipt and gameplay changes together, including the original UI delta.
            store_opening_action(player_data, request, json_response)
        await player_data.save()
        await item_audit.finish(audit, player_data)

        if request is not None and "errorCode" in json_response:
            request.state.diagnostic_error_code = json_response["errorCode"]

        if IS_DEBUG:
            delta_response_str = json.dumps(delta_response, ensure_ascii=False)
            logger.debug(delta_response_str)

        response = Response(content=orjson.dumps(json_response), media_type="application/json")
        await battle_reports.record(battle, player_data, response=json_response)
        return response

    wrapper.__signature__ = func_sig.replace(parameters=func_param_lst)

    return serialize_opening_player_request(wrapper)
