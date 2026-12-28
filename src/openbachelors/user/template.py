from .. import content
from ..const.filepath import (
    CHARACTER_TABLE,
    CHAR_PATCH_TABLE,
    CHARWORD_TABLE,
    RETRO_TABLE,
    SKIN_TABLE,
    TMPL_JSON,
)
from ..util.const_json_loader import const_json_loader
from ..util.helper import get_char_num_id
from ..mission.missions import initialize_opening_missions
from ..char_build.favor import inherited_opening_trust
from .local_operator import OWNED


OPENING_STAGE_ID = "main_00-01"
OPENING_CHAR_IDS = (
    "char_002_amiya",
    "char_502_nblade",
    "char_500_noirc",
    "char_503_rang",
)


def record_opening_operator_groups(dex, inst_id, character):
    teams = dex["teamV2"]
    for field in ("nationId", "groupId", "teamId"):
        group_id = character[field]
        if group_id:
            if group_id not in teams:
                teams[group_id] = {}
            members = teams[group_id]
            if inst_id not in members or members[inst_id] <= 0:
                members[inst_id] = 1


def operator_asset_issues():
    """Report missing default portraits and voices without changing recruitment."""
    skins = const_json_loader[SKIN_TABLE]
    defaults, portraits = skins["buildinEvolveMap"], skins["charSkins"]
    voices = const_json_loader[CHARWORD_TABLE]["charDefaultTypeDict"]
    for key, row in const_json_loader[CHARACTER_TABLE]:
        if not key.startswith("char_") or row["isNotObtainable"] or row["profession"] in ("TOKEN", "TRAP"):
            continue
        missing = []
        skin = defaults[key]["0"] if key in defaults and "0" in defaults[key] else None
        if skin not in portraits or "portraitId" not in portraits[skin] or not portraits[skin]["portraitId"]:
            missing.append("默认立绘")
        silent = key in const_json_loader.local_operator and skin in portraits and portraits[skin]["voiceType"] == "NONE"
        if not silent and (key not in voices or not voices[key] or voices[key] == "NONE"):
            missing.append("默认语音")
        if missing:
            yield {"id": f"operator-assets:{key}", "state": "off",
                   "reason": f"干员「{row['name']}」缺少{'、'.join(missing)}，请核对资源表。"}


def add_opening_operator(player_data, char_id, gain_time):
    char_num_id = get_char_num_id(char_id)
    inst_id = str(char_num_id)
    troop = player_data["troop"]
    if inst_id in troop["chars"]:
        raise ValueError(f"Operator already owned: {char_id}")

    character = const_json_loader[CHARACTER_TABLE][char_id]
    voice_types = const_json_loader[CHARWORD_TABLE]["charDefaultTypeDict"]
    skins = const_json_loader[SKIN_TABLE]["buildinEvolveMap"]
    skin_id = (
        skins[char_id]["0"] if char_id in skins and "0" in skins[char_id] else None
    )
    skills = []
    for _, skill in character["skills"]:
        unlock_cond = skill["unlockCond"]
        skills.append(
            {
                "skillId": skill["skillId"],
                "unlock": int(
                    unlock_cond["phase"] == "PHASE_0" and unlock_cond["level"] <= 1
                ),
                "state": 0,
                "specializeLevel": 0,
                "completeUpgradeTime": -1,
            }
        )
    default_skill_idx = next(
        (i for i, skill in enumerate(skills) if skill["unlock"]), -1
    )
    char_obj = {
        "instId": char_num_id,
        "charId": char_id,
        "favorPoint": inherited_opening_trust(troop, char_id),
        "potentialRank": 0,
        "mainSkillLvl": 1,
        "skin": skin_id,
        "level": 1,
        "exp": 0,
        "evolvePhase": 0,
        "defaultSkillIndex": default_skill_idx,
        "gainTime": gain_time,
        "skills": skills,
        "voiceLan": voice_types[char_id] if char_id in voice_types else "NONE",
        "currentEquip": None,
        "equip": {},
        "starMark": 0,
    }
    if char_id in const_json_loader[CHAR_PATCH_TABLE]["infos"]:
        char_obj.update(
            skin=None,
            defaultSkillIndex=-1,
            skills=[],
            currentTmpl=char_id,
            tmpl={
                char_id: {
                    "skinId": skin_id,
                    "defaultSkillIndex": default_skill_idx,
                    "skills": skills,
                    "currentEquip": None,
                    "equip": {},
                }
            },
        )

    troop["chars"][inst_id] = char_obj
    troop["charGroup"][char_id] = {"favorPoint": char_obj["favorPoint"]}
    troop["curCharInstId"] = max(troop["curCharInstId"], char_num_id + 1)
    dex = player_data["dexNav"]
    dex["character"][char_id] = {
        "charInstId": char_num_id,
        "count": 1,
        "classicCount": 0,
    }
    record_opening_operator_groups(dex, inst_id, character)

    local = const_json_loader.local_operator
    if char_id in local:
        player_data.extra_save.save_obj.setdefault(OWNED, {})[char_id] = {}
        if not local[char_id].building:
            return char_num_id

    player_data["building"]["chars"][inst_id] = building_operator(char_id, gain_time)
    return char_num_id


def building_operator(char_id, gain_time):
    return {
        "charId": char_id,
        "lastApAddTime": gain_time,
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


def build_opening_player_data_template(timestamp):
    template = const_json_loader[TMPL_JSON].copy()
    template["retro"]["coin"] = const_json_loader[RETRO_TABLE]["initRetroCoin"]
    from ..quest.stage import level_max_ap

    max_ap = level_max_ap(1)
    template["status"].update(
        nickName="",
        level=1,
        gachaTicket=0,
        instantFinishTicket=0,
        recruitLicense=0,
        ap=max_ap,
        maxAp=max_ap,
        buyApRemainTimes=10,
        diamondShard=500,
        gold=10000,
        lastRefreshTs=timestamp,
        lastApAddTime=timestamp,
        registerTs=timestamp,
        lastOnlineTs=timestamp,
        mainStageProgress=OPENING_STAGE_ID,
    )
    template["dungeon"]["stages"] = {
        stage_id: {
            "stageId": stage_id,
            "completeTimes": 0,
            "startTimes": 0,
            "practiceTimes": 0,
            "state": 0,
            "hasBattleReplay": 0,
            "noCostCnt": 0,
        }
        for stage_id in ("guide_01", OPENING_STAGE_ID)
    }
    template["dungeon"]["cowLevel"] = {}
    template["dungeon"]["sixStar"]["stages"] = {}
    for group in template["dungeon"]["sixStar"]["groups"].values():
        group["point"] = 0
        for reward in group["rewards"].values():
            reward["state"] = 0

    troop = template["troop"]
    troop["spOperator"] = {}
    slots = troop["squads"]["0"]["slots"]
    for idx, char_id in enumerate(OPENING_CHAR_IDS):
        char_inst_id = add_opening_operator(template, char_id, timestamp)
        slots[idx] = {"charInstId": char_inst_id, "skillIndex": 0 if idx == 0 else -1}
    avatar_id = template["status"]["avatar"]["id"]
    template["avatar"]["avatar_icon"][avatar_id] = {"ts": timestamp, "src": "initial"}

    building = template["building"]
    building["roomSlots"] = {
        slot_id: building["roomSlots"][slot_id]
        for slot_id in ("slot_34", "slot_37", "slot_38")
    }
    building["roomSlots"]["slot_34"].update(level=1, charInstIds=[-1])
    building["rooms"] = {
        "CONTROL": {"slot_34": building["rooms"]["CONTROL"]["slot_34"]},
        "ELEVATOR": {"slot_37": {}, "slot_38": {}},
    }
    building["rooms"]["CONTROL"]["slot_34"].update(apCost=0, lastUpdateTime=timestamp)
    building["status"]["labor"].update(value=32, maxValue=32, lastUpdateTime=timestamp)

    for slot in template["recruit"]["normal"]["slots"].values():
        slot["state"] = 0

    template["activity"] = {}
    # The one theme item_table marks as given (赠送); every other theme comes with its mode, event or shop.
    template["emoticon"]["unlockTheme"] = ["emoticon_building_basic"]
    template["checkIn"].update(showCount=0, longTermRecvRecord={})
    template["mainline"].update(record={}, additionalMission={}, charVoiceRecord={})
    template["mainline"]["explore"]["outer"] = {
        "isOpen": False,
        "historyPaths": [],
        "mission": {},
    }
    template["mainline"]["clue"].update(unlock=False, state={}, reward={})
    template["openServer"]["fullOpen"].update(isAvailable=False, today=False, remain=0)
    template["campaignsV2"].update(
        campaignCurrentFee=0, campaignTotalFee=0, missions={}
    )
    template["campaignsV2"]["open"].update(rotate=None, rGroup=None, tGroup=None)
    template["tower"]["outer"].update(training={}, towers={}, hasTowerPass=0)
    template["tower"]["season"]["period"]["items"] = {}
    template["collectionReward"]["team"] = {}
    template["gallery"]["firstRewards"] = 0
    template["social"]["yesterdayReward"] = {"canReceive": 1, "assistAmount": 0, "comfortAmount": 0, "first": 1}
    template["mission"]["pinnedSpecialOperator"] = None
    initialize_opening_missions(template, timestamp)
    for stage in template["trainingGround"]["stages"].values():
        stage.update(state=0, rts=-1)
    for hook in content.REGISTRY.hooks("fresh_template"):
        hook(template, timestamp)
    return template
