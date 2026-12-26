from copy import deepcopy

from ..modes.sandbox_perm import TOPICS
from .mail import ADMIN_MAIL_KEY, ADMIN_MAIL_LAST_ID_KEY, SYSTEM_MAIL_DELIVERED_KEY, SYSTEM_MAIL_KEY
from .players import existing_player_path, load_existing_player
from ..util.const_json_loader import ConstJson
from ..util.extra_save import BasicExtraSave
from ..gacha.draw_history import DRAW_HISTORY_KEY
from ..shop.monthly_subscription import MONTHLY_CARD_CLAIM_DAY
from ..user.checkin import DAILY_CHECKIN_DAY, DAILY_CHECKIN_MONTH
from ..shop.cash import ORDERS_KEY
from ..util.profile_store import backup_opening_profile, get_opening_profile_lock, write_opening_profile
from ..shop.gp import BUNDLE_MONTH
from ..util.player_data import (
    DeltaJson,
    OverlayJson,
    player_data_template,
    recursive_collapse_deleted_dict,
)


PERSONAL_STATUS = (
    "uid",
    "nickName",
    "nickNumber",
    "registerTs",
    "lastOnlineTs",
    "serverName",
    "resume",
    "avatarId",
    "avatar",
    "birthday",
    "globalVoiceLan",
    "secretary",
    "secretarySkinId",
    "secretarySkinSp",
    "androidDiamond",
    "iosDiamond",
    "monthlySubscriptionStartTime",
    "monthlySubscriptionEndTime",
    "tipMonthlyCardExpireTs",
)
RESOURCE_STATUS = (
    "ap",
    "gold",
    "diamondShard",
    "socialPoint",
    "hggShard",
    "lggShard",
    "classicShard",
    "gachaTicket",
    "classicGachaTicket",
    "tenGachaTicket",
    "classicTenGachaTicket",
    "recruitLicense",
    "instantFinishTicket",
    "practiceTicket",
)


def preserve_counts(target, previous):
    for key, count in previous.items():
        default_count = target.get(key)
        if type(default_count) is int and type(count) is int:
            count = max(default_count, count)
        target[key] = count


def graduated_template(profile):
    previous = ConstJson(profile["template"])
    for layer in ("delta", "pending_delta"):
        delta = profile[layer]
        deleted = deepcopy(delta["deleted"])
        # Older pending saves may have empty deletion paths for newly added entries.
        recursive_collapse_deleted_dict(deleted)
        previous = OverlayJson(previous, DeltaJson(delta["modified"], deleted))
    old_status = previous["status"].copy()
    template = player_data_template.copy()
    status = template["status"]
    for field in PERSONAL_STATUS:
        if field in old_status:
            status[field] = old_status[field]
    for field in RESOURCE_STATUS:
        if field in old_status:
            status[field] = max(status[field], old_status[field])
    if "setting" in previous:
        template["setting"] = previous["setting"].copy()
    preserve_counts(template["inventory"], previous["inventory"].copy())
    if "GP" in previous["shop"]:
        template["shop"]["GP"] = previous["shop"]["GP"].copy()
    checkin = previous["checkIn"].copy()
    for key in ("checkInGroupId", "checkInHistory", "checkInRewardIndex", "canCheckIn", "showCount"):
        if key in checkin:
            template["checkIn"][key] = checkin[key]
    package = checkin.get("newbiePackage", {})
    if package.get("open") is True:
        template["checkIn"]["newbiePackage"] = package
    # A live batch retains its expiration and slot IDs rather than gaining a duplicate.
    template["consumable"].update(previous["consumable"].copy())
    old_skin = previous["skin"].copy()
    skin = template["skin"]
    preserve_counts(skin["characterSkins"], old_skin["characterSkins"])
    for field in ("skinTs", "skinSp"):
        skin[field].update(old_skin[field])
    furniture = template["building"]["furniture"]
    for item_id, item in previous["building"]["furniture"].copy().items():
        stock = furniture.setdefault(item_id, {"count": 0, "inUse": 0})
        stock["count"] = max(stock["count"], item["count"])
    return template


def graduated_extra(previous):
    extra = BasicExtraSave.get_default_save_obj()
    for key in (
        *extra, ADMIN_MAIL_KEY, ADMIN_MAIL_LAST_ID_KEY, SYSTEM_MAIL_KEY, SYSTEM_MAIL_DELIVERED_KEY, ORDERS_KEY,
        BUNDLE_MONTH, MONTHLY_CARD_CLAIM_DAY, DAILY_CHECKIN_DAY, DAILY_CHECKIN_MONTH, DRAW_HISTORY_KEY, "last_message_ts",
    ):
        if key in previous:
            extra[key] = previous[key]
    for hook in TOPICS.hooks("graduated"):
        hook(extra)
    return extra


async def graduate_player(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        template = graduated_template(profile)
        extra = graduated_extra(profile["extra"])
        backup = backup_opening_profile(path, "graduation")

        profile["template"] = template
        profile["delta"] = {"modified": {}, "deleted": {}}
        profile["pending_delta"] = {"modified": {}, "deleted": {}}
        profile["extra"] = extra
        write_opening_profile(path, profile)
    return {"id": player_id, "backup": backup.as_posix()}
