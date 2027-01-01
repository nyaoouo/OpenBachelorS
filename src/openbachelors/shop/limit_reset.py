"""Daily purchases and monthly allowances in the opening shops."""
from .goods import SHOP_MONTHS, refresh_opening_shop, shop_month
from .gp import BUNDLE_MONTH
from .high import MONTHLY_LADDERS
from .monthly_subscription import MONTHLY_CARD_CLAIM_DAY
from .social import DAILY_CONTRACT
from ..limit_reset import LimitReset, set_back
from ..mission.missions import mission_day


def _credit_shop(player_data, timestamp):
    shops = player_data["shop"]
    if "SOCIAL" in shops:
        shops["SOCIAL"]["info"] = []
    # The operator offered today is kept by shop id; a bought one must give way to the next.
    player_data.extra_save.save_obj.pop(DAILY_CONTRACT, None)


def _monthly_card(player_data, timestamp):
    set_back(player_data.extra_save.save_obj, MONTHLY_CARD_CLAIM_DAY, mission_day(timestamp))


def _monthly_goods(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    shops = player_data["shop"]
    # Use the calendar rollover so ES contracts keep their lifetime purchase counts.
    for category in extra.pop(SHOP_MONTHS, {}):
        refresh_opening_shop(player_data, category, timestamp)
    month = shop_month(timestamp)
    for category, ladders in (
        ("HS", [f"opening_high_{key}_{month}" for key, _, _ in MONTHLY_LADDERS]),
        ("CLASSIC", [f"opening_classic_{month}"]),
    ):
        if category in shops and "progressInfo" in shops[category]:
            progress = shops[category]["progressInfo"]
            for ladder in ladders:
                if ladder in progress:
                    del progress[ladder]
    extra.pop(BUNDLE_MONTH, None)
    if "GP" in shops and "monthly" in shops["GP"]:
        shops["GP"]["monthly"]["info"] = []


ENTRIES = (
    LimitReset(id="credit_shop", name="信用商店", day=_credit_shop),
    LimitReset(id="monthly_card", name="月卡每日领取", day=_monthly_card),
    LimitReset(id="monthly_goods", name="商店月限购、凭证月度阶梯与每月礼包", month=_monthly_goods),
)
