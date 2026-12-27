from ..run_economy import economy, floor_value


SHOP_CONTENT_KEYS = {"SHOP": "shop", "BATTLE_SHOP": "battleShop"}
# Run progress: the 支援道具 of each merchant, by "zone:node".
ACTIVE_TOOL_SHELVES = "activeToolShelves"


def is_shop_event(event):
    return event["type"] in SHOP_CONTENT_KEYS


def shop_content(event):
    """The shelf of a shop pending event, which carries it under `shop` or `battleShop`."""
    return event["content"][SHOP_CONTENT_KEYS[event["type"]]]


def on_sale(current):
    """The item ids an open shop still sells, also one below another page."""
    return {
        good["itemId"] for event in current["player"]["pending"].copy() if is_shop_event(event)
        for good in shop_content(event)["goods"] if good["count"] > 0 and not good.get("_sold")
    }


def as_battle_shop(event):
    """The same shelf as a BATTLE_SHOP event, the only type whose refresh the 2.7.91 client sends."""
    return {**event, "type": "BATTLE_SHOP", "content": {"battleShop": shop_content(event)}}


def shelf_ticket(theme, item_id):
    """(recruit ticket, price) for a shelf of 诡意行商."""
    prices = economy("shop.ticket_price")
    return item_id, prices.get(len(theme["recruitTickets"][item_id]["professionList"]), prices[1])


def active_tool_count(floor, roll):
    """How many 支援道具 a shelf of this floor holds; roll() returns a float in [0, 1)."""
    chance = floor_value(economy("shop.tool_chance"), floor)
    return floor_value(economy("shop.tool_slots"), floor) + (chance > 0 and roll() < chance)
