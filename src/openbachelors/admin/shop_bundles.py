from .players import existing_player_path, load_existing_player, profile_view
from ..util.faketime import faketime
from ..util.profile_store import get_opening_profile_lock, write_opening_profile
from ..shop.goods import opening_good_remaining
from ..shop.gp import bundle_goods, bundle_on_sale, refresh_bundle_shop


def bundle_limit(good, group, shop, timestamp):
    remaining = opening_good_remaining(shop[group], good)
    return {
        "id": good["goodId"],
        "name": good["displayName"],
        "group": group,
        "limit": good["availCount"],
        "remaining": remaining,
        "onSale": bundle_on_sale(good, timestamp),
    }


async def get_bundle_limits(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        timestamp = int(faketime())
        shop = refresh_bundle_shop(profile_view(profile), profile["extra"], timestamp)
        return [
            bundle_limit(good, group, shop, timestamp)
            for group, good in bundle_goods().values()
        ]


async def reset_bundle_limit(player_id, good_id):
    if good_id not in bundle_goods():
        raise ValueError("找不到此礼包。")
    group, good = bundle_goods()[good_id]
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        timestamp = int(faketime())
        shop = refresh_bundle_shop(profile_view(profile), profile["extra"], timestamp)
        shop[group]["info"] = [
            row for row in shop[group]["info"].copy() if row["id"] != good_id
        ]
        write_opening_profile(path, profile)
        return bundle_limit(good, group, shop, timestamp)
