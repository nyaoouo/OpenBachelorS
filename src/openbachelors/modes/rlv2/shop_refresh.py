def shop_refresh_cost(done, *, base, step, surcharge=0, discount=0, **_):
    return max(0, base + step * done + surcharge - discount)


def shop_refresh_fields(done, *, limit, **rule):
    return {
        "showRefresh": True, "refreshCnt": max(0, limit - done), "refreshCost": shop_refresh_cost(done, **rule),
    }


def shop_refresh_quote(done, *, funds, limit, **rule):
    """The price of the next refresh, or None when the node is spent or the funds are short."""
    cost = shop_refresh_cost(done, **rule)
    return cost if done < limit and cost <= funds else None


def shop_refresh_goods(bought, fresh):
    """A fresh shelf without anything already bought at this node (a sold row stays sold)."""
    return [good for good in fresh if good["itemId"] not in bought or good.get("_sold")]
