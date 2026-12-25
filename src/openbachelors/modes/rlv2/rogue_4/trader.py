"""rogue_4 萨卡兹的无终奇语: 驮兽旅行家, who travels with the run while it holds 牧驮人的摇铃."""
from ..battle_report import report_stats, unit_deaths
from ..game import roguelike_theme
from ..relic_gifts import zone_rows
from .incidents import BELL


TRADER = "trap_764_skzshp"
LEAVING = "zone_into_cost"
# Field of current.player: {zone id: what he left}.
FAREWELL = "traderReturn"
# The client leaves a relic with a negative layer out of the battle.
OUT_OF_BATTLE = -1


def travelling(current):
    """The slots of the relic while the trader is with the run."""
    return [
        slot for slot, relic in current["inventory"]["relic"]
        if relic["id"] == BELL and not ("used" in relic and relic["used"])
    ]


class TraderMixin:
    """What a rogue_4 run does for 驮兽旅行家; the client puts him into the battles by the relic."""

    def trader_leaves(self, current, zone_id, rewards):
        """On the floor the relic names he goes and leaves `rewards`; PRTS: the relic stays in the bag."""
        theme = roguelike_theme(self.theme_id)
        if any(item_id == BELL for item_id, _ in zone_rows(theme, current["inventory"], LEAVING, zone_id)):
            for slot in travelling(current):
                relic = current["inventory"]["relic"][slot]
                relic["used"], relic["layer"] = True, OUT_OF_BATTLE
            current["player"][FAREWELL] = {zone_id: [
                {"id": reward["id"], "count": reward["count"], "instId": reward.get("instId", "")}
                for reward in rewards
            ]}

    def rlv2_confirmTraderReturn(self):
        """The player closed the page of his farewell; the client opens it while there is an entry."""
        player = self.player_data["rlv2"]["current"]["player"]
        for zone_id in list(player[FAREWELL].copy()) if FAREWELL in player else ():
            del player[FAREWELL][zone_id]

    def battle_facts(self, current, progress, stage_id, *, won, remaining_hp, report_id):
        """PRTS: the relic is lost when the trader dies."""
        stats = report_stats(self.player_data, self.request_json, stage_id, won)
        if unit_deaths(stats, TRADER):
            for slot in travelling(current):
                del current["inventory"]["relic"][slot]
        return super().battle_facts(
            current, progress, stage_id, won=won, remaining_hp=remaining_hp, report_id=report_id,
        )
