"""rogue_3 探索者的银凇止境: what 失与得 offers besides the trade of a relic, and 安玛塔卢, which trades a 密文板.

Conditions and battles from PRTS 事件一览, amounts from the choice descriptions of the topic table.
"""
from random import Random

from ..event_battle import drawn_stage, node_battle
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..nodes import node_scene, register_season_content
from ..route import THEME_ROUTE, has_route_relic
from ..sacrifice import TIER_OF_RARITY, SacrificeNodes, collapse_level, gate_open
from . import rules
from .totem_buff import supported_pool


GROVE = "scene_ro3_sacrifice2_enter"
TOTEM = "TOTEM"
_GUARD, _HOLD, _TRACE, _FIGHT, _FIGHT_HARD = 12, 13, 14, 15, 16
_TRACE_COLLAPSE = 4
# The emergency battles of floors IV and V, each without the one a relic adds.
_BATTLES = {
    _FIGHT: tuple(f"ro3_e_4_{number}" for number in range(1, 8)),
    _FIGHT_HARD: tuple(f"ro3_e_5_{number}" for number in range(1, 8)),
}
# number of a scene -> the option which starts its battle
_CALLS = {"7": _FIGHT, "8": _FIGHT_HARD}


def _parts(scene_id):
    """("choice_ro3_<event>_", number or "enter") of a scene."""
    name, _, part = scene_id.partition("_")[2].rpartition("_")
    return f"choice_{name}_", part


class SamiSacrifice(SacrificeNodes):
    """SACRIFICE content of a rogue_3 run."""

    def further(self, route, scene_id):
        """{option: (rewards, costs)} which the state of the run adds to the first scene of an event."""
        current = route.player_data["rlv2"]["current"]
        prefix, _ = _parts(scene_id)
        thanks = ((rules.HOPE if scene_id == GROVE else rules.SHIELD, 1),)
        found = {}
        if self.trace_open(route, current):
            found[f"{prefix}{_TRACE}"] = (
                tuple((item, 1) for item in rules.SIGILS), ((rules.COLLAPSE, _TRACE_COLLAPSE),),
            )
        level = collapse_level(current)
        if level >= 5:
            found[f"{prefix}{_GUARD if level < 7 else _HOLD}"] = (thanks, ())
        return found

    @staticmethod
    def trace_open(route, current):
        """While the way to 直至冬夜降临 is open and neither of its two 密文板 was found."""
        return (
            route.player_data.extra_save.save_obj[RUN_PROGRESS].get(THEME_ROUTE)
            and not has_route_relic(current, rules.HELMET)
            and not rules.sigils_found(current)
        )

    def scene(self, route, scene_id, record):
        prefix, part = _parts(scene_id)
        if part in _CALLS:
            return node_scene(route.theme_id, scene_id, [f"{prefix}{_CALLS[part]}"])
        pending = super().scene(route, scene_id, record)
        if part != "enter":
            return pending
        event, more = self.event(route, scene_id), self.further(route, scene_id)
        leaves = list(event["enter"])
        shown = node_scene(
            route.theme_id, scene_id, [event["pay"], *more, *leaves],
            {choice: rewards for choice, (rewards, _) in more.items()},
            {choice: costs for choice, (_, costs) in more.items()},
        )
        if scene_id == GROVE and not self.pieces(route):
            shown["content"]["scene"]["choices"][event["pay"]] = 0
        return shown

    def rewards(self, route, scene_id, choice_id, record):
        if _parts(scene_id)[1] == "enter" and choice_id in (more := self.further(route, scene_id)):
            return list(more[choice_id][0])
        return super().rewards(route, scene_id, choice_id, record)

    def costs(self, route, scene_id, choice_id, record):
        if _parts(scene_id)[1] == "enter" and choice_id in (more := self.further(route, scene_id)):
            return list(more[choice_id][1])
        return super().costs(route, scene_id, choice_id, record)

    def chosen(self, route, record, scene_id, choice_id):
        prefix, part = _parts(scene_id)
        if part in _CALLS:
            floor, _ = route.node_record_key().split(":")
            key = f"{route.procedural_seed()}:sacrifice-battle:{route.node_record_key()}"
            return node_battle(drawn_stage(_BATTLES[_CALLS[part]], int(floor), key))
        follow = super().chosen(route, record, scene_id, choice_id)
        if follow is not None and scene_id == GROVE:
            follow["content"]["sacrifice"]["type"] = TOTEM
        return follow

    @staticmethod
    def pieces(route):
        """{index: item id} of the 密文板 which can be handed over."""
        items, module = roguelike_theme(route.theme_id)["items"], route.player_data["rlv2"]["current"]["module"]
        return {
            piece["index"]: piece["id"] for piece in (module["totem"]["totemPiece"].copy() if "totem" in module else ())
            if not piece["used"] and items[piece["id"]]["canSacrifice"]
        }

    def sacrifice(self, route, pending, choice, leave):
        if pending["content"]["sacrifice"]["type"] != TOTEM:
            return super().sacrifice(route, pending, choice, leave)
        if leave or choice in (None, ""):
            route.show_story_scene(GROVE)
            return None
        held = self.pieces(route)
        if not isinstance(choice, str) or choice not in held:
            return route.refuse_node_choice()
        current = route.player_data["rlv2"]["current"]
        given, theme = held[choice], roguelike_theme(route.theme_id)
        rarity = theme["items"][given]["rarity"]
        tier = TIER_OF_RARITY[rarity]
        scene_id, offers = self.event(route, GROVE)["tiers"][tier]
        rng = Random(f"{route.procedural_seed()}:sacrifice:{route.node_record_key()}:{given}")
        pool = [
            item_id for item_id in supported_pool(theme, rules.totem_definitions())
            if item_id != given and theme["items"][item_id]["rarity"] == rarity
        ]
        picks = {}
        for option, specs, gate in offers:
            if gate_open(current, gate, 3) and (pool or specs[0][0] != "totem"):
                shown = [[rng.choice(pool), 1] if spec[0] == "totem" else [spec[1], spec[2]] for spec in specs]
                picks[option] = {"shown": shown, "roll": None}
        pieces = current["module"]["totem"]["totemPiece"].copy()
        for piece in pieces:
            if piece["index"] == choice:
                piece["used"] = True
        current["module"]["totem"]["totemPiece"] = pieces
        record = route.node_record(self, create=True)
        record.update(given=given, tier=tier, result=scene_id, offers=list(picks), picks=picks)
        floor, _ = route.node_record_key().split(":")
        record_roguelike_fact(route.player_data, "sacrifice", floor=int(floor), itemId=given, tier=tier)
        route.show_story_scene(scene_id)
        return None


register_season_content(rules.THEME, "SACRIFICE", SamiSacrifice())
