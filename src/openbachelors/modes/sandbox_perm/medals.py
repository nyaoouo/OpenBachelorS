from ...const.filepath import MEDAL_TABLE, SANDBOX_PERM_TABLE
from . import TOPICS
from ...util.const_json_loader import const_json_loader
from ...medals.award import award_opening_medal, has_earned_medal, medal_in_window


MEDAL_PROGRESS = "opening_reclamation_medal_progress"
PURCHASE_TEMPLATE = "GotItemBeforeTime"


def _valid_count(ids, catalog):
    return sum(key in catalog for key in set(ids))


def reclamation_theme_medals(topic_ids):
    """{medal id: topic id} of the medal groups of these topics."""
    topic_table = const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"]
    groups = {
        group["groupId"]: group["medalId"].copy()
        for _, group in const_json_loader[MEDAL_TABLE]["medalTypeData"]["rogueMedal"]["groupData"]
    }
    return {
        medal_id: key for key in topic_ids for medal_id in groups.get(topic_table[key]["medalGroupId"], ())
    }


def awards_reclamation_medal(rule, theme_medals):
    """Whether the refresh judges this row by its template; `theme_medals` is of the topics the server runs."""
    topic_id = theme_medals.get(rule["medalId"]) or theme_medals.get(rule["originMedal"])
    if topic_id is None:
        return False
    template = rule["template"]
    return template == PURCHASE_TEMPLATE or (
        template in TOPICS.get(topic_id).medal_templates and rule["unlockParam"][0] == topic_id
    )


def reclamation_medal_progress(player_data, topic_id):
    return player_data.extra_save.save_obj.setdefault(MEDAL_PROGRESS, {}).setdefault(topic_id, {})


def _skin_purchase_time(player_data, topic_id, args):
    from .shop import reclamation_skin_purchase_time

    kind, skin_id, deadline = args
    if kind != "1":
        return None
    purchased_at = reclamation_skin_purchase_time(player_data, topic_id, skin_id)
    return purchased_at if purchased_at is not None and purchased_at <= int(deadline) else None


def refresh_opening_reclamation_medals(player_data, timestamp, *, topic_id=None, progress_writer=None):
    from .topics import opening_reclamation_available, opening_reclamation_topics

    if not opening_reclamation_available(player_data) or "sandboxPerm" not in player_data:
        return
    sandbox = player_data["sandboxPerm"]
    if "template" not in sandbox:
        return
    themes = sandbox["template"]
    available = opening_reclamation_topics()
    table = const_json_loader[SANDBOX_PERM_TABLE]
    topics = {
        key: (themes[mode][key], table["detail"][mode][key])
        for key, mode in available.items()
        if (topic_id is None or topic_id == key) and mode in themes and key in themes[mode]
    }
    if not topics:
        return
    for key, (theme, _) in topics.items():
        before_medals = TOPICS.get(key).before_medals
        if before_medals is not None:
            before_medals(player_data, key, theme)
    medal_table = const_json_loader[MEDAL_TABLE]
    topic_ids = reclamation_theme_medals(topics)
    medals = player_data["medal"]["medals"]
    progress = player_data.extra_save.save_obj.get(MEDAL_PROGRESS, {})
    sets = []
    for _, rule in medal_table["medalList"]:
        medal_id = rule["medalId"]
        key = topic_ids.get(medal_id) or topic_ids.get(rule["originMedal"])
        if key is None or has_earned_medal(medals, medal_id):
            continue
        template = rule["template"]
        args = rule["unlockParam"].copy()
        if template is None and rule["preMedalIdList"]:
            sets.append(rule)
        elif template == PURCHASE_TEMPLATE:
            purchased_at = _skin_purchase_time(player_data, key, args)
            if purchased_at is not None and purchased_at <= timestamp:
                award_opening_medal(player_data, rule, purchased_at)
        elif template in TOPICS.get(key).medal_templates and args[0] == key:
            theme, detail = topics[key]
            current, target = TOPICS.get(key).medal_progress(
                detail, theme, template, args[1:], progress.get(key, {}),
            )
            if current >= target:
                award_opening_medal(player_data, rule, timestamp)
            elif progress_writer is not None and 0 < current < target and medal_in_window(rule, timestamp):
                progress_writer(player_data, medal_id, current, target)

    for rule in sets:
        award_opening_medal(player_data, rule, timestamp)
