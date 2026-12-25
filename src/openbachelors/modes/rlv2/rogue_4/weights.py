"""rogue_4 萨卡兹的无终奇语: relics which change the 负荷 of a kind of 思绪; part of module FRAGMENT."""
from ..game import roguelike_theme
from ..relics import relic_fields
from ..route import theme_module


THEME = "rogue_4"
KEY = "change_fragment_type_weight"


def _kind(item_id):
    return theme_module(THEME, "fragment")["fragmentData"][item_id]["type"]


def _shift(rows, kind):
    return sum(int(fields["change"]["value"]) for fields in rows if fields["type"]["valueStr"] == kind)


def new_weight(current, item_id):
    """What a 思绪 weighs when it enters the bag of this run."""
    data = theme_module(THEME, "fragment")["fragmentData"][item_id]
    rows = relic_fields(roguelike_theme(THEME), current["inventory"], KEY)
    return max(0, data["weight"] + _shift(rows, data["type"]))


def _relic_rows(item_id):
    relics = roguelike_theme(THEME)["relics"]
    for _, buff in relics[item_id]["buffs"] if item_id in relics else ():
        if buff["key"] == KEY:
            yield {field["key"]: field for _, field in buff["blackboard"]}


def reweigh(current, item_id, direction):
    """Change the unused 思绪 in the bag when a relic is gained (1) or lost (-1)."""
    rows = list(_relic_rows(item_id))
    if not rows or "fragment" not in current["module"]:
        return
    fragment = current["module"]["fragment"]
    for _, piece in fragment["fragments"]:
        if not piece["used"] and (shift := direction * _shift(rows, _kind(piece["id"]))):
            weight = max(0, piece["weight"] + shift)
            fragment["totalWeight"] += weight - piece["weight"]
            piece["weight"] = weight


class WeightMixin:
    """What a rogue_4 run does when such a relic comes or goes."""

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening:
            reweigh(self.player_data["rlv2"]["current"], item_id, 1)
        return slot

    def relic_sacrificed(self, current, item_id):
        super().relic_sacrificed(current, item_id)
        reweigh(current, item_id, -1)
