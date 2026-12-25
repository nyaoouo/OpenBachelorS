"""rogue_2 水月与深蓝之树: 遭诅古物, the curse relics which events and difficulty 2 hand out."""
from ....util.run_random import Random
from ..effects import RELIC_EFFECTS
from ..game import RUN_PROGRESS, opening_roguelike_theme, record_opening_roguelike_fact
from .difficulty import floor_gifts


# curse_7 to curse_10 belong to the ending routes.
CURSES = tuple(f"rogue_2_relic_curse_{number}" for number in range(1, 7))
# The id by which a difficulty row asks for one of them.
CURSE_GIFT = "pure_curse_gift"


def curse_candidates(theme, current):
    """The curse relics to draw from: those whose effects are served, the unheld first."""
    served = [
        item_id for item_id in CURSES
        if all(
            (effect := RELIC_EFFECTS.get(buff["key"])) is not None and effect.pooled
            for _, buff in theme["relics"][item_id]["buffs"]
        )
    ]
    held = {relic["id"] for _, relic in current["inventory"]["relic"]}
    return [item_id for item_id in served if item_id not in held] or served


def curse_on_floor(route, current):
    """难度 2: one curse relic on entering floor III."""
    if CURSE_GIFT not in floor_gifts(route, current):
        return
    seed = route.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
    candidates = curse_candidates(opening_roguelike_theme(route.theme_id), current)
    item_id = Random(f"{seed}:difficulty-curse").choice(candidates)
    route.add_run_relic(item_id)
    record_opening_roguelike_fact(route.player_data, "item_gain", itemId=item_id, count=1, source="difficulty")
    route.response.setdefault("pushMessage", []).append({"path": "rlv2GotRandRelic", "payload": {"idList": [item_id]}})
