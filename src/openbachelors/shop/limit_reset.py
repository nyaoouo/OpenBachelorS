"""Credit shop goods and the daily claim of the monthly card come back."""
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


ENTRIES = (
    LimitReset(id="credit_shop", name="信用商店", day=_credit_shop),
    LimitReset(id="monthly_card", name="月卡每日领取", day=_monthly_card),
)
