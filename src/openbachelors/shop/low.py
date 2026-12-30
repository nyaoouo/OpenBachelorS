"""/shop/getLowGoodList 资质凭证区."""
from ..util.const_json_loader import const_json_loader
from .goods import LOW_GOODS, local_limit, shop_month


def low_good_catalog(timestamp=None):
    """A fresh copy of the shelf; local_limit lifts the limits of consumables."""
    response = const_json_loader[LOW_GOODS].copy()
    if timestamp is not None:
        month = shop_month(timestamp)
        response["shopEndTime"] = shop_month(month + 32 * 86400)
    for good in response["goodList"]:
        good["availCount"] = local_limit(good["item"], good["availCount"])
    return response
