from typing import Literal, get_args


ItemAuditCategory = Literal[
    "battle", "growth", "gacha", "building", "shop", "mission", "mail", "grant", "login", "activity", "rollback", "other",
]
CATEGORIES = get_args(ItemAuditCategory)
EXACT = {
    "/gacha/advancedGacha": ("gacha", "寻访", "单次"),
    "/gacha/tenAdvancedGacha": ("gacha", "寻访", "十连"),
    "/gacha/normalGacha": ("gacha", "公开招募", None),
    "/gacha/boostNormalGacha": ("gacha", "公开招募", "加急"),
    "/gacha/finishNormalGacha": ("gacha", "公开招募", "聘用"),
    "/gacha/cancelNormalGacha": ("gacha", "公开招募", "取消"),
    "/user/exchangeDiamondShard": ("shop", "源石兑换", "采购中心"),
    "/user/buyAp": ("shop", "购买理智", None),
    "/user/useItem": ("growth", "使用道具", None),
    "/user/useItems": ("growth", "使用道具", None),
    "/user/useRenameCard": ("growth", "改名", None),
    "/user/checkIn": ("login", "签到", None),
    "/user/recvLongTermCheckInReward": ("login", "签到", None),
    "/charBuild/upgradeChar": ("growth", "干员升级", None),
    "/charBuild/upgradeCharLevelMaxUseItem": ("growth", "干员升级", None),
    "/charBuild/evolveChar": ("growth", "干员晋升", None),
    "/charBuild/evolveCharUseItem": ("growth", "干员晋升", None),
    "/charBuild/upgradeSkill": ("growth", "技能升级", None),
    "/charBuild/upgradeSpecializedSkillUseItem": ("growth", "技能专精", None),
    "/charBuild/boostPotential": ("growth", "潜能提升", None),
    "/charBuild/upgradeEquipment": ("growth", "模组升级", None),
    "/charBuild/unlockEquipment": ("growth", "模组解锁", None),
    "/account/syncData": ("login", "登录同步", None),
    "/account/syncStatus": ("login", "状态同步", None),
    "/mail/receiveMail": ("mail", "邮件领取", None),
    "/mail/receiveAllMail": ("mail", "邮件领取", "全部领取"),
    "/shop/buyFurniGroup": ("shop", "商店兑换", "家具商店"),
    "/shop/buyGPGoodWithTicket": ("shop", "商店兑换", "寻访数据契约"),
    "/templateShop/buyGood": ("shop", "商店兑换", "活动商店"),
    "/storyreview/unlockStoryByCoin": ("activity", "活动", "解锁剧情"),
}
SHOP_AREAS = {
    "Low": "资质凭证商店", "High": "高级凭证商店", "Extra": "特别采购", "Rep": "声望商店", "Social": "信用商店",
    "Furni": "家具商店", "Skin": "时装商店", "GachaSkin": "时装商店", "Classic": "中坚商店",
    "GP": "寻访数据契约", "EPGS": "活动商店", "LMTGS": "限定商店",
}
PREFIXES = (
    ("/charBuild/", ("growth", "养成", None)),
    ("/mission/", ("mission", "任务奖励", None)),
    ("/pay/", ("shop", "充值", None)),
    ("/building/", ("building", "基建", None)),
    ("/activity/", ("activity", "活动", None)),
    ("/retro/", ("activity", "活动", None)),
    ("/crisisV2/", ("activity", "活动", None)),
    ("/storyreview/", ("activity", "活动", None)),
    ("/gacha/", ("gacha", "寻访", None)),
)


def origin(record):
    if record["kind"] == "rollback":
        return {"category": "rollback", "label": "回滚", "detail": f"撤销 #{record['reverts']}"}
    route = record["endpoint"]
    if route in ("/mail/receiveMail", "/mail/receiveAllMail") and record["adminMails"] > 0:
        return {"category": "grant", "label": "后台发放", "detail": f"后台邮件 {record['adminMails']} 封"}
    if route in EXACT:
        category, label, detail = EXACT[route]
    elif route.startswith("/shop/buy") and route.endswith("Good") and route[len("/shop/buy"):-len("Good")] in SHOP_AREAS:
        category, label, detail = "shop", "商店兑换", SHOP_AREAS[route[len("/shop/buy"):-len("Good")]]
    elif route.endswith("attleFinish"):
        category, label, detail = "battle", "作战结算", None
    else:
        category, label, detail = next(
            (row for prefix, row in PREFIXES if route.startswith(prefix)), ("other", route, None),
        )
    return {"category": category, "label": label, "detail": detail}
