"""Write 刻俄柏的灰蕈迷境 (act12d6, 2020) as rows of today's topic table of Integrated Strategies.

roguelike_table still ships with the client; the milestones come from the activity table of 2020. What the old
tables do not say is copied from rogue_1, whose pages the topic uses.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path

THEME, SKIN = "act12d6", "rogue_1"
EXCEL = Path("res/excel")
RARITIES = {n: f"TIER_{n + 1}" for n in range(6)}
FOREVER = 4102415999
# Its three modes as difficulties: (mode, grade, id of 2020)
MODES = (("EASY", 0, "easy"), ("NORMAL", 0, "normal"), ("NORMAL", 1, "difficult"))
# Icons of rogue_1 which stand for the bosses that end a run
BOSS_ICONS = {"ro_b_4": "boss_csphtm", "ro_b_5": "boss_csdoll", "ro_b_6": "boss_cshost"}
# The heading 尘封遗物 among those of the archive of rogue_1, as 2020 had no groups
BOOK_GROUP = 8
# The curses of 苦难之路; CURSE keeps them out of the random pools, as in rogue_1
CURSES = tuple(f"relic_{number}" for number in range(179, 183))
# The scenes which played the funny track in 2020: 闲暇娱乐 and 补给品
FUNNY = ("scene_c1_", "scene_c2_", "scene_blackm_", "scene_treasure_")
# Icon of the reward a choice names, by its item type
CHOICE_ICONS = {"HP": "hp", "GOLD": "gold", "POPULATION": "population", "RELIC": "relic", "RECRUIT_TICKET": "recruit"}


def read(path):
    return json.loads(Path(path).read_bytes())


def item_id(old):
    return f"{THEME}_band_{old.removeprefix('relic_b')}" if old.startswith("relic_b") else f"{THEME}_{old}"


def scene_picture(name):
    return f"rl_{name.removeprefix('rl_')}"


def items(old, own_icons, skin):
    by_name = {row["name"]: row["iconId"] for row in skin["items"].values()}
    template, rows = skin["items"][f"{SKIN}_relic_a01"], {}
    for key, row in old["itemTable"]["items"].items():
        kind = "BAND" if key.startswith("relic_b") else row["type"]
        rows[item_id(key)] = {
            **template, "id": item_id(key), "name": row["name"], "description": row["description"], "usage": row["usage"],
            "obtainApproach": row["obtainApproach"], "type": kind, "rarity": row["rarity"], "sortId": row["sortId"],
            "iconId": key if key in own_icons else by_name[row["name"]], "unlockCondDesc": row["unlockCondDesc"],
            **({"subType": "CURSE"} if key in CURSES else {}),
        }
    for kind in ("gold", "hp", "population", "exp"):
        rows[f"{THEME}_{kind}"] = {**skin["items"][f"{SKIN}_{kind}"], "id": f"{THEME}_{kind}"}
    return rows


def relics(old):
    known, rows = old["itemTable"]["items"].keys() | {"exp"}, {}
    for key, row in old["itemTable"]["relics"].items():
        buffs = deepcopy(row["buffs"])
        for buff in buffs:
            for field in buff["blackboard"]:
                text = field.setdefault("valueStr", None)
                field.setdefault("value", 0.0)
                if text in known and field["key"] in ("id", "from", "to"):
                    field["valueStr"] = item_id(text)
                # The client reads who a buff is for from `selector.*` keys alone (RelicTargetSelector).
                if buff["key"] != "recruit_cost" and field["key"] in ("profession", "buildable"):
                    field["key"] = f"selector.{field['key']}"
                elif buff["key"] == "enemy_attribute_mul" and (field["key"], text) == ("key", "boss"):
                    field["key"] = "selector.boss_option"
        rows[item_id(key)] = {"id": item_id(key), "buffs": buffs}
    return rows


def tickets(old, table):
    rows = {}
    for key, row in old["itemTable"][table].items():
        kinds, rarities = row["professionList"], [RARITIES[n] for n in row["rarityList"]]
        rows[item_id(key)] = {
            **row, "id": item_id(key), "rarityList": rarities, "rarity": rarities[0] if len(rarities) == 1 else row["rarity"],
            **({"extraFreeRarity": [RARITIES[n] for n in row["extraFreeRarity"]]} if "extraFreeRarity" in row else {}),
            "profession": kinds[0] if len(kinds) == 1 else row["profession"],
        }
        if len(rarities) == len(RARITIES):
            rows[item_id(key)]["rarity"] = "ALL"
    return rows


def stages(old, skin):
    template = skin["stages"]["ro1_n_1_1"]
    plain = {"capsulePool": None, "capsuleProb": 0.0, "vutresProb": [], "redCapsulePool": None, "redCapsuleProb": 0.0}
    return {key: {**template, **row, **plain, "specialNodeId": BOSS_ICONS.get(key)} for key, row in old["stages"].items()}


def zones(old, skin):
    rows = {}
    for key, row in old["zones"].items():
        look = {**skin["zones"][key], "clockPerformance": None}
        texts = {name: row[name] for name in ("id", "name", "description", "endingDescription", "backgroundId")}
        rows[key] = {**look, **texts, "isHiddenZone": key == "zone_6"}
    return rows


def choices(old, skin):
    template, rows = skin["choices"]["choice_ent4_7"], {}
    known = old["itemTable"]["items"]
    for key, row in old["choices"].items():
        rewards = [entry["id"] for entry in (row["param"] or {}).get("rewards", ()) if entry.get("id") in known]
        kind = known[rewards[0]]["type"] if rewards else None
        icon = row["icon"] or CHOICE_ICONS.get(kind) or ("leave" if row["type"] in ("NEXT", "LEAVE") else "unknown")
        rows[key] = {
            **template, **{name: row[name] for name in ("id", "title", "description", "type", "nextSceneId", "icon")},
            "displayData": {
                **template["displayData"], "funcIconId": icon,
                "itemId": item_id(rewards[0]) if len(rewards) == 1 else None,
            },
        }
        # The start cards show `icon`; a reward without an item picture takes its sign of 2020.
        if key.startswith("choice_startbuff_") and kind != "RELIC":
            rows[key]["icon"] = icon
    return rows


def out_buffs(old, activity):
    """Each 2020 level is a node whose effect adds only the increase over its predecessor."""
    displays = {
        "outbuff_gold": "display_gold", "outbuff_hp": "display_hp", "outbuff_atk": "display_bat_attack",
        "outbuff_def": "display_bat_def", "outbuff_maxhp": "display_bat_max_hp",
    }
    nodes = {}
    for key, data in old["outBuffs"].items():
        previous, parent = 0, []
        for level, row in data["buffs"].items():
            if not row["level"]:
                continue
            cost = activity["outBuffInfos"][key]["buffUnlockInfos"][level]["cost"]
            value = row["blackboard"][-1]["value"]
            total = round(value if row["key"] == "immediate_reward" else value * 100)
            node = f"{key}_{level}"
            nodes[node] = {
                "buffName": row["name"], "nodeType": "NORMAL", "frontNodeId": parent, "tokenCost": cost,
                "buffDisplayInfo": [{"displayType": displays[key], "displayNum": total - previous}],
            }
            previous, parent = total, [node]
    return nodes


def preparation_choices(old, nodes, template):
    """Use the existing opening cards for the two settings that have no page of their own."""
    cards = {
        "start": ("出发", "按已解锁的分队和收藏品开始", "population"),
        "start_all": ("全开出发", "所有分队和收藏品开放，不改变解锁记录", "population"),
        "open": ("开启全开模式", "开放全部分队和收藏品，保存至本账号", "relic"),
        "close": ("关闭全开模式", "恢复按解锁进度探索，保存至本账号", "relic"),
        "edge": ("边缘系统", "用好看的蘑菇永久强化本账号，含本次冒险", "gold"),
        "supply": ("远行准备", "提升初始源石锭或目标生命", "gold"),
        "combat": ("战斗强化", "提升我方攻击力、防御力或生命值", "relic"),
        "survival": ("生存强化", "提升我方防御力或生命值", "hp"),
        "back_main": ("返回", "回到出发准备", "population"),
        "back_edge": ("返回", "回到边缘系统", "population"),
        "back_combat": ("返回", "回到战斗强化", "population"),
    }
    for key, node in nodes.items():
        group, level = key.rsplit("_", 1)
        buff = old["outBuffs"][group]["buffs"][level]
        icon = {"outbuff_gold": "gold", "outbuff_hp": "hp"}.get(group, "relic")
        cards[key] = (
            f"{buff['name']} Lv.{level}", f"消耗{node['tokenCost']}个好看的蘑菇，{buff['usage']}", icon,
        )
    return {
        f"choice_{key}": {
            **template, "id": f"choice_{key}", "title": title, "description": text, "icon": icon, "sortId": order,
            "displayData": {**template["displayData"], "funcIconId": icon, "itemId": None},
        }
        for order, (key, (title, text, icon)) in enumerate(cards.items())
    }


def scenes(old, skin):
    template = next(iter(skin["choiceScenes"].values()))
    return {
        key: {**template, **row, "background": scene_picture(row["background"]), "useHiddenMusic": key.startswith(FUNNY)}
        for key, row in old["choiceScenes"].items()
    }


def endings(old, skin):
    rows, last = {}, list(skin["endings"].values())
    for (key, row), look in zip(old["endings"].items(), last):
        rows[key] = {**look, "id": key, "name": row["name"], "desc": row["description"], "priority": row["priority"],
                     "changeEndingDesc": None, "bossIconId": None}
    return rows


def difficulties(old, skin):
    rows = []
    for mode, grade, key in MODES:
        row = old["modes"][key]
        look = next(item for item in skin["difficulties"] if item["modeDifficulty"] == mode)
        rows.append({
            **look, "modeDifficulty": mode, "grade": grade, "name": row["name"], "subName": row["difficultyDesc"],
            "enrollId": None, "haveInitialRelicIcon": False, "scoreFactor": row["scoreFactor"],
            "canUnlockItem": bool(row["canUnlockItem"]), "doMonthTask": False, "ruleDesc": row["ruleDesc"],
            "sortId": row["sortId"], "equivalentGrade": grade, "bossValue": 0, "addDesc": None,
            "bpValue": round((row["scoreFactor"] - 1) * 100),
            # The page of rogue_1 letters its tags in white, so the white of 2020 gives way to the green of its easy mode.
            "color": look["color"] if row["color"] == "#FFFFFF" else row["color"],
        })
    return rows


def start_rows(skin, bands):
    """The starting values of rogue_1: neither the tables nor PRTS name those of 2020."""
    rows = []
    for mode, grade, _ in MODES:
        look = next(row for row in skin["init"] if row["modeId"] == mode and not row["predefinedId"])
        rows.append({**look, "modeGrade": grade, "initialBandRelic": bands, "initialRecruitGroup": ["recruit_group_random"]})
    return rows


def milestones(activity, skin):
    rows, template = [], skin["milestones"][0]
    for number, row in enumerate(activity["milestone"]):
        item, following = row["item"], activity["milestone"][min(number + 1, len(activity["milestone"]) - 1)]
        rows.append({
            **template, "id": row["mileStoneId"], "level": row["orderId"], "tokenNum": row["tokenNum"],
            "nextTokenNum": following["tokenNum"], "itemID": item["id"], "itemType": item["type"], "itemCount": item["count"],
            "isGoodPrize": item["type"] == "CHAR_SKIN",
        })
    return rows


def grand_prize(activity, skins, skin):
    """The skin among the milestones as the big picture of their page, as in 2020."""
    row = next(row for row in activity["milestone"] if row["item"]["type"] == "CHAR_SKIN")
    look = skins["charSkins"][row["item"]["id"]]["displaySkin"]
    return {
        **skin["grandPrizes"][0], "grandPrizeDisplayId": f"{THEME}_grand_1", "displayUnlockYear": 2020, "displayUnlockMonth": 8,
        "acquireTitle": "可获取宴的时装", "purchaseTitle": "宴的时装", "displayName": look["skinName"],
        "displayDiscription": look["content"], "bpLevelId": row["mileStoneId"], "itemBundle": row["item"],
        "detailAnnounceTime": "2020/8/25 16:00:00", "picIdAftrerUnlock": None,
    }


def empty(value):
    return type(value)() if isinstance(value, (dict, list)) else value


def detail(old, skin, activity, own_icons, skins, nodes):
    constants, item_rows = old["constTable"], items(old, own_icons, skin)
    bands = [key for key, row in item_rows.items() if row["type"] == "BAND"]
    level_rows = {key: {**row, "maxHpUp": 0} for key, row in constants["playerLevelTable"].items()}
    dialogs = deepcopy(skin["shopDialogData"])
    for kind, texts in (("NONE", "shopDialogs"), ("RECRUIT_TICKET", "shopTicketDialogs"), ("RELIC", "shopRelicDialogs")):
        dialogs["types"]["BUY_SELECT"]["groups"][kind]["content"] = constants[texts]
    game = {
        **skin["gameConst"], "initSceneName": old["zones"]["zone_1"]["name"], "mimicEnemyIds": constants["mimicEnemyIds"],
        "bossIds": constants["bossIds"], "portalZones": [], "fusionName": None, "fusionNotifyToast": None,
        **{f"{name}ItemId": f"{THEME}_{key}" for name, key in (
            ("hp", "hp"), ("gold", "gold"), ("population", "population"), ("squadCapacity", "squad_capacity"), ("exp", "exp"),
        )},
    }
    page = {
        **skin["detailConst"], "playerLevelTable": level_rows, "predefinedLevelTable": {}, "bpSystemName": "蜜饼城堡",
        "outerBuffTokenSum": sum(node["tokenCost"] for node in nodes.values()),
        "autoSetKV": "", "battlePassUpdateName": "奖励更新",
        "tokenBpId": f"{THEME}_token_pancake", "tokenOuterBuffId": f"{THEME}_token_mushroom",
    }
    last_token = activity["milestone"][-1]["tokenNum"]
    relic_rows = relics(old)
    book = {
        key: {"relicId": key, "relicSortId": row["sortId"], "relicGroupId": BOOK_GROUP, "orderId": f"{row['sortId']:03}",
              "isSpRelic": False, "enrollId": None}
        for key, row in item_rows.items() if row["type"] == "RELIC"
    }
    groups = {"recruit_group_random": {
        **skin["recruitGrps"]["recruit_group_random"], "desc": "两张随机的招募券和一张随机的高级招募券", "unlockDesc": None,
    }}
    result = {key: empty(value) for key, value in skin.items()}
    options = choices(old, skin)
    options.update(preparation_choices(old, nodes, options["choice_startbuff_3"]))
    tips = [
        "每获得10个美味的蜜饼，就能得到1个好看的蘑菇。在开局的边缘系统中可以使用它们。",
        "欢乐云游中无法解锁新的分队和收藏品。",
        "每次冒险结束后，灰蕈迷雾需要一分钟才能消散。",
        "在补给品节点可以选择一件收藏品。不同的收藏品能发挥不同的效果。",
    ]
    result.update(
        updates=[{**skin["updates"][-1], "updateId": f"{THEME}_update_1", "topicUpdateTime": 1598328000, "topicEndTime": FOREVER}],
        milestones=milestones(activity, skin), grandPrizes=[grand_prize(activity, skins, skin)],
        milestoneUpdates=[{
            **skin["milestoneUpdates"][-1], "updateTime": 1598328000, "maxBpLevel": len(activity["milestone"]),
            "maxBpCount": last_token, "maxDisplayBpCount": last_token,
        }],
        difficulties=difficulties(old, skin), init=start_rows(skin, bands), detailConst=page, stages=stages(old, skin),
        zones=zones(old, skin), recruitTickets=tickets(old, "recruitTickets"), upgradeTickets=tickets(old, "upgradeTickets"),
        relics=relic_rows, recruitGrps=groups, choices=options, choiceScenes=scenes(old, skin), items=item_rows,
        relicParams={key: {"id": key, "checkCharBoxTypes": [], "checkCharBoxParams": []} for key in book},
        nodeTypeData={**skin["nodeTypeData"], **{
            key: {**row, "subName": None} for key, row in constants["eventTypeTable"].items()
        }},
        gameConst=game, shopDialogData=dialogs, endings=endings(old, skin), styleConfig=skin["styleConfig"],
        battleSummeryDescriptions={key: {"randomDescriptionList": tips} for key in skin["battleSummeryDescriptions"]},
        battleLoadingTips=[{**skin["battleLoadingTips"][0], "tip": text} for text in tips],
        archiveComp={
            key: None if value is None else {inner: book if key == "relic" else {} for inner in value}
            for key, value in skin["archiveComp"].items()
        },
        archiveUnlockCond={key: {} for key in skin["archiveUnlockCond"]}, activity={"basicDatas": {}, "activityTable": skin["activity"]["activityTable"]},
    )
    return result


def topic(old, skin):
    return {
        **skin, "id": THEME, "name": "刻俄柏的灰蕈迷境", "startTime": 1598328000, "disappearTimeOnMainScreen": 1600113599,
        "sort": 0, "showMedalId": f"medal_{THEME}", "lineText": old["zones"]["zone_1"]["description"], "homeEntryDisplayData": [
            {"topicId": THEME, "displayId": f"{SKIN}_entry_display_1", "startTs": 1598328000, "endTs": 1600113599},
        ],
        "config": {**skin["config"], "monthChatTrigType": "NONE"},
    }


def build(activity, own_icons, excel=EXCEL):
    old, table, skins = (read(excel / f"{name}.json") for name in ("roguelike_table", "roguelike_topic_table", "skin_table"))
    nodes = out_buffs(old, activity)
    return {
        "topics": {THEME: topic(old, table["topics"][SKIN])},
        "details": {THEME: detail(old, table["details"][SKIN], activity, own_icons, skins, nodes)},
        "modules": {THEME: table["modules"][SKIN]},
        # Read by the server alone: the client looks for those of rogue_1 whatever the topic is.
        "customizeData": {THEME: {
            "developments": nodes, "developmentTokens": {}, "difficulties": [],
            "endingText": table["customizeData"][SKIN]["endingText"],
        }},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", type=Path, required=True, help="activity.ROGUELIKE.act12d6 of an activity table of 2020")
    parser.add_argument("--icons", type=Path, required=True, help="JSON list of the item pictures in the stored package")
    parser.add_argument("--out", type=Path, default=Path(f"data/retained_topics/{THEME}_topic.json"))
    args = parser.parse_args()
    rows = build(read(args.activity), set(read(args.icons)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out}: " + ", ".join(f"{len(value)} {key}" for key, value in rows["details"][THEME].items() if value and hasattr(value, "__len__")))


if __name__ == "__main__":
    main()
