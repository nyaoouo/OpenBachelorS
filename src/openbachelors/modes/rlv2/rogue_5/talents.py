"""rogue_5 岁的界园志异: the development talents with play of their own."""
from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....util.const_json_loader import const_json_loader
from ..challenge_map import REST
from ..game import RUN_PROGRESS, record_roguelike_fact
from ..meta import RUN_TALENTS, roguelike_talent_ids
from ..side_route import add_side_route
from .copper import DIVINATION_KIT, grant_divination_kit
from .rules import PORTAL, STASH_NODE


THEME = "rogue_5"
SHOP_TALENT = "rogue_5_difficulty_2"
SKY_CANDLE_TALENT = "rogue_5_outbuff_30"
PATH_TALENT = "rogue_5_outbuff_49"
REST_KIT_TALENT = "rogue_5_outbuff_51"
REST_KITS = 2
# Ingots each talent puts in the bank when a run reaches an ending, by the talent's own text.
BANK_TALENTS = (("rogue_5_outbuff_21", 5), ("rogue_5_outbuff_51", 15))
# Run progress: the ingots a relic put aside for the bank when the ending was won.
BANK_SHARE = "yanBankShare"


def ending_paid(extra, progress, ending):
    """The bank talents and relics credit the bank; only manual investments count toward TOTAL_SUM."""
    unlocked = progress["buff"]["unlocked"]
    amount = sum(value for talent, value in BANK_TALENTS if talent in unlocked and unlocked[talent])
    amount += extra[RUN_PROGRESS].get(BANK_SHARE, 0) if RUN_PROGRESS in extra else 0
    if not amount:
        return
    bank = progress["bank"]
    limit = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][THEME]["gameConst"]["bankMaxGold"]
    if bank["current"] < limit:
        bank["current"] = min(limit, bank["current"] + amount)
        bank["record"] = max(bank["record"], bank["current"])


def open_vertical_paths(route, zone, node):
    """Join a node to its neighbours above and below."""
    boss = route.get_node_type_int(THEME, route.NodeType.BOSS_BATTLE)
    x, y = node["pos"]["x"], node["pos"]["y"]
    rows = [
        other["pos"]["y"] for other in zone["nodes"].copy().values()
        if other["pos"]["x"] == x and other["type"] != boss and "zone_end" not in other
    ]
    below = max((row for row in rows if row < y), default=None)
    above = min((row for row in rows if row > y), default=None)
    for row in (below, above):
        if row is not None:
            add_side_route(zone, route.get_node_idx, x, y, row)


class TalentRoute:
    def has_talent(self, talent_id):
        game = self.player_data["rlv2"]["current"]["game"]
        return talent_id in roguelike_talent_ids(self.player_data, THEME, game)

    def sky_talent_candles(self):
        """秉烛篇: the candle of the first way into 岁兽残识."""
        return int(self.has_talent(SKY_CANDLE_TALENT))

    def start_run(self, rlv2_obj, progress, detail, recruit_groups):
        super().start_run(rlv2_obj, progress, detail, recruit_groups)
        talents = self.player_data.extra_save.save_obj[RUN_TALENTS]
        if "display_divinationkit" in talents:
            grant_divination_kit(rlv2_obj, talents["display_divinationkit"])

    def shop_relic_slots(self):
        return super().shop_relic_slots() + (2 if self.has_talent(SHOP_TALENT) else 0)

    def place_side_routes(self, zone, floor):
        """曲径篇 opens the vertical paths of the 指点迷津 and 误入奇境 nodes."""
        super().place_side_routes(zone, floor)
        if not self.has_talent(PATH_TALENT):
            return
        for node in list(zone["nodes"].values()):
            content = node["realContent"] if "realContent" in node else {}
            if node["type"] == STASH_NODE or ("scene" in content and content["scene"] == PORTAL):
                open_vertical_paths(self, zone, node)

    def settle_sky_draw(self, current, route, pending):
        """秉烛篇 adds a candle when the run enters the Sky for the first time."""
        super().settle_sky_draw(current, route, pending)
        if "skyEntry" not in route:
            route["skyEntry"] = True
            route["embers"] += self.has_talent(SKY_CANDLE_TALENT)

    def rlv2_moveTo(self):
        super().rlv2_moveTo()
        if self.replay_delta is not None or self.response.get("result") == 1 or self.procedural_seed() is None:
            return
        node = self.get_current_node()
        if node["type"] != REST or not self.has_talent(REST_KIT_TALENT):
            return
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        paid = progress.setdefault("yanRestKits", [])
        key = f"{current['player']['cursor']['zone']}:{node['index']}"
        if key in paid:
            return
        paid.append(key)
        grant_divination_kit(current, REST_KITS)
        record_roguelike_fact(
            self.player_data, "item_gain", itemId=DIVINATION_KIT, count=REST_KITS, source="talent",
        )
