"""rogue_6 先行一步: the errand which ends in a promotion, and what 喙 adds to a return."""
from ...run_economy import economy
from ..expedition import EXPEDITION_RUN, EXPEDITION_UNCONFIRMED, ExpeditionNodes, sendable_operators
from ..game import RUN_PROGRESS, roguelike_theme
from .expedition import BLACKFLOW_SCOUT, ERRAND_CHOICE
from .scrap import add_scrap, current_scrap, pioneer_scrap_draw, scrap_progress
from .talents import BLACKFLOW_BEAK, has_life_game_node


class _Errand(ExpeditionNodes):
    """The shared return of sent operators, with what this theme pays for the errand."""

    def return_rewards(self, route, current, inst_id, floor):
        items = roguelike_theme(route.theme_id)["items"]
        return [
            {"id": item_id, "count": count, "type": items[item_id]["type"]}
            for item_id, count in economy("scout.return").items()
        ]


_ERRAND = _Errand()


class ScoutMixin:
    """先行一步 of a Blackflow manager: the errand, and what 喙 adds to any return."""

    def depart_errand(self, current, choice, leave):
        """Resolve /rlv2/expeditionChoice of the errand: leave goes back to the node, an instId sends it."""
        player = current["player"]
        if leave or choice in (None, ""):
            player["pending"] = [self.pending_scene(current, BLACKFLOW_SCOUT)]
            return
        node = self.get_current_node()
        if (
            "realContent" not in node or node["realContent"]["scene"] != BLACKFLOW_SCOUT
            or not isinstance(choice, str) or choice not in sendable_operators(current["troop"])
        ):
            self.response.update(result=1, error="Unavailable Integrated Strategies expedition")
            return
        troop, progress = current["troop"], self.player_data.extra_save.save_obj[RUN_PROGRESS]
        troop["expedition"] = [*troop["expedition"].copy(), choice]
        expedition = progress.setdefault(EXPEDITION_RUN, {})
        floor = self.logical_floor(player["cursor"]["zone"])
        entry = {"charInstId": choice, "floor": floor, "nodeId": node["index"]}
        expedition["away"] = [*(expedition["away"].copy() if "away" in expedition else ()), entry]
        self.record_node_fact("expedition_depart", charInstId=choice)
        next_scene = roguelike_theme(self.theme_id)["choices"][ERRAND_CHOICE]["nextSceneId"]
        player["pending"] = [self.pending_scene(current, next_scene)]

    def return_errands(self, current):
        """On a new zone: bring back the operators sent on the errand from an earlier floor."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if EXPEDITION_RUN not in progress:
            return
        sent = len(progress[EXPEDITION_RUN]["away"].copy())
        # PRTS: the second floor IV of 追忆 counts as a new floor.
        _ERRAND.return_expeditions(self, current, everyone=self.in_memory())
        for _ in range(sent - len(progress[EXPEDITION_RUN]["away"].copy())):
            if part := self.beak_part(current):
                report = current["troop"]["expeditionReturn"]
                report["rewards"] = [*report["rewards"].copy(), part]

    def beak_part(self, current):
        """Put the part which 喙 adds to a return into the box; None without it."""
        run = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        scrap = current_scrap(self.player_data)
        if scrap is None or not has_life_game_node(run, BLACKFLOW_BEAK):
            return None
        progress = scrap_progress(self.player_data)
        scrap_id = pioneer_scrap_draw(
            "first_step", f"{run['map_seed']}:{progress['nextNumber']}:beak", start=current["game"]["start"],
        )
        return {"id": scrap_id, "count": 1, "instId": add_scrap(scrap, progress, scrap_id)}

    def cure_returned(self, current, inst_id):
        """The shared return asks this; this theme cures nobody."""
        return False

    def errand_unconfirmed(self):
        return EXPEDITION_UNCONFIRMED in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})

    def confirm_errand(self):
        if self.errand_unconfirmed():
            del self.player_data.extra_save.save_obj[RUN_PROGRESS][EXPEDITION_UNCONFIRMED]
