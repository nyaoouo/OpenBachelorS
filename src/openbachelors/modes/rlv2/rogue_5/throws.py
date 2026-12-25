"""rogue_5 岁的界园志异: 投钱 on every floor entered and on the way back from 岁兽残识.

The client opens a draw page only while a zone is entered, so the throw of the way back is settled at once.
"""
from ..game import RUN_PROGRESS, opening_roguelike_pending
from .copper import confirm_yan_draw, initialize_yan_squad_copper, put_back_yan_copper, yan_draw_event
from .stash import STASH_STATE


# In the stash state: the pending draw is a throw of this route, and the zone of the last confirmed one.
FLOOR_THROW = "floorThrow"
THROW_CONFIRMED = "throwConfirmed"


class YanThrowRoute:
    def yan_new_throw(self, current, moment):
        """Put the thrown coins back; returns the draw of new ones."""
        if "copper" not in current["module"]:
            initialize_yan_squad_copper(current)
        exchanged = put_back_yan_copper(current)
        self.yan_sync_redraw_cost(current)
        route = self.yan_route()
        if route is not None:
            route["skyEntered"] = False
        key = f"{self.procedural_seed()}:{moment}:{current['player']['cursor']['zone']}"
        event = yan_draw_event(current, key, pop_out=True)
        event["content"]["drawCopper"]["exchangeInfo"] = exchanged
        return event

    def yan_show_throw(self, current):
        """The throw of a new floor, shown before anything else is pending."""
        player = current["player"]
        player["pending"] = [self.yan_new_throw(current, "yan-floor"), *player["pending"].copy()]
        player["state"] = "PENDING"
        self.yan_stash_state()[FLOOR_THROW] = True

    def yan_settle_throw(self, current, event):
        """Take what the thrown coins give; returns the items."""
        keys = event["content"]["drawCopper"]["copper"].copy()
        gained = confirm_yan_draw(current, event, "NORMAL")
        self.yan_sync_redraw_cost(current)
        self.record_node_fact("yan_copper_draw", copper=keys)
        for reward in gained:
            self.yan_record_item("item_gain", reward["id"], reward["count"], "yan_copper")
        return gained

    def yan_throw_if_back(self, action):
        """Run a request which may leave 岁兽残识; a way back on the same floor throws anew."""
        route = self.yan_route()
        if route is None or not route["skyEntered"]:
            return action()
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        zone = cursor["zone"]
        result = action()
        if not route["skyEntered"] and cursor["zone"] == zone:
            current = self.player_data["rlv2"]["current"]
            gained = self.yan_settle_throw(current, self.yan_new_throw(current, "yan-return"))
            self.response["items"] = [*self.response.get("items", ()), *gained]
        return result

    def rlv2_shopAction(self):
        return self.yan_throw_if_back(super().rlv2_shopAction)

    def rlv2_moveTo(self):
        return self.yan_throw_if_back(super().rlv2_moveTo)

    def rlv2_selectChoice(self):
        return self.yan_throw_if_back(super().rlv2_selectChoice)

    def rlv2_moveAndBattleStart(self):
        result = self.yan_throw_if_back(super().rlv2_moveAndBattleStart)
        if self.replay_delta is not None:
            # The lost reply may have held a throw.
            self.replay_entry_grants(self.player_data["rlv2"]["current"])
        return result

    def rlv2_finishEvent(self):
        entered = super().rlv2_finishEvent()
        if entered and self.procedural_seed() is not None:
            self.yan_show_throw(self.player_data["rlv2"]["current"])
        return entered

    def leave_node(self, *, advance_floor=False):
        cursor = self.player_data["rlv2"]["current"]["player"]["cursor"]
        previous_zone = cursor["zone"]
        super().leave_node(advance_floor=advance_floor)
        if self.procedural_seed() is not None and cursor["zone"] != previous_zone:
            self.yan_show_throw(self.player_data["rlv2"]["current"])

    def rlv2_confirmYanSkyDraw(self):
        if self.procedural_seed() is None:
            return super().rlv2_confirmYanSkyDraw()
        current = self.player_data["rlv2"]["current"]
        state = self.yan_stash_state()
        zone = current["player"]["cursor"]["zone"]
        pending = opening_roguelike_pending(current, "DRAW_COPPER")
        if pending is None and state.get(THROW_CONFIRMED) == zone:
            return self.yan_replay_state(current, grants=True)
        if pending is None or FLOOR_THROW not in state:
            return super().rlv2_confirmYanSkyDraw()
        del state[FLOOR_THROW]
        state[THROW_CONFIRMED] = zone
        self.response["items"] = self.yan_settle_throw(current, pending)
        self.yan_close_copper_event(current)

    def yan_restore_pending(self):
        """A floor throw waits for its confirmation; the older repairs would read it as a draw of the Sky."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if STASH_STATE not in progress or FLOOR_THROW not in progress[STASH_STATE]:
            super().yan_restore_pending()
