import logging

from ..const.filepath import DISPLAY_META_TABLE
from ..admin.mail import (
    COSMETIC_CATALOGS,
    MAIL_LIFETIME_DAYS,
    SYSTEM_MAIL_DELIVERED_KEY,
    SYSTEM_MAIL_KEY,
    next_opening_mail_id,
    normalize_attachments,
)
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..mission.missions import DAY_SECONDS
from ..user.guide import OPEN_SERVER_TABLE


logger = logging.getLogger(__name__)

# Fixed mail ids stay below FIRST_ADMIN_MAIL_ID and outlive the mail itself.
SYSTEM_MAIL_RULES = "data/opening_system_mail.json"
KIND_BY_TYPE = {item_type: kind for kind, (item_type, _) in COSMETIC_CATALOGS.items()}
_reported_rules = set()


def build_system_mail(rule, timestamp):
    if "archive_id" in rule:
        row = const_json_loader[DISPLAY_META_TABLE]["mailArchiveData"]["mailArchiveInfoDict"][rule["archive_id"]]
        sender = row["senderId"]
        rewards = []
        for _, reward in row["rewardList"]:
            if reward["type"] not in KIND_BY_TYPE:
                raise ValueError(f"unsupported reward type {reward['type']}")
            rewards.append({"kind": KIND_BY_TYPE[reward["type"]], "id": reward["id"], "count": reward["count"]})
    else:
        row = rule
        sender = "penguin_logistics"
        count = const_json_loader[OPEN_SERVER_TABLE]["constant"][rule["count_field"]] if "count_field" in rule else 1
        rewards = [{"kind": "item", "id": rule["item_id"], "count": count}]
    return {
        "id": rule["mail_id"],
        "subject": row["title"],
        "content": row["content"],
        "createdAt": timestamp,
        "expireAt": timestamp + MAIL_LIFETIME_DAYS * DAY_SECONDS,
        "receiveAt": -1,
        "attachments": normalize_attachments(rewards),
        "from": sender,
        "collectionId": rule["archive_id"] if "archive_id" in rule else None,
    }


def append_opening_notice_mail(player_data, subject, content, timestamp, attachments=(), sender="char_002_amiya"):
    extra = player_data.extra_save.save_obj
    extra.setdefault(SYSTEM_MAIL_KEY, []).append({
        "id": next_opening_mail_id(extra),
        "subject": subject,
        "content": content,
        "createdAt": timestamp,
        "expireAt": timestamp + MAIL_LIFETIME_DAYS * DAY_SECONDS,
        "receiveAt": -1,
        "attachments": normalize_attachments(list(attachments)) if attachments else [],
        "from": sender,
    })
    player_data["pushFlags"]["hasGifts"] = 1


def deliver_opening_system_mail(player_data):
    if not player_data.is_opening:
        return
    extra = player_data.extra_save.save_obj
    mailbox = extra.setdefault(SYSTEM_MAIL_KEY, [])
    # The record outlives the mail, which expiry removes.
    delivered = extra.setdefault(SYSTEM_MAIL_DELIVERED_KEY, [])
    stored = {mail["id"] for mail in mailbox}
    for _, rule in const_json_loader[SYSTEM_MAIL_RULES]:
        if rule["mail_id"] in delivered:
            continue
        if rule["mail_id"] not in stored:
            try:
                mailbox.append(build_system_mail(rule, int(faketime())))
            except (KeyError, ValueError) as error:
                if rule["mail_id"] not in _reported_rules:
                    _reported_rules.add(rule["mail_id"])
                    logger.warning("Could not deliver system mail %s: %r", rule["mail_id"], error)
                continue
        delivered.append(rule["mail_id"])
