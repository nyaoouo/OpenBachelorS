"""act1sandbox 沙中之火: its record in TOPICS."""
from ..base import Topic
from . import medals, table
from .routes import router
from .world import ACTIVE, RUN, refresh_theme


# The reward track of the 2023 activity table as shelf rows: (item, type, count, badges beyond the tier before).
_TRACK = (
    ("4001", "GOLD", 10000, 20),
    ("3301", "MATERIAL", 15, 20),
    ("2002", "CARD_EXP", 20, 20),
    ("30013", "MATERIAL", 5, 20),
    ("mod_unlock_token", "MATERIAL", 1, 20),
    ("4001", "GOLD", 10000, 20),
    ("30064", "MATERIAL", 1, 20),
    ("2003", "CARD_EXP", 10, 20),
    ("31013", "MATERIAL", 5, 20),
    ("7003", "TKT_GACHA", 1, 20),
    ("4001", "GOLD", 10000, 50),
    ("3302", "MATERIAL", 15, 50),
    ("2002", "CARD_EXP", 20, 50),
    ("30033", "MATERIAL", 5, 50),
    ("furni_act35d3_sandboxTable_01", "FURN", 1, 50),
    ("4001", "GOLD", 10000, 50),
    ("30054", "MATERIAL", 1, 50),
    ("2003", "CARD_EXP", 10, 50),
    ("30083", "MATERIAL", 5, 50),
    ("7003", "TKT_GACHA", 1, 50),
    ("4001", "GOLD", 10000, 50),
    ("3303", "MATERIAL", 10, 50),
    ("2002", "CARD_EXP", 20, 50),
    ("31043", "MATERIAL", 5, 50),
    ("itempack_mod_4", "ITEM_PACK", 1, 50),
    ("4001", "GOLD", 10000, 50),
    ("30044", "MATERIAL", 1, 50),
    ("2003", "CARD_EXP", 10, 50),
    ("31063", "MATERIAL", 5, 50),
    ("7003", "TKT_GACHA", 1, 50),
    ("4001", "GOLD", 10000, 50),
    ("3301", "MATERIAL", 15, 50),
    ("2003", "CARD_EXP", 15, 50),
    ("30023", "MATERIAL", 5, 50),
    ("char_485_pallas@epoque#19", "CHAR_SKIN", 1, 100),
    ("4001", "GOLD", 15000, 100),
    ("30074", "MATERIAL", 1, 100),
    ("2003", "CARD_EXP", 15, 100),
    ("30043", "MATERIAL", 5, 100),
    ("mod_update_token_2", "MATERIAL", 5, 100),
    ("4001", "GOLD", 15000, 100),
    ("3302", "MATERIAL", 15, 100),
    ("2003", "CARD_EXP", 15, 100),
    ("31023", "MATERIAL", 5, 100),
    ("mod_update_token_1", "MATERIAL", 20, 100),
    ("4001", "GOLD", 15000, 100),
    ("30064", "MATERIAL", 1, 100),
    ("2003", "CARD_EXP", 15, 100),
    ("30103", "MATERIAL", 5, 100),
    ("30155", "MATERIAL", 1, 100),
    ("4001", "GOLD", 15000, 100),
    ("3303", "MATERIAL", 10, 100),
    ("2003", "CARD_EXP", 15, 100),
    ("30053", "MATERIAL", 5, 100),
    ("mod_update_token_1", "MATERIAL", 20, 100),
    ("4001", "GOLD", 15000, 100),
    ("30054", "MATERIAL", 1, 100),
    ("2004", "CARD_EXP", 10, 100),
    ("30063", "MATERIAL", 5, 100),
    ("itempack_mod_4", "ITEM_PACK", 1, 100),
    ("4001", "GOLD", 20000, 100),
    ("3303", "MATERIAL", 10, 100),
    ("2003", "CARD_EXP", 15, 100),
    ("31053", "MATERIAL", 5, 100),
    ("mod_update_token_2", "MATERIAL", 5, 100),
    ("4001", "GOLD", 20000, 100),
    ("30044", "MATERIAL", 1, 100),
    ("2004", "CARD_EXP", 10, 100),
    ("30073", "MATERIAL", 5, 100),
    ("mod_update_token_1", "MATERIAL", 20, 100),
    ("4001", "GOLD", 20000, 100),
    ("3303", "MATERIAL", 10, 100),
    ("2004", "CARD_EXP", 10, 100),
    ("30093", "MATERIAL", 5, 100),
    ("mod_unlock_token", "MATERIAL", 1, 100),
    ("4001", "GOLD", 20000, 100),
    ("30074", "MATERIAL", 1, 100),
    ("2004", "CARD_EXP", 10, 100),
    ("31033", "MATERIAL", 5, 100),
    ("30145", "MATERIAL", 1, 100),
)
# One tier a shelf, so that a tier is bought only after the ones before it; all cost the badges of the track.
SHOP = tuple(
    ({"id": item, "type": kind, "count": count, "price": price, "limit": 1},) for item, kind, count, price in _TRACK
)


def _available():
    from ....features.act1sandbox import published

    if not published():
        return False
    table.install()
    return True


def _drop_raids(player_data, topic, path, deleted):
    """Send no raid of a run that is over: the client holds the next day back while one stands at its base."""
    from ..sandbox_1.manager import _v2_client_topic

    saved = topic if deleted is None else _v2_client_topic(player_data.copy(), path)
    # Decided by a battle and not yet settled, settled, or closed.
    if "result" not in player_data.extra_save.save_obj.get(RUN, {}) and saved.get("status", {}).get("state") == ACTIVE:
        return
    uids = list(saved.get("main", {}).get("enemy", {}).get("enemyRush", {}))
    rows = topic.get("main", {}).get("enemy", {}).get("enemyRush", {})
    for uid in list(rows):
        del rows[uid]
    if deleted is not None and uids:
        level = deleted
        for key in (*path, "main", "enemy"):
            level = level.setdefault(key, {})
        level["enemyRush"] = sorted({*level.get("enemyRush", []), *uids})


def _project(player_data, response_data, deleted):
    """Send raids, dispatches and daily gains as the client reads them; a switched-off topic is not sent."""
    from ....features.act1sandbox import published
    from ..sandbox_1.manager import _project_v2_daily, _project_v2_raids, _project_v2_squads, _v2_client_topic

    if deleted is None and not published():
        # The save stays; the client has no rows for it and must not see it.
        for part in ("template", "summary"):
            response_data["sandboxPerm"].get(part, {}).get(table.TEMPLATE, {}).pop(table.TOPIC, None)
        return
    path = ("sandboxPerm", "template", table.TEMPLATE, table.TOPIC)
    topic = _v2_client_topic(response_data, path)
    if topic is None:
        return
    # The login reply is projected without the profile.
    profile = None if deleted is None else player_data
    _project_v2_squads(topic, path, profile)
    _project_v2_raids(topic, path, profile, deleted, table.topic_data()["local"]["homeNode"])
    _project_v2_daily(topic)
    _drop_raids(player_data, topic, path, deleted)


ENTRY = Topic(
    id=table.TOPIC,
    template=table.TEMPLATE,
    router=router,
    available=_available,
    refresh=refresh_theme,
    project=_project,
    achievement_progress=lambda detail, theme, extra: {},
    medal_templates=frozenset(),
    medal_progress=lambda detail, theme, template, args, progress: (0, 1),
    shop_name="繁荣梯度",
    shop=SHOP,
    before_medals=medals.refresh,
)
