"""rogue_4 萨卡兹的无终奇语: 魂灵之谜, the relics which act in 诡谲断章 only."""
from random import Random

from ..game import record_roguelike_fact, roguelike_theme


# The client leaves a relic with a negative layer out of the battle.
IN_PORTAL, OUT_OF_PORTAL = 0, -1
# The table writes the marker of 预示之谜 with a trailing blank.
MARKER = "portal_only"


def is_riddle(theme, item_id):
    return item_id in theme["items"] and theme["items"][item_id]["subType"] == "SECRET"


def unowned(theme, inventory):
    held = {relic["id"] for _, relic in inventory["relic"]}
    return [
        item_id for item_id, item in theme["items"]
        if item["type"] == "RELIC" and item["subType"] == "SECRET" and item_id not in held
    ]


def earn_bonus(theme, inventory, item_id):
    """What the held 魂灵之谜 add to this battle earning inside 诡谲断章."""
    return sum(
        fields["up"]["value"]
        for _, relic in inventory["relic"] if is_riddle(theme, relic["id"])
        for _, buff in theme["relics"][relic["id"]]["buffs"] if buff["key"] == "up_reward"
        if (fields := {field["key"].strip(): field for _, field in buff["blackboard"]})["id"]["valueStr"] == item_id
        and MARKER in fields
    )


class RiddleMixin:
    """What a rogue_4 run does for 魂灵之谜."""

    def in_side_floor(self, current):
        zones, key = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
        portals = roguelike_theme(self.theme_id)["gameConst"]["portalZones"].copy()
        return key in zones and zones[key]["id"] in portals

    def grant_riddle(self, current):
        """PRTS: entering 诡谲断章 gives a random 魂灵之谜 the run does not hold."""
        theme = roguelike_theme(self.theme_id)
        if not (pool := unowned(theme, current["inventory"])):
            return
        cursor = current["player"]["cursor"]
        item_id = Random(f"{self.procedural_seed()}:riddle:{cursor['zone']}:{len(pool)}").choice(pool)
        self.add_run_relic(item_id)
        record_roguelike_fact(self.player_data, "item_gain", itemId=item_id, count=1, source="portal")

    def sync_riddles(self, current):
        """After the run came to another zone: switch the held 魂灵之谜 on or off for its battles."""
        theme = roguelike_theme(self.theme_id)
        layer = IN_PORTAL if self.in_side_floor(current) else OUT_OF_PORTAL
        for _, relic in current["inventory"]["relic"]:
            if is_riddle(theme, relic["id"]) and ("layer" not in relic or relic["layer"] != layer):
                relic["layer"] = layer

    def riddle_earn(self, current):
        """The battle pay rule of the held 魂灵之谜, or None."""
        theme, inventory = roguelike_theme(self.theme_id), current["inventory"]
        gold = earn_bonus(theme, inventory, theme["gameConst"]["goldItemId"])
        experience = earn_bonus(theme, inventory, theme["gameConst"]["expItemId"])
        if not (gold or experience) or not self.in_side_floor(current):
            return None
        return lambda game, held, stage_id: lambda exp, ingots: (
            int(exp * (1 + experience) + 1e-4), int(ingots * (1 + gold) + 0.5),
        )
