from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Literal

from ..util.resource_runtime_state import active_resources, record_warning


Rounding = Literal["up", "down", "nearest"]
ROUNDINGS: tuple[str, ...] = ("up", "down", "nearest")
MAX_MULTIPLIER = 10
WARNING_ID = "growth-cost"


def scale_cost(value: int, multiplier: Fraction | int, rounding: str) -> int:
    if type(value) is not int:
        raise TypeError("value must be an int")
    if not isinstance(multiplier, Fraction) and type(multiplier) is not int:
        raise TypeError("multiplier must be a Fraction or an int")
    multiplier = Fraction(multiplier)
    if multiplier < 0:
        raise ValueError("multiplier must not be negative")
    if rounding not in ROUNDINGS:
        raise ValueError(f"unknown rounding: {rounding!r}")
    if value < 0:
        return value
    if value == 0:
        return 0
    scaled = value * multiplier
    if rounding == "up":
        result = math.ceil(scaled)
    elif rounding == "down":
        result = math.floor(scaled)
    else:
        result = math.floor(scaled + Fraction(1, 2))
    return max(result, 1)


@dataclass(frozen=True)
class GrowthCost:
    multiplier: Fraction = Fraction(1)
    rounding: str = "nearest"

    def scale(self, value: int) -> int:
        return scale_cost(value, self.multiplier, self.rounding)

    def materials(self, items) -> dict[str, int]:
        return self._sum(items, split_gold=False)[0]

    def materials_and_gold(self, items) -> tuple[dict[str, int], int]:
        return self._sum(items, split_gold=True)

    def _sum(self, items, split_gold: bool) -> tuple[dict[str, int], int]:
        counts: dict[str, int] = {}
        gold = 0
        for row in items:
            if split_gold and row.get("type") == "GOLD":
                gold += self.scale(row["count"])
                continue
            item_id = row["id"]
            counts[item_id] = counts.get(item_id, 0) + self.scale(row["count"])
        return {item_id: count for item_id, count in counts.items() if count != 0}, gold

    @property
    def key(self) -> str:
        if self.multiplier == 1:
            return "1"
        return f"{self.multiplier.numerator}/{self.multiplier.denominator}-{self.rounding}"


IDENTITY = GrowthCost()


def parse_growth_setting(value) -> GrowthCost | None:
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"multiplier", "rounding"}:
        raise ValueError("成长消耗设置格式无效。")
    multiplier = value["multiplier"]
    if not isinstance(multiplier, (int, float)) or isinstance(multiplier, bool):
        raise ValueError("倍率必须是数字。")
    if isinstance(multiplier, float) and not math.isfinite(multiplier):
        raise ValueError("倍率必须是数字。")
    ratio = Fraction(str(multiplier))
    if ratio < 0 or ratio > MAX_MULTIPLIER:
        raise ValueError("倍率需在 0 到 10 之间。")
    if (ratio * 100).denominator != 1:
        raise ValueError("倍率最多两位小数。")
    rounding = value["rounding"]
    if rounding not in ROUNDINGS:
        raise ValueError("取整方式无效。")
    if ratio == 1:
        return None
    return GrowthCost(ratio, rounding)


def growth_setting_value(cost: GrowthCost | None) -> dict | None:
    if cost is None or cost.multiplier == 1:
        return None
    return {"multiplier": float(cost.multiplier), "rounding": cost.rounding}


def active_growth_cost() -> GrowthCost:
    active = active_resources()
    if active is None or active.settings.get("growthCostEffective") is not True:
        return IDENTITY
    try:
        cost = parse_growth_setting(active.settings.get("growthCost"))
    except ValueError as error:
        record_warning(WARNING_ID, f"已生效的成长消耗设置无效：{error}")
        return IDENTITY
    return IDENTITY if cost is None else cost
