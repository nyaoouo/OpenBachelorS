from ..const.filepath import MAIL_JSON
from ..util.const_json_loader import const_json_loader
from ..admin.mail import expire_player_mail, list_player_admin_mail
from ..mail.system_mail import deliver_opening_system_mail
from ..push_message import hints


# Static birthday mails are not listed in opening mode; /user/bindBirthday is not implemented.
BIRTHDAY_COLLECTION_PREFIX = "mail_birth_"


def get_player_mailbox(player_data):
    deliver_opening_system_mail(player_data)
    # After delivery, so that a system mail is recorded as delivered before it can be removed.
    expire_player_mail(player_data)
    received_mail_set = set(player_data.extra_save.save_obj["received_mail_lst"])
    removed_mail_set = set(player_data.extra_save.save_obj["removed_mail_lst"])
    mail_json_obj = const_json_loader[MAIL_JSON].copy()
    if player_data.is_opening:
        mail_json_obj["mailList"] = [
            mail for mail in mail_json_obj["mailList"]
            if not (mail.get("collectionId") or "").startswith(BIRTHDAY_COLLECTION_PREFIX)
        ]
    mail_json_obj["mailList"].extend(list_player_admin_mail(player_data))

    pending_mail_set = set()
    dst_mail_lst = []

    for mail in mail_json_obj["mailList"]:
        mail_id = mail["mailId"]

        if mail_id in removed_mail_set:
            continue

        if mail_id in received_mail_set or mail["state"] == 1:
            mail["state"] = 1
        else:
            pending_mail_set.add(mail_id)

        dst_mail_lst.append(mail)

    mail_json_obj["mailList"] = dst_mail_lst

    return mail_json_obj, pending_mail_set


def refresh_mail_flag(player_data):
    mail_json_obj, pending_mail_set = get_player_mailbox(player_data)
    player_data["pushFlags"]["hasGifts"] = int(bool(pending_mail_set))
    hints.mail_waiting(player_data, {
        mail["mailId"]: mail["subject"] for mail in mail_json_obj["mailList"] if mail["mailId"] in pending_mail_set
    })
