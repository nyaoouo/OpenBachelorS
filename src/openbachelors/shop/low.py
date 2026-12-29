"""/shop/getLowGoodList 资质凭证区."""
from ..util.const_json_loader import const_json_loader
from .goods import LOW_GOODS, local_limit


def low_good_catalog():
    """A fresh copy of the shelf; local_limit lifts the limits of consumables."""
    response = const_json_loader[LOW_GOODS].copy()
    for good in response["goodList"]:
        good["availCount"] = local_limit(good["item"], good["availCount"])
    return response
