from collections import Counter
from itertools import islice
from typing import Literal, get_args

from ..const.filepath import (
    BUILDING_DATA,
    CHARACTER_TABLE,
    GACHA_TABLE,
    MAIL_JSON,
    SKIN_TABLE,
)
from .players import existing_player_path, load_existing_player
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import get_char_num_id
from ..quest.drops import STATUS_REWARD_FIELDS, grant_battle_item
from ..shop.gp_tickets import GIFT_PACKAGE_TICKETS
from ..depot.item_use import (
    MATERIAL_VOUCHER_CATALOG,
    NEWCOMER_VOUCHER_DATA,
    VOUCHER_CATALOG,
    is_fixed_material_voucher,
    is_weighted_material_voucher,
)
from ..mission.missions import (
    CONSUMABLE_REWARDS,
    DAY_SECONDS,
    ITEM_TABLE,
    OPENING_RENAME_CARD_IDS,
    STATUS_REWARDS,
    grant_mission_consumable,
    grant_mission_reward,
    rename_card_expiration,
)
from ..user.profile_cosmetics import (
    COSMETIC_TYPES,
    CosmeticGrantResult,
    grant_opening_cosmetic,
    cosmetic_catalog,
)
from ..quest.stage import refresh_opening_ap, refresh_player_opening_ap
from ..util.profile_store import (
    get_opening_profile_lock,
    write_opening_profile,
)
from ..shop.gp import grant_furniture_reward
from ..user.operator_reward import award_opening_operator, get_gacha_bonus_item
from ..user.skin_reward import grant_opening_skin


ADMIN_MAIL_KEY = "admin_mail"
ADMIN_MAIL_LAST_ID_KEY = "admin_mail_last_id"
SYSTEM_MAIL_KEY = "opening_system_mail"
SYSTEM_MAIL_DELIVERED_KEY = "opening_system_mail_delivered"
MAIL_LIFETIME_DAYS = 30
MAX_MAIL_LIFETIME_DAYS = 3650
FIRST_ADMIN_MAIL_ID = 1_000_000
# The client decodes both mailbox and claim quantities as signed 32-bit integers.
MAX_ATTACHMENT_COUNT = 2**31 - 1
MAX_OPERATOR_COUNT = 6
CLAIM_BLOCKED = object()
MAIL_STATUS_FIELDS = STATUS_REWARDS | STATUS_REWARD_FIELDS | {
    "AP_GAMEPLAY": "ap",
    "TKT_TRY": "practiceTicket",
}
# The client counts gacha tickets from `consumable`, not `inventory`.
GACHA_TICKET_TYPES = frozenset({
    "EXCLUSIVE_TKT_GACHA",
    "EXCLUSIVE_TKT_GACHA_10",
    "LIMITED_TKT_GACHA_10",
    "LINKAGE_TKT_GACHA",
    "LINKAGE_TKT_GACHA_10",
})
GACHA_TICKET_TABLES = ("limitTenGachaItem", "linkageGachaItem", "normalGachaItem")
MAIL_CONSUMABLE_TYPES = CONSUMABLE_REWARDS | GACHA_TICKET_TYPES | {"VOUCHER_CGACHA"}
AttachmentKind = Literal["item", "operator", "skin", "avatar", "background", "theme", "namecard"]
CATALOG_KINDS = frozenset(get_args(AttachmentKind))
COSMETIC_CATALOGS = {
    "avatar": ("PLAYER_AVATAR", "avatarItemName"),
    "background": ("HOME_BACKGROUND", "bgName"),
    "theme": ("HOME_THEME", "tmName"),
    "namecard": ("NAME_CARD_SKIN", "name"),
}
ITEM_REWARD_TYPES = STATUS_REWARD_FIELDS.keys() | GACHA_TICKET_TYPES | {
    "AP_GAMEPLAY",
    "AP_SUPPLY",
    "CARD_EXP",
    "DIAMOND",
    "EPGS_COIN",
    "EXTERMINATION_AGENT",
    "MATERIAL",
    "REP_COIN",
    "RETRO_COIN",
    "SOCIAL_PT",
    "TKT_TRY",
    "VOUCHER_ELITE_II_4",
    "VOUCHER_ELITE_II_5",
    "VOUCHER_ELITE_II_6",
    "VOUCHER_LEVELMAX_4",
    "VOUCHER_LEVELMAX_5",
    "VOUCHER_LEVELMAX_6",
    "VOUCHER_SKILL_SPECIALLEVELMAX_4",
    "VOUCHER_SKILL_SPECIALLEVELMAX_5",
    "VOUCHER_SKILL_SPECIALLEVELMAX_6",
}


def is_playable_operator(char_id, character):
    return (
        char_id.startswith("char_")
        and character["profession"] not in ("TOKEN", "TRAP")
        and not character["isNotObtainable"]
    )


def mail_item_ids_by_type(item_table):
    depot_vouchers = const_json_loader[VOUCHER_CATALOG]
    material_choices = {
        item_id for item_id, voucher in depot_vouchers
        if voucher["voucherType"] == "MATERIAL_VOUCHER"
    }
    timestamp = int(faketime())
    return {
        "GIFTPACKAGE_TKT": GIFT_PACKAGE_TICKETS.values(),
        "MATERIAL_ISSUE_VOUCHER": material_choices,
        "OPTIONAL_VOUCHER_PICK": material_choices,
        "RENAMING_CARD": OPENING_RENAME_CARD_IDS,
        "UNI_COLLECTION": item_table["uniCollectionInfo"],
        "VOUCHER_CGACHA": const_json_loader[NEWCOMER_VOUCHER_DATA]["sixStarGroups"],
        "VOUCHER_FULL_POTENTIAL": {
            voucher["itemId"] for _, voucher in item_table["fullPotentialCharacters"]
            if 0 < voucher["ts"] <= timestamp
        },
        "VOUCHER_MGACHA": {
            item_id for item_id, voucher in const_json_loader[MATERIAL_VOUCHER_CATALOG]
            if ("redeemOnly" not in voucher or not voucher["redeemOnly"])
            and (is_fixed_material_voucher(voucher) or is_weighted_material_voucher(voucher.copy()))
        },
        "VOUCHER_PICK": {
            item_id for item_id, voucher in depot_vouchers
            if voucher["voucherType"] == "CHAR_VOUCHER" and voucher["itemType"] == "CHAR"
        },
    }


def catalog_entries(kind):
    if kind == "item":
        item_table = const_json_loader[ITEM_TABLE]
        item_ids_by_type = mail_item_ids_by_type(item_table)
        for item_id, item in item_table["items"]:
            item_type = item["itemType"]
            if item_type in ITEM_REWARD_TYPES or item_id in item_ids_by_type.get(item_type, ()):
                yield {"id": item_id, "name": item["name"], "type": item_type}
        building = const_json_loader[BUILDING_DATA]
        for item_id, item in building["customData"]["furnitures"]:
            yield {"id": item_id, "name": item["name"], "type": "FURN"}
    elif kind == "operator":
        for char_id, char in const_json_loader[CHARACTER_TABLE]:
            if is_playable_operator(char_id, char):
                yield {
                    "id": char_id,
                    "name": char["name"],
                    "type": "CHAR",
                    "rarity": int(char["rarity"][-1]),
                }
    elif kind == "skin":
        characters = const_json_loader[CHARACTER_TABLE]
        for skin_id, skin in const_json_loader[SKIN_TABLE]["charSkins"]:
            char_id = skin["charId"]
            name = skin["displaySkin"]["skinName"]
            if (
                "@" in skin_id
                and name
                and char_id in characters
                and is_playable_operator(char_id, characters[char_id])
            ):
                yield {"id": skin_id, "name": name, "type": "CHAR_SKIN"}
    elif kind in COSMETIC_CATALOGS:
        item_type, name_field = COSMETIC_CATALOGS[kind]
        for item_id, item in cosmetic_catalog(item_type).items():
            if item_type == "PLAYER_AVATAR" and item["avatarType"] == "ASSISTANT":
                continue
            yield {"id": item_id, "name": item[name_field], "type": item_type}


def search_catalog(kind, query, *, min_rarity=0):
    if not isinstance(kind, str) or kind not in CATALOG_KINDS:
        raise ValueError("无效的附件类别")
    query = query.strip().casefold()
    matches = (
        {key: value for key, value in entry.items() if key != "type"}
        for entry in catalog_entries(kind)
        if (kind != "operator" or entry["rarity"] >= min_rarity)
        and (query in entry["id"].casefold() or query in entry["name"].casefold())
    )
    return list(islice(matches, 30))


def attachment_count_limit(kind):
    return MAX_OPERATOR_COUNT if kind == "operator" else MAX_ATTACHMENT_COUNT


def has_invalid_attachment_count(mail):
    return any(
        type(item["count"]) is not int or not 1 <= item["count"] <= attachment_count_limit(item["kind"])
        for item in mail["attachments"]
    )


def normalize_attachments(attachments):
    if not isinstance(attachments, list) or not attachments:
        raise ValueError("至少选择一项邮件附件")
    catalog = {}
    seen = set()
    result = []
    for attachment in attachments:
        if not isinstance(attachment, dict):
            raise ValueError("无效的邮件附件")
        kind, item_id, count = (
            attachment.get("kind"),
            attachment.get("id"),
            attachment.get("count"),
        )
        if not isinstance(kind, str) or kind not in CATALOG_KINDS:
            raise ValueError("无效的附件类别")
        if not isinstance(item_id, str):
            raise ValueError("附件必须包含有效物品")
        limit = attachment_count_limit(kind)
        if type(count) is not int or not 1 <= count <= limit:
            raise ValueError(f"单项附件数量必须为 1 至 {limit} 的整数")
        if kind == "skin" and count != 1:
            raise ValueError("单项时装附件的数量必须为一")
        if kind in COSMETIC_CATALOGS and count != 1:
            raise ValueError("单项装扮附件的数量必须为一")
        if (kind, item_id) in seen:
            raise ValueError("同一附件不能重复添加")
        if kind not in catalog:
            catalog[kind] = {entry["id"]: entry["type"] for entry in catalog_entries(kind)}
        if item_id not in catalog[kind]:
            raise ValueError(f"不支持发放此附件：{item_id}")
        item_type = catalog[kind][item_id]
        if item_type == "UNI_COLLECTION" and count != 1:
            raise ValueError("单项家具收藏包附件的数量必须为一")
        seen.add((kind, item_id))
        result.append(
            {"kind": kind, "id": item_id, "count": count, "type": item_type}
        )
    return result


def attachment_names(mails):
    kinds = {item["kind"] for mail in mails for item in mail["attachments"]} & CATALOG_KINDS
    return {kind: {entry["id"]: entry["name"] for entry in catalog_entries(kind)} for kind in kinds}


def mail_summary(mail, names=None):
    names = attachment_names([mail]) if names is None else names
    return {
        "id": mail["id"],
        "subject": mail["subject"],
        "content": mail.get("content", ""),
        "createdAt": mail["createdAt"],
        "expireAt": mail.get("expireAt"),
        "claimed": mail["receiveAt"] >= 0,
        "invalidCount": has_invalid_attachment_count(mail),
        "attachments": [
            {
                "kind": item["kind"], "id": item["id"], "count": item["count"],
                "name": names.get(item["kind"], {}).get(item["id"], item["id"]),
            }
            for item in mail["attachments"]
        ],
    }


async def list_admin_mail(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        now = int(faketime())
        mails = [mail for mail in profile["extra"].get(ADMIN_MAIL_KEY, []) if mail.get("expireAt", now + 1) > now]
        names = attachment_names(mails)
        return [mail_summary(mail, names) for mail in reversed(mails)]


def next_opening_mail_id(extra):
    legacy_max = max((mail["mailId"] for _, mail in const_json_loader[MAIL_JSON]["mailList"]), default=0)
    previous_id = max(
        (mail["id"] for key in (ADMIN_MAIL_KEY, SYSTEM_MAIL_KEY) for mail in extra.get(key, [])), default=0,
    )
    return max(legacy_max, previous_id, extra.get(ADMIN_MAIL_LAST_ID_KEY, 0), FIRST_ADMIN_MAIL_ID - 1) + 1


async def send_admin_mail(player_id, subject, content, attachments, expire_days=MAIL_LIFETIME_DAYS):
    path = existing_player_path(player_id)
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("邮件主题不能为空")
    if not isinstance(content, str):
        raise ValueError("邮件正文必须是文本")
    if type(expire_days) is not int or not 1 <= expire_days <= MAX_MAIL_LIFETIME_DAYS:
        raise ValueError(f"邮件有效天数必须为 1 至 {MAX_MAIL_LIFETIME_DAYS} 的整数")
    attachments = normalize_attachments(attachments)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        extra = profile["extra"]
        mailbox = extra.setdefault(ADMIN_MAIL_KEY, [])
        timestamp = int(faketime())
        mail = {
            "id": next_opening_mail_id(extra),
            "subject": subject.strip(),
            "content": content,
            "createdAt": timestamp,
            "expireAt": timestamp + expire_days * DAY_SECONDS,
            "receiveAt": -1,
            "attachments": attachments,
        }
        local = [item["id"] for item in attachments if item["id"] in const_json_loader.local_operator]
        if local:
            mail["localOperators"] = local
        mailbox.append(mail)
        write_opening_profile(path, profile)
        return mail_summary(mail)


def remove_stored_mail(extra, removed):
    """Remove stored mails and their claim records without freeing their ids."""
    # A client can still hold a removed mail ID. Never assign it to a new mail.
    extra[ADMIN_MAIL_LAST_ID_KEY] = max(max(removed), extra.get(ADMIN_MAIL_LAST_ID_KEY, 0))
    for key in (ADMIN_MAIL_KEY, SYSTEM_MAIL_KEY):
        if key in extra:
            extra[key] = [mail for mail in extra[key] if mail["id"] not in removed]
    for key in ("received_mail_lst", "removed_mail_lst"):
        if key in extra:
            extra[key] = [mail_id for mail_id in extra[key] if mail_id not in removed]


async def delete_admin_mail(player_id, mail_id=None):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        extra = profile["extra"]
        mailbox = extra.get(ADMIN_MAIL_KEY, [])
        removed = {mail["id"] for mail in mailbox if mail_id is None or mail["id"] == mail_id}
        if not removed:
            return 0

        remove_stored_mail(extra, removed)
        write_opening_profile(path, profile)
        return len(removed)


def native_attachment(attachment):
    return {key: attachment[key] for key in ("type", "id", "count")}


def player_mail_records(player_data):
    save_obj = player_data.extra_save.save_obj
    return [mail for key in (ADMIN_MAIL_KEY, SYSTEM_MAIL_KEY) for mail in save_obj.get(key, [])
            if all(char_id in const_json_loader.local_operator for char_id in mail.get("localOperators", ()))]


def expire_player_mail(player_data):
    """Date undated stored mails and remove the expired ones."""
    if not player_data.is_opening:
        return
    timestamp = int(faketime())
    removed = set()
    for mail in player_mail_records(player_data):
        # A mail stored without an expiry can hold unclaimed items, so it gets a full lifetime from now.
        expire_at = mail.setdefault("expireAt", max(timestamp, mail["createdAt"]) + MAIL_LIFETIME_DAYS * DAY_SECONDS)
        if expire_at <= timestamp:
            removed.add(mail["id"])
    if removed:
        remove_stored_mail(player_data.extra_save.save_obj, removed)


def list_player_admin_mail(player_data):
    if not player_data.is_opening:
        return []
    return [
        {
            "mailId": mail["id"],
            "uid": player_data["status"]["uid"],
            "from": mail.get("from", "penguin_logistics"),
            "subject": mail["subject"],
            "content": mail["content"],
            "items": [native_attachment(item) for item in mail["attachments"]],
            "createAt": mail["createdAt"],
            "expireAt": mail["expireAt"],
            "receiveAt": mail["receiveAt"],
            "state": int(mail["receiveAt"] >= 0),
            "hasItem": int(bool(mail["attachments"])),
            "style": {"route": 0, "banner": ""},
            "platform": -1,
            "collectionId": mail.get("collectionId"),
            "type": 1,
        }
        for mail in player_mail_records(player_data)
        if not has_invalid_attachment_count(mail)
    ]


def gacha_ticket_expiration(item_id):
    table = const_json_loader[GACHA_TABLE]
    return next((row["endTime"] for name in GACHA_TICKET_TABLES for _, row in table[name] if row["itemId"] == item_id), -1)


def mail_consumable_expiration(item, timestamp):
    item_type = item["type"]
    if item_type in GACHA_TICKET_TYPES:
        return gacha_ticket_expiration(item["id"])
    if item_type == "AP_SUPPLY":
        return timestamp + 14 * DAY_SECONDS
    if item_type == "VOUCHER_CGACHA":
        return timestamp + 30 * DAY_SECONDS
    if item_type == "RENAMING_CARD":
        return rename_card_expiration(item["id"], timestamp)
    return -1


def mail_grants_fit(player_data, attachments, timestamp):
    status_increases = Counter()
    inventory_increases = Counter()
    for item in attachments:
        item_type, item_id, count = item["type"], item["id"], item["count"]
        if item_type in MAIL_STATUS_FIELDS:
            status_increases[MAIL_STATUS_FIELDS[item_type]] += count
            continue
        if item_type == "DIAMOND":
            status_increases["androidDiamond"] += count
            status_increases["iosDiamond"] += count
            continue
        if item_type == "CHAR":
            chars = player_data["troop"]["chars"]
            inst_id = str(get_char_num_id(item_id))
            owned = inst_id in chars
            previous = player_data["dexNav"]["character"][item_id]["count"] if owned else 0
            if previous + count > MAX_ATTACHMENT_COUNT:
                return False
            first_copy = int(previous == 0)
            status_increases["hggShard"] += first_copy
            for copy_number in range(previous + 1 + first_copy, previous + count + 1):
                bonus = get_gacha_bonus_item(item_id, copy_number=copy_number)
                status_increases[MAIL_STATUS_FIELDS[bonus["type"]]] += bonus["count"]
            token_id = const_json_loader[CHARACTER_TABLE][item_id]["potentialItemId"]
            if token_id:
                inventory_increases[token_id] += count - int(not owned)
            continue
        if item_type in COSMETIC_TYPES or item_type in ("CHAR_SKIN", "UNI_COLLECTION"):
            continue

        if item_type == "RETRO_COIN":
            current = player_data["retro"]["coin"]
        elif item_type == "FURN":
            furniture = player_data["building"]["furniture"]
            current = furniture[item_id]["count"] if item_id in furniture else 0
        elif item_type in MAIL_CONSUMABLE_TYPES:
            consumable = player_data["consumable"]
            expiration = mail_consumable_expiration(item, timestamp)
            stock = consumable[item_id] if item_id in consumable else ()
            current = next((slot["count"] for _, slot in stock if slot["ts"] == expiration), 0)
        else:
            inventory_increases[item_id] += count
            continue
        if current + count > MAX_ATTACHMENT_COUNT:
            return False

    inventory = player_data["inventory"]
    if any(
        (inventory[item_id] if item_id in inventory else 0) + count > MAX_ATTACHMENT_COUNT
        for item_id, count in inventory_increases.items()
    ):
        return False
    status = player_data["status"]
    if "ap" in status_increases:
        status = status.copy()
        refresh_opening_ap(status, timestamp)
    return all(
        status[field] + count <= (2**63 - 1 if field == "gold" else MAX_ATTACHMENT_COUNT)
        for field, count in status_increases.items()
    )


def claim_player_admin_mail(player_data, mail_id):
    if not player_data.is_opening:
        return None
    for mail in player_mail_records(player_data):
        if mail["id"] != mail_id or mail["receiveAt"] >= 0:
            continue
        timestamp = int(faketime())
        if has_invalid_attachment_count(mail) or not mail_grants_fit(player_data, mail["attachments"], timestamp):
            return CLAIM_BLOCKED

        rewards = []
        for attachment in mail["attachments"]:
            item = native_attachment(attachment)
            item_type, item_id, count = item["type"], item["id"], item["count"]
            if item_type == "CHAR":
                rewards.extend(
                    {**item, "count": 1, "charGet": award_opening_operator(player_data, item_id, timestamp)}
                    for _ in range(count)
                )
                continue
            elif item_type == "CHAR_SKIN":
                if not grant_opening_skin(player_data, item_id, timestamp):
                    continue
            elif item_type in COSMETIC_TYPES:
                if grant_opening_cosmetic(
                    player_data, item_type, item_id, timestamp, source="mail"
                ) is not CosmeticGrantResult.GRANTED:
                    continue
            elif item_type == "AP_GAMEPLAY":
                status = refresh_player_opening_ap(player_data, timestamp)
                status["ap"] += count
            elif item_type == "TKT_TRY":
                player_data["status"]["practiceTicket"] += count
            elif item_type == "RETRO_COIN":
                player_data["retro"]["coin"] += count
            elif item_type == "UNI_COLLECTION":
                grant_furniture_reward(player_data, item, timestamp)
            elif item_type in MAIL_CONSUMABLE_TYPES:
                grant_mission_consumable(player_data, item_id, count, mail_consumable_expiration(item, timestamp))
            elif not grant_battle_item(player_data, item, enforce_furniture_cap=False):
                grant_mission_reward(player_data, item, rewards)
                continue
            rewards.append(item)
        mail["receiveAt"] = timestamp
        return rewards
    return None
