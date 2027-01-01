"""The gifts of a new floor in player.zoneReward, which the client shows in windows once the squad may move."""
from contextlib import contextmanager

from .game import roguelike_theme


SHOWN = "zoneReward"


class FloorWindowRoute:
    """A theme pays what a new floor brings inside `shown_on_arrival`."""

    def window_stock(self, current):
        """{item type with a window in this theme: {instance id: item id}} of what the run holds."""
        items = roguelike_theme(self.theme_id)["items"]
        held = ((slot, relic["id"]) for slot, relic in current["inventory"]["relic"])
        return {"RELIC": {slot: item_id for slot, item_id in held if items[item_id]["type"] == "RELIC"}}

    @contextmanager
    def shown_on_arrival(self, current):
        held = self.window_stock(current)
        yield
        player = current["player"]
        for kind, stock in self.window_stock(current).items():
            gained = [
                {"id": item_id, "count": 1, "instId": slot} for slot, item_id in stock.items() if slot not in held[kind]
            ]
            if not gained:
                continue
            if SHOWN not in player:
                player[SHOWN] = {}
            player[SHOWN][kind] = [*(player[SHOWN][kind].copy() if kind in player[SHOWN] else ()), *gained]

    def drop_windows(self, current):
        """The next floor does not show what the last one brought."""
        if SHOWN in current["player"]:
            for kind in current["player"][SHOWN].copy():
                del current["player"][SHOWN][kind]

    def rlv2_confirmZoneReward(self):
        shown = self.player_data["rlv2"]["current"]["player"]
        kind = self.request_json.get("itemType")
        if SHOWN in shown and kind in shown[SHOWN]:
            del shown[SHOWN][kind]
