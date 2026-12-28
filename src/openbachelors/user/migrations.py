import logging
from copy import deepcopy

from .local_operator import sync_owned
from .cosmetic_progress import (
    grant_default_opening_cosmetics,
    refresh_opening_cosmetic_progress,
)
from .profile_cosmetics import (
    COSMETIC_TYPES,
    _detached_cosmetic_view,
    cosmetic_catalog,
    player_owns_opening_cosmetic,
)


OPENING_MIGRATION_VERSION_KEY = "opening_migration_version"
PAID_RENAME_CARD_GOOD_ID = "GP_Once_522"
logger = logging.getLogger(__name__)


def _backfill_opening_cosmetics(player_data, timestamp):
    grant_default_opening_cosmetics(player_data, timestamp)
    refresh_opening_cosmetic_progress(player_data, timestamp)


def _repair_opening_cosmetic_records(player_data, timestamp):
    # Version 1 could leave placeholder avatars and an unlocked card without progress.
    _backfill_opening_cosmetics(player_data, timestamp)
    if "inventory" in player_data:
        inventory = player_data["inventory"]
        candidates = {
            item_id
            for item_type in COSMETIC_TYPES
            for item_id in cosmetic_catalog(item_type)
            if item_id in inventory
        }
        if candidates:
            logger.warning(
                "Retained opening inventory entries with unverified cosmetic provenance: %s",
                ", ".join(sorted(candidates)),
            )


def _repair_opening_name_card_template(player_data, _timestamp):
    from ..util.player_data import OverlayJson

    card_id = "nc_p3r_1"
    if not player_owns_opening_cosmetic(player_data, "NAME_CARD_SKIN", card_id):
        return
    view = _detached_cosmetic_view(player_data, "nameCardStyle")
    skin = view["nameCardStyle"]["skin"]
    if "tmpl" not in skin:
        return
    templates = skin["tmpl"]
    if not isinstance(templates, (dict, OverlayJson)) or card_id not in templates:
        return

    # V079 has four styles for this card. The client defaults to style 0.
    ordinal = templates[card_id]
    if type(ordinal) is not int or not 0 <= ordinal < 4:
        player_data["nameCardStyle"]["skin"]["tmpl"][card_id] = 0


def recover_paid_opening_rename_card(player_data):
    from ..mission.missions import grant_mission_consumable, rename_card_expiration
    from ..shop.cash import saved_cash_orders
    from ..util.player_data import recursive_collapse_deleted_dict

    item_id = "renamingCard_30_079"
    cash_orders = saved_cash_orders(player_data)
    if not isinstance(cash_orders, dict):
        return
    orders = [
        order for order in cash_orders.values()
        if isinstance(order, dict) and order.get("goodId") == PAID_RENAME_CARD_GOOD_ID
    ]
    if len(orders) != 1:
        return
    order = orders[0]
    issued_at = order.get("createTime")
    items = order.get("items")
    if (
        order.get("confirmed") is not True or order.get("bundleGroup") != "oneTime"
        or order.get("amount") != 3000
        or type(issued_at) is not int or issued_at <= 0
        or items != [{"type": "RENAMING_CARD", "id": item_id, "count": 1}]
        or type(items[0]["count"]) is not int
    ):
        return

    if "inventory" not in player_data or "consumable" not in player_data:
        return
    inventory = _detached_cosmetic_view(player_data, "inventory")["inventory"]
    consumable = _detached_cosmetic_view(player_data, "consumable")["consumable"]
    if item_id not in inventory or type(inventory[item_id]) is not int or inventory[item_id] != 1:
        return
    if item_id in consumable:
        return

    # The confirmed receipt supplies the original grant time, including expired cards.
    expires_at = rename_card_expiration(item_id, issued_at)
    grant_mission_consumable(player_data, item_id, 1, expires_at)
    # Receipt confirmation copies this new bucket before the response delta is built.
    pending_deletions = player_data.sav_pending_delta_json.deleted_dict
    recursive_collapse_deleted_dict(pending_deletions["consumable"][item_id])
    del player_data["inventory"][item_id]


def _recover_paid_opening_rename_card(player_data, _timestamp):
    recover_paid_opening_rename_card(player_data)


def _run_inventory(player_data):
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return None
    return rogue["current"]["inventory"]


def _flatten_run_consumables(player_data, _timestamp):
    # The client reads rlv2.current.inventory.consumable as item id -> count.
    inventory = _run_inventory(player_data)
    if inventory is None or "consumable" not in inventory:
        return
    consumable = inventory["consumable"]
    for item_id, value in list(consumable):
        if type(value) is not int:
            consumable[item_id] = value["count"]


def _rename_stash_wire_keys(player_data, _timestamp):
    # The client's JSON names for the Yan stash are stashRecruit and stashRecruitLimit.
    inventory = _run_inventory(player_data)
    if inventory is None:
        return
    for old, new in (("stashedRecruit", "stashRecruit"), ("stashedRecruitLimit", "stashRecruitLimit")):
        if old not in inventory:
            continue
        if new not in inventory:
            value = inventory[old]
            inventory[new] = value if type(value) is int else value.copy()
        del inventory[old]


def _rename_totem_piece_wire_key(player_data, _timestamp):
    # The client's JSON name for a tablet's instance id is index.
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return
    module = rogue["current"]["module"]
    if "totem" not in module:
        return
    pieces = module["totem"]["totemPiece"].copy()
    if not any("instId" in piece for piece in pieces):
        return
    for piece in pieces:
        if "instId" not in piece:
            continue
        if "index" not in piece:
            piece["index"] = piece["instId"]
        del piece["instId"]
    module["totem"]["totemPiece"] = pieces


def _convert_stored_scene_previews(player_data, _timestamp):
    # Scenes stored before the client reward type was used still carry item-table types.
    from ..modes.rlv2.scene import client_reward_preview

    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return
    player = rogue["current"]["player"]
    if player is None or "pending" not in player or not len(player["pending"]):
        return
    stored = player["pending"].copy()
    converted = [
        client_reward_preview(deepcopy(event))
        if event["type"] == "SCENE" and "choiceAdditional" in event["content"]["scene"] else event
        for event in stored
    ]
    if converted != stored:
        player["pending"] = converted


def _rename_expedition_return_key(player_data, _timestamp):
    # The client reads the returned chars of troop.expeditionReturn from "char".
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return
    report = rogue["current"]["troop"]["expeditionReturn"]
    if report is None or "charList" not in report:
        return
    if "char" not in report:
        report["char"] = report["charList"].copy()
    del report["charList"]


def _rename_recycle_wire_keys(player_data, _timestamp):
    # The client's JSON names for a recycle room's progress and speed are curPoint and speed.
    if "building" not in player_data or "RECYCLE" not in player_data["building"]["rooms"]:
        return
    for _, room in player_data["building"]["rooms"]["RECYCLE"]:
        for old, new in (("processedPoint", "curPoint"), ("totalSpeed", "speed")):
            if old not in room:
                continue
            if new not in room:
                room[new] = room[old]
            del room[old]


def _backfill_first_credit_gift(player_data, _timestamp):
    # No earlier save was paid the first-claim credit gift.
    if "social" not in player_data or "yesterdayReward" not in player_data["social"]:
        return
    reward = player_data["social"]["yesterdayReward"]
    if not reward["canReceive"]:
        # Amounts that could not be claimed before are the template's, not earned.
        reward["assistAmount"] = 0
        reward["comfortAmount"] = 0
    reward["first"] = 1
    reward["canReceive"] = 1


def _reset_ark_odc_topics(player_data, _timestamp):
    # Every opening save took the finished map and its taken rewards from the full template.
    if "arkodc" not in player_data:
        return
    topics = player_data["arkodc"]["topics"]
    for topic_id in [topic_id for topic_id, _ in topics]:
        del topics[topic_id]


def _with_integer_free_flags(char):
    """A copy of the recruit entry with bool isFree/isAddition as integers, or None when it has none."""
    keys = [key for key in ("isFree", "isAddition") if key in char and type(char[key]) is bool]
    if not keys:
        return None
    fixed = char.copy()
    for key in keys:
        fixed[key] = int(fixed[key])
    return fixed


def _convert_stored_free_recruit_flags(player_data, _timestamp):
    # The client reads isFree and isAddition of a recruit as integers.
    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"]:
        return
    current = rogue["current"]
    chars = current["troop"]["chars"]
    fixes = [(inst_id, fixed) for inst_id, char in chars if (fixed := _with_integer_free_flags(char)) is not None]
    for inst_id, fixed in fixes:
        chars[inst_id] = fixed
    for _, ticket in current["inventory"]["recruit"]:
        fixed_options = [_with_integer_free_flags(option) for _, option in ticket["list"]]
        if any(fixed is not None for fixed in fixed_options):
            ticket["list"] = [fixed or option.copy() for fixed, (_, option) in zip(fixed_options, ticket["list"])]
        if "result" in ticket and ticket["result"] is not None:
            if (fixed := _with_integer_free_flags(ticket["result"])) is not None:
                ticket["result"] = fixed


def _recompute_sarkaz_over_weight(player_data, _timestamp):
    # 阻滞点 was the 临界点 plus 5; it is 1.5 times the 临界点, rounded down.
    from ..modes.rlv2.rogue_4.rules import over_weight

    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"] or rogue["current"]["game"]["theme"] != "rogue_4":
        return
    module = rogue["current"]["module"]
    if module is None or "fragment" not in module:
        return
    fragment = module["fragment"]
    expected = over_weight(fragment["limitWeight"])
    if fragment["overWeight"] != expected:
        fragment["overWeight"] = expected


def _rebase_sarkaz_weight_limit(player_data, _timestamp):
    # Old runs started the 临界点 at 5 without the talent start or level raises; tagged runs are already rebased.
    from ..modes.rlv2.game import RUN_PROGRESS
    from ..modes.rlv2.meta import RUN_TALENTS
    from ..modes.rlv2.rogue_4.rules import INITIAL_LIMIT, LIMIT_MODEL, level_weight_up, sync_over

    rogue = player_data["rlv2"]
    if "current" not in rogue or not rogue["current"]["game"] or rogue["current"]["game"]["theme"] != "rogue_4":
        return
    current = rogue["current"]
    module = current["module"]
    extra = player_data.extra_save.save_obj
    if module is None or "fragment" not in module:
        return
    progress = extra.setdefault(RUN_PROGRESS, {})
    if LIMIT_MODEL in progress:
        return
    fragment = module["fragment"]
    bonus = extra.get(RUN_TALENTS, {}).get("display_bur", 0)
    fragment["limitWeight"] += INITIAL_LIMIT - 5 + bonus + level_weight_up(1, current["player"]["property"]["level"])
    sync_over(fragment)
    progress[LIMIT_MODEL] = 2


def _backfill_medal_board_list(player_data, _timestamp):
    social = player_data["social"]
    if "medalBoardList" in social and social["medalBoardList"] is not None:
        return

    legacy = social["medalBoard"] if "medalBoard" in social else None
    boards = []
    if legacy is not None and "type" in legacy and legacy["type"] in (1, 2, "CUSTOM", "TEMPLATE"):
        boards.append({key: legacy[key] if key in legacy else None for key in ("type", "custom", "template")})
    social["medalBoardList"] = boards


def _backfill_opening_archive_unlocks(player_data, timestamp):
    from ..const.filepath import CHARACTER_TABLE, SKIN_TABLE
    from ..util.const_json_loader import const_json_loader
    from ..quest.enemy_handbook import backfill_opening_enemy_archive
    from ..char_build.equipment import (
        backfill_ordered_module_replays,
        initialize_opening_equipment,
        refresh_opening_module_missions,
    )
    from .gallery import backfill_opening_gallery
    from ..medals.award import refresh_opening_medals
    from ..mission.missions import OPENING_COUNTERS
    from ..storyreview.review import refresh_opening_story_review
    from .template import record_opening_operator_groups

    dex = player_data["dexNav"]
    if "teamV2" not in dex:
        dex["teamV2"] = {}
    characters = const_json_loader[CHARACTER_TABLE]
    for instance, char in player_data["troop"]["chars"]:
        char_id = char["charId"]
        if char_id in characters:
            record_opening_operator_groups(dex, instance, characters[char_id])
            initialize_opening_equipment(char)

    skin = player_data["skin"]
    cosmetics = const_json_loader[SKIN_TABLE]["charSkins"]
    owned = skin["characterSkins"]
    for skin_id, gained_at in skin["skinTs"]:
        if (
            type(gained_at) is int and gained_at > 0 and skin_id in cosmetics
            and (skin_id not in owned or owned[skin_id] <= 0)
        ):
            owned[skin_id] = 1

    backfill_opening_enemy_archive(player_data)
    refresh_opening_module_missions(player_data)
    backfill_ordered_module_replays(player_data)
    refresh_opening_story_review(player_data, timestamp)
    totals = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total")
    refresh_opening_medals(player_data, timestamp, totals)
    backfill_opening_gallery(player_data, timestamp)


def _backfill_opening_activity_medal_awards(player_data, timestamp):
    from ..medals.activity import backfill_opening_activity_medals

    backfill_opening_activity_medals(player_data, timestamp)


def _merge_opening_alter_trust(player_data, _timestamp):
    from ..char_build.favor import merge_opening_alter_trust

    merge_opening_alter_trust(player_data["troop"])


def _backfill_battle_reports(player_data, _timestamp):
    if player_data.opening_profile_path is None:
        return
    from ..admin.battle_reports import migrate_profile_reports

    migrate_profile_reports(player_data.opening_profile_path)


def _grant_building_emoticons(player_data, _timestamp):
    from ..shop.home_bundles import grant_emoticon_theme

    # The old template lacked the theme every account is given; a visit to a base shows it.
    grant_emoticon_theme(player_data, "emoticon_building_basic")


# The profile marker is the number of migrations applied. Append new entries.
OPENING_PROFILE_MIGRATIONS = (
    _backfill_opening_cosmetics,
    _repair_opening_cosmetic_records,
    _repair_opening_name_card_template,
    _recover_paid_opening_rename_card,
    _flatten_run_consumables,
    _rename_stash_wire_keys,
    _convert_stored_scene_previews,
    _rename_expedition_return_key,
    _rename_totem_piece_wire_key,
    _convert_stored_free_recruit_flags,
    _recompute_sarkaz_over_weight,
    _rebase_sarkaz_weight_limit,
    _backfill_medal_board_list,
    _backfill_opening_archive_unlocks,
    _backfill_opening_activity_medal_awards,
    _merge_opening_alter_trust,
    _backfill_battle_reports,
    _rename_recycle_wire_keys,
    _backfill_first_credit_gift,
    _reset_ark_odc_topics,
    _grant_building_emoticons,
)


def apply_opening_migrations(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    if not isinstance(extra, dict):
        raise ValueError("Invalid opening profile metadata")
    version = extra.get(OPENING_MIGRATION_VERSION_KEY, 0)
    if type(version) is not int or version < 0:
        raise ValueError(f"Invalid opening migration version: {version!r}")
    changed = sync_owned(player_data, timestamp)
    if version >= len(OPENING_PROFILE_MIGRATIONS):
        return changed

    for migration in OPENING_PROFILE_MIGRATIONS[version:]:
        migration(player_data, timestamp)
    extra[OPENING_MIGRATION_VERSION_KEY] = len(OPENING_PROFILE_MIGRATIONS)
    return True
