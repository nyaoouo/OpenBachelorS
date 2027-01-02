from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.helper import get_char_num_id
from ..medals.activity import refresh_historical_side_story_operator_medal
from ..medals.award import refresh_opening_medals
from .template import add_opening_operator


def get_gacha_bonus_item(char_id, copy_number=None):
    """Voucher for a duplicate; copy_number (1-based) picks the 5-6 star tier, None means the later copies."""
    # 标准获取 per PRTS 采购中心/凭证交易所 revid 451223: copies 2-6 / 7+ pay 5/8 (5★), 10/15 (6★); 4★ 30, 3★ 5, else 1.
    rarity = const_json_loader[CHARACTER_TABLE][char_id]["rarity"]
    later = copy_number is None or copy_number >= 7
    if rarity == "TIER_6":
        count = 15 if later else 10
        return {"type": "HGG_SHD", "id": "4004", "count": count}
    if rarity == "TIER_5":
        count = 8 if later else 5
        return {"type": "HGG_SHD", "id": "4004", "count": count}
    count = {"TIER_4": 30, "TIER_3": 5}.get(rarity, 1)
    return {"type": "LGG_SHD", "id": "4005", "count": count}


def award_opening_operator(player_data, char_id, gain_time=None, *, classic=False):
    char_inst_id = get_char_num_id(char_id)
    inst_id = str(char_inst_id)
    chars = player_data["troop"]["chars"]
    is_new = inst_id not in chars
    if is_new:
        if gain_time is None:
            gain_time = int(faketime())
        add_opening_operator(player_data, char_id, gain_time)
        from ..special_operator.nodes import operator_obtained

        operator_obtained(player_data, char_id)

    definition = const_json_loader[CHARACTER_TABLE][char_id]
    dex_entry = player_data["dexNav"]["character"][char_id]
    if classic:
        if is_new:
            dex_entry["count"] = 0
        previous = dex_entry["classicCount"]
        dex_entry["classicCount"] = previous + 1
        # 中坚获取 per PRTS 采购中心/凭证交易所 revid 451223: copies 2+ pay 1/5/50/100 (3-6★), first copy 10.
        by_rarity = {"TIER_3": 1, "TIER_4": 5, "TIER_5": 50, "TIER_6": 100}
        count = by_rarity[definition["rarity"]] if previous else 10
        shard_item = {"type": "CLASSIC_SHD", "id": "classic_normal_ticket", "count": count}
        shard_field = "classicShard"
        # An operator of 循迹寻访 in a Kernel pool may have the ordinary token only.
        item_id = definition["classicPotentialItemId"] or definition["potentialItemId"]
    else:
        previous = 0 if is_new else dex_entry["count"]
        dex_entry["count"] = previous + 1
        shard_item = (
            get_gacha_bonus_item(char_id, copy_number=previous + 1)
            if previous else {"type": "HGG_SHD", "id": "4004", "count": 1}  # 标准获取 first copy: 入职 + 1 高级凭证
        )
        shard_field = "hggShard" if shard_item["type"] == "HGG_SHD" else "lggShard"
        item_id = definition["potentialItemId"]

    player_data["status"][shard_field] += shard_item["count"]
    items = [shard_item]
    if not is_new and item_id:
        inventory = player_data["inventory"]
        current = inventory[item_id] if item_id in inventory else 0
        inventory[item_id] = current + 1
        items.append({"type": "MATERIAL", "id": item_id, "count": 1})
    if is_new:
        refresh_opening_medals(
            player_data, gain_time, templates={"CharNum", "GotChars"}, changed_char_id=char_id,
        )
    timestamp = int(faketime()) if gain_time is None else gain_time
    refresh_historical_side_story_operator_medal(player_data, timestamp, gained_char_id=char_id)
    return {
        "charInstId": char_inst_id,
        "charId": char_id,
        "isNew": int(is_new),
        "itemGet": items,
        "logInfo": {},
    }


def award_opening_activity_potential(player_data, char_id, gain_time):
    char_inst_id = get_char_num_id(char_id)
    inst_id = str(char_inst_id)
    chars = player_data["troop"]["chars"]
    if inst_id not in chars:
        return award_opening_operator(player_data, char_id, gain_time)

    char = chars[inst_id]
    rank = char["potentialRank"]
    max_rank = const_json_loader[CHARACTER_TABLE][char_id]["maxPotentialLevel"]
    delta = int(rank < max_rank)
    if delta:
        char["potentialRank"] = rank + delta
        refresh_opening_medals(
            player_data, gain_time, templates={"CharPotential"}, changed_char_id=char_id,
        )
    return {
        "charInstId": char_inst_id,
        "charId": char_id,
        "isNew": 0,
        "itemGet": [],
        "potent": {"delta": delta, "now": rank + delta},
    }
