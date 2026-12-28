"""rogue_2 水月与深蓝之树: relics which take the 排异反应 from one operator when they are gained."""
from ..game import roguelike_pending, roguelike_theme
from .mutation import affected_chars, suppress


PURIFY_TICKET = "rogue_2_custom_ticket_purify"


def purifies(theme, relic_id):
    if relic_id not in theme["relics"]:
        return False
    rows = (row for _, buff in theme["relics"][relic_id]["buffs"] for _, row in buff["blackboard"])
    return any(row["valueStr"] == PURIFY_TICKET for row in rows)


class PurifyRoute:
    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.procedural_seed() is not None and purifies(roguelike_theme(self.theme_id), item_id):
            if affected_chars(self.player_data["rlv2"]["current"]):
                self.add_run_ticket(PURIFY_TICKET, "relic")
        return slot

    def open_run_ticket(self, ticket_id):
        """surface_new_tickets opens the choice over the event or commission result."""
        current = self.player_data["rlv2"]["current"]
        ticket = current["inventory"]["recruit"][ticket_id]
        if ticket["id"] != PURIFY_TICKET:
            return super().open_run_ticket(ticket_id)
        ticket["list"] = [
            {**current["troop"]["chars"][inst].copy(), "instId": str(i), "troopInstId": int(inst)}
            for i, inst in enumerate(affected_chars(current))
        ]
        ticket["state"] = 1
        return {
            "index": f"recruit_{ticket_id}", "type": "RECRUIT", "content": {"recruit": {"ticket": ticket_id}},
        }

    def rlv2_recruitChar(self):
        current = self.player_data["rlv2"]["current"]
        slot = str(self.request_json["ticketIndex"])
        tickets = current["inventory"]["recruit"]
        if slot not in tickets or tickets[slot]["id"] != PURIFY_TICKET:
            return super().rlv2_recruitChar()
        ticket = tickets[slot]
        if ticket["state"] == 2:
            if ticket["result"] is not None:
                self.response["chars"] = [ticket["result"].copy()]
            return
        pending = roguelike_pending(current, "RECRUIT")
        index = int(self.request_json["optionId"])
        if (
            pending is None or pending["content"]["recruit"]["ticket"] != slot
            or not 0 <= index < len(ticket["list"])
        ):
            return self.unavailable_theme_action()
        inst = str(ticket["list"][index]["troopInstId"])
        if inst not in affected_chars(current):
            return self.unavailable_theme_action()
        suppress(current, inst)
        actor = current["troop"]["chars"][inst].copy()
        ticket["state"] = 2
        ticket["list"] = []
        ticket["result"] = actor
        self.response["chars"] = [actor]
        player = current["player"]
        player["pending"] = player["pending"].copy()[1:]
        if not len(player["pending"]):
            player["state"] = "WAIT_MOVE"
