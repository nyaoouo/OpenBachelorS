BLACKFLOW_REFRESH = "blackflowRefresh"
BLACKFLOW_REFRESH_RULE = {"base": 4, "step": 4, "limit": 4}
MERCHANT_SURCHARGE = 4
MERCHANT_SURCHARGE_GRADE = 16


def blackflow_merchant_surcharge(grade):
    return MERCHANT_SURCHARGE if grade >= MERCHANT_SURCHARGE_GRADE else 0
