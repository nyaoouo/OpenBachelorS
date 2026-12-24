SHOP_CONTENT_KEYS = {"SHOP": "shop", "BATTLE_SHOP": "battleShop"}


def is_shop_event(event):
    return event["type"] in SHOP_CONTENT_KEYS


def shop_content(event):
    """The shelf of a shop pending event, which carries it under `shop` or `battleShop`."""
    return event["content"][SHOP_CONTENT_KEYS[event["type"]]]


def as_battle_shop(event):
    """The same shelf as a BATTLE_SHOP event, the only type whose refresh the 2.7.91 client sends."""
    return {**event, "type": "BATTLE_SHOP", "content": {"battleShop": shop_content(event)}}
