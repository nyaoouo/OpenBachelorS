"""act1sandbox 沙中之火: the saved state of a run and its rules of days, blocks and results."""
from copy import deepcopy

from ....const.filepath import SANDBOX_PERM_TABLE
from ....push_message import toast
from ....util.const_json_loader import const_json_loader
from ....util.run_random import restart_mode
from ...run_economy import economy
from ..sandbox_1.layout import DAY, fill_layouts, renew_blocks
from ..topics import _fill_missing
from .goods import PREFIX, gain
from .map import OPEN, draw
from .parts import PARTS
from .table import SHOP_COIN, TEMPLATE, TOPIC, topic_data, trap_limits


RUN = "opening_act1sandbox"
INACTIVE, ACTIVE, SETTLED = 0, 1, 2
VERSION = 4
# Lines of the score and the field of the settlement page each is shown in
LINES = {
    "days": "dayScore", "gathered": "apScore", "blocks": "exploreScore", "dishes": "food", "crafts": "tactical",
    "normalRaids": 0, "eliteRaids": 1, "bossRaids": 2, "keepsakes": "home", "recipes": "home",
}


def error(message):
    return {"result": 1, "error": message}


def told(text):
    """A refusal whose reason the player sees."""
    return toast(text, **error(text))


def initial_theme(detail):
    basic = detail["basicConst"]
    return {
        "status": {"ver": VERSION, "state": INACTIVE, "isRift": False, "isGuide": False, "isChallenge": False, "mode": 1},
        "base": {"baseLv": 1, "trapLimit": trap_limits(detail)},
        "quest": {"pending": [], "complete": []},
        "bag": {"material": {}, "craft": []},
        "bank": {"book": [], "coin": {basic["goldItemId"]: 0, basic["dimensioncoinItemId"]: 0}},
        "tech": {"token": 0, "cent": 0, "unlock": []},
        "archive": {"save": [], "daily": None, "nextLoadTs": 0, "loadTimes": 0, "loadTs": 0},
        "challenge": {
            "status": 0, "unlock": {}, "hasSettleDayDoc": False, "cur": None, "best": None, "last": None, "reward": {},
            "hasEnteredOnce": False,
        },
        "racing": {
            "unlock": False, "token": 0, "bag": {"racer": {}, "cap": 200}, "bagTmp": {"racer": {}, "cap": 100},
        },
        "riftInfo": {
            "isUnlocked": False, "randomRemain": 0, "reserveTimes": {}, "completedDifficultyLevel": {}, "teamLv": 1,
            "fixFinish": [], "reservation": None, "gameInfo": None, "settleInfo": None,
        },
        "collect": {"pending": {"achievement": {}}, "complete": {"achievement": [], "quest": [], "music": []}},
    }


def _season(day):
    """The one season of a run, which the day window counts down: its days up to the boss's."""
    last = economy("run.last_day")
    return {"type": 0, "remain": max(1, last + 1 - day), "total": last}


def _decisions(day):
    return economy("run.decisions")[int(day >= economy("run.last_day"))]


def _renew(target, value, old):
    """Give a saved dictionary the content of `value`, key by key; `old` is what it holds now.

    The client merges a reply into what it has: it loses only a key that is deleted on its own.
    """
    for key, row in value.items():
        if isinstance(row, dict) and key in old and isinstance(old[key], dict):
            _renew(target[key], row, old[key])
        else:
            target[key] = row
    for key in sorted(old.keys() - value.keys()):
        del target[key]


def _dungeon():
    local, (map_id, drawn) = topic_data()["local"], draw()
    nodes, stages, zones = {}, {}, {}
    for key, row in drawn.items():
        near = row["state"] == OPEN
        nodes[key] = {
            "zone": row["zone"], "type": row["type"], "state": row["state"],
            "relate": {"pos": row["pos"], "adj": row["adj"], "depth": row["depth"]},
            "stageId": row["stageId"], "weatherLv": 0,
        }
        stages[key] = {"id": row["stageId"], "state": 0, "view": "", "building": [], "action": []}
        zone = zones.setdefault(row["zone"], {"state": 0, "weather": 0})
        zone["state"] = max(zone["state"], int(near))
    stages[local["homeNode"]].update({"base": [local["homeTrap"].copy()], "animal": []})
    fill_layouts({"stage": {"node": stages}})
    return {
        "game": {"mapId": map_id, "day": 1, "maxDay": 0, "ap": _decisions(1), "maxAp": _decisions(1)},
        "map": {"season": _season(1), "zone": zones, "node": nodes},
        "stage": {"node": stages},
        "enemy": {"enemyRush": {}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {}, "effect": []},
    }


class World:
    """The run of one account; `run` holds what the client does not see."""

    def __init__(self, player_data, timestamp):
        self.player_data, self.timestamp = player_data, timestamp
        self.theme = player_data["sandboxPerm"]["template"][TEMPLATE][TOPIC]
        self.summary = player_data["sandboxPerm"]["summary"][TEMPLATE][TOPIC]
        self.detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][TEMPLATE][TOPIC]
        self.run = player_data.extra_save.save_obj.setdefault(RUN, {})

    @property
    def main(self):
        return self.theme["main"]

    @property
    def day(self):
        return self.main["game"]["day"]

    def _not_running(self):
        if self.theme["status"]["state"] != ACTIVE:
            # The client only closes the settlement page, so the old map stays.
            if "result" in self.run:
                return told("本局演算已结束，请点击左上角返回主页。")
            return error("No run of this Reclamation topic is active")

    def decided(self):
        """The result of a run which a battle has ended and no day has settled yet, else None."""
        if self.theme["status"]["state"] == ACTIVE and "result" in self.run:
            return self.run["result"]

    def refused(self):
        """Why nothing more can be done in this run, as a reply; None while it goes on."""
        if refused := self._not_running():
            return refused
        if self.decided():
            return error("The run is over; the next day settles it")

    def decide(self, result):
        """A battle ended the run; the next day settles it, as the client opens that page only then."""
        self.run["result"] = result
        self.main["game"]["ap"] = 0

    def _tell(self, hook, *args):
        for call in PARTS.hooks(hook):
            call(self, *args)

    def create(self, _request):
        # A settled run is paid; the client may start the next one over its page that was never closed.
        if self.theme["status"]["state"] == ACTIVE:
            return {}
        restart_mode(self.player_data, TOPIC)
        open_recipes = [key for key, row in self.detail["craftItemData"] if row["buildingUnlockDesc"] == "初始解锁"]
        old = self.theme.copy()
        for key, value in {
            **initial_theme(self.detail), "main": _dungeon(),
            "troop": {
                "squad": [{"slots": [], "tools": []} for _ in range(self.detail["basicConst"]["totalSquadCnt"])],
                "food": {}, "usedChar": [],
            },
            "cook": {"drink": 0, "extraDrink": 0, "book": {}, "food": {}},
            "build": {"book": dict.fromkeys(open_recipes, 0), "building": {}, "tactical": {}, "animal": {}},
            "buff": {"rune": {"global": [], "node": {}, "char": {}}},
            "mission": {"squad": []}, "supply": {"unlock": False, "enable": False, "slotCnt": 0, "char": []},
            "shop": {"unlock": False, "day": 0, "slots": []}, "month": {"rushPass": []},
        }.items():
            # 建设之路 and 粗制赤金 are kept from run to run.
            if key in ("tech", "bank"):
                continue
            if isinstance(value, dict) and isinstance(old.get(key), dict):
                _renew(self.theme[key], value, old[key])
            else:
                self.theme[key] = value
        self.theme["status"]["state"] = ACTIVE
        self.theme["status"]["ts"] = self.timestamp
        self.summary["day"] = 1
        self.run.clear()
        gain(self, {PREFIX + key: count for key, count in economy("start.materials").items()})
        self._tell("created")
        return {}

    def discard_ap(self, _request):
        if refused := self._not_running():
            return refused
        self.main["game"]["ap"] = 0
        return {}

    def next_day(self, _request):
        if refused := self._not_running():
            return refused
        game = self.main["game"]
        if game["ap"]:
            return error("Decisions of this day remain")
        # A battle that was broken off stays lost with its decision.
        self.run.pop("battle", None)
        # A decided run is scored on the day of its battle; the new day only turns the page.
        if decided := self.decided():
            self.finish(decided)
        day = game["day"]
        game["day"], game["maxDay"] = day + 1, day
        game["ap"] = game["maxAp"] = _decisions(day + 1)
        self.main["map"]["season"] = _season(day + 1)
        renew_blocks(self.main, (DAY,))
        self.main["report"]["daily"] = {
            "isLoad": False, "fromDay": day, "seasonChange": False, "mission": None, "baseProduct": [],
        }
        self.summary["day"] = day + 1
        if not decided:
            self._tell("day_started")
        return {}

    def points(self):
        """The points of the run by line, before the factor of its result."""
        lines = {"days": economy("score.days")[min(self.day, len(economy("score.days"))) - 1]}
        for score in PARTS.hooks("score"):
            lines.update(score(self))
        return lines

    def finish(self, result):
        """End the run as fail, abort or success and open the settlement page."""
        self.run["result"] = result
        lines, rate = self.points(), economy("score.result")[result]
        total = int(sum(lines.values()) * rate)
        coins = total * economy("score.coin_percent") // 100
        shown = {"dayScore": 0, "apScore": 0, "exploreScore": 0, "food": 0, "tactical": 0, "home": 0}
        raids = {}
        for line, points in lines.items():
            if isinstance(LINES[line], int):
                raids[str(LINES[line])] = [self.run["beaten"][line], points]
            else:
                shown[LINES[line]] += points
        make = {"tactical": shown.pop("tactical"), "food": shown.pop("food")}
        home = {topic_data()["local"]["homeNode"]: shown.pop("home")}
        # The page adds exploration after applying the factor to the other lines.
        other = sum(lines.values()) - shown["exploreScore"]
        shown["exploreScore"] = total - int(other * rate)
        self.main["report"]["settle"] = {
            "score": total, "scoreRatio": str(rate), "techToken": 0, "techCent": 0, "shopCoin": coins,
            "shopCoinMax": False,
            "detail": {**shown, "hasRift": False, "riftScore": 0, "enemyRush": raids, "home": home, "make": make},
        }
        self.theme["status"]["state"] = SETTLED
        inventory = self.player_data["inventory"]
        inventory[SHOP_COIN] = (inventory[SHOP_COIN] if SHOP_COIN in inventory else 0) + coins
        # The home page and the shop read the balance from the shop's record.
        from ..shop import reclamation_wallet

        reclamation_wallet(self.player_data, TOPIC)
        self._tell("ended", result, total)
        return {}

    def _close(self):
        self.theme["status"]["state"] = INACTIVE
        self.summary["day"] = 0

    def settle_day(self, _request):
        """The settlement page is closed; its map stays readable until the next run begins."""
        if self.theme["status"]["state"] == SETTLED:
            self._close()
        return {}

    def settle_game(self, _request):
        """A retreat ends the run with what it reached; a decided run keeps its result."""
        if self.theme["status"]["state"] == ACTIVE:
            self.finish(self.decided() or "abort")
        self._close()
        return {}


def refresh_theme(player_data, topic_id, timestamp):
    theme = player_data["sandboxPerm"]["template"][TEMPLATE][topic_id]
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][TEMPLATE][topic_id]
    if "status" in theme and theme["status"]["ver"] < VERSION:
        # Runs of older versions lack goods, map and notes of the current rules.
        theme["status"] = initial_theme(detail)["status"]
        player_data.extra_save.save_obj.pop(RUN, None)
    _fill_missing(theme, deepcopy(initial_theme(detail)))
    active = theme["status"]["state"] != INACTIVE
    run = player_data.extra_save.save_obj.get(RUN)
    if active and run and "result" not in run and "autoDrink" not in run:
        from .preparation import install_supply

        install_supply(World(player_data, timestamp))
    return {"day": theme["main"]["game"]["day"] if active else 0, "inChallenge": False}
