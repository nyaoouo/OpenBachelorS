"""act1arkhub 奇象巡展: duels against the staff. The client fights and reports, this keeps rounds, clocks and results."""

from collections import Counter
from dataclasses import dataclass, field
import random
import secrets

from ...util.const_json_loader import const_json_loader
from . import bag, item, story
from .wire import fields, lists, message


DUELS = "data/act1arkhub_duels.json"
LOADING, PREPARE, BATTLE, SETTLE = 1, 2, 3, 5
SEED = 1 << 31


@dataclass
class Duel:
    battle: int
    rules: dict
    uid: str
    player: bytes
    squad: list[int]
    # staff member and strategy
    opponents: list[tuple[int, str]]
    id: str = field(default_factory=lambda: secrets.token_hex(8))
    number: int = field(default_factory=lambda: random.randrange(1, SEED))
    seed: int = field(default_factory=lambda: random.randrange(1, SEED))
    stage_id: str = ""
    phase: int = LOADING
    end: int = 0
    placed: list[bytes] = field(default_factory=list)
    used: dict[str, list[int]] = field(default_factory=dict)
    # winner and placed creatures of each round
    rounds: list[tuple[str, dict[str, list[int]]]] = field(default_factory=list)
    settlement: bytes | None = None

    def joined(self):
        info = message(
            self.phase, len(self.rounds), self.end, self.seed, [self.player], [message(*each) for each in self.opponents],
        )
        return message(self.id, self.stage_id, self.number, self.rules["modeNumId"], info)

    def stage(self):
        """The message about the present stage; rounds count from 0 and the last stage names their number."""
        used = dict(self.used)
        if self.phase == BATTLE and self.placed:
            used.setdefault(self.uid, [])
        battles = [
            message(uid, message(self.placed if uid == self.uid and self.phase == BATTLE else [], ids))
            for uid, ids in used.items()
        ]
        settlement = self.settlement or (message(0, None, None, self._past()) if self.rounds else None)
        return message(self.phase, len(self.rounds), self.end, self.seed, battles, settlement)

    def _past(self):
        return [
            message(winner, [message(uid, ids) for uid, ids in creatures.items()]) for winner, creatures in self.rounds
        ]

    def prepare(self, now):
        self.phase, self.end = PREPARE, now + story.dex()["dexConstData"]["deployPhaseTime"]
        self.placed = []

    def place(self, body):
        """The player's choice for the round; True starts the fight."""
        request = lists(body)
        ready, self.placed = request.get(2, [0])[0], request.get(3, [])
        return ready, message([message(self.uid, ready, self.placed)])

    def fight(self, now):
        self.phase, self.end = BATTLE, now + story.dex()["dexConstData"]["battlePhaseTimeMax"]

    def report(self, body):
        """Note the result of the present round; the uid of the winner once the duel is decided, None for a repeat."""
        request = lists(body)
        if self.phase != BATTLE or request.get(2, [0])[0] != len(self.rounds):
            return None
        creatures = {}
        for entry in map(fields, request.get(4, ())):
            uid = entry[1].decode()
            creatures[uid] = [fields(each).get(1, 0) for each in lists(entry.get(2, b"")).get(1, ())]
            self.used[uid] = self.used.get(uid, []) + creatures[uid]
        # Field 3 is left out when the player does not win: an empty string in protobuf.
        winner = request[3][0].decode() if 3 in request else str(self.opponents[0][0])
        self.rounds.append((winner, creatures))
        (leader, wins), = Counter(winner for winner, _ in self.rounds).most_common(1)
        most = self.rules["maxRoundNumber"]
        return leader if wins > most // 2 or len(self.rounds) == most else ""

    def settle(self, winner, rewards):
        self.phase = SETTLE
        rewards = [message(number, count) for number, count in rewards.items()]
        self.settlement = message(int(winner == self.uid), winner, rewards, self._past())


def _strategy(npc):
    group = story.dex()["npcDuelStrategyData"][story.dex()["npcInfoData"][str(npc)]["strategyGroupId"]]
    rows = {key: row["weight"] for key, row in group}
    return random.choices(list(rows), list(rows.values()))[0]


def _battle(request):
    """The staff duel asked for. Nobody else is here to match, so a match is held against the staff by the same rules."""
    dex = story.dex()
    if 3 in request:
        return request[3]
    kind = next(mode["modeType"] for _, mode in dex["modeData"] if mode["modeNumId"] == request[1])
    return next(int(key) for key, row in dex["npcBattleParamData"] if dex["modeData"][row["modeId"]]["modeType"] == kind)


def join(progress, body, card):
    """A duel for the chosen squad; `card` is the player with room for the squad."""
    request, dex = fields(fields(body)[1]), story.dex()
    battle = _battle(request)
    squad = [number for _, number in sorted(progress["squads"].get(str(request.get(4, 0)), {}).items())]
    if not squad:
        return None
    rules = dex["modeData"][dex["npcBattleParamData"][str(battle)]["modeId"]]
    fixed = const_json_loader[DUELS]["opponents"]
    if str(battle) in fixed:
        staff = [fixed[str(battle)]]
    else:
        staff = random.sample([row["npcId"] for _, row in dex["npcInfoData"] if row["npcProb"]], rules["battleNpcCount"])
    return Duel(
        battle, rules, card[0], message(*card[:8], bag.briefs(progress, squad), card[8]), squad,
        [(npc, _strategy(npc)) for npc in staff], stage_id=random.choice(rules["stageIds"].copy()),
    )


def finish(progress, duel, winner, left=False):
    """Settle a duel; one the player left pays nothing. Returns what changed and the species that won."""
    rules, won, change = const_json_loader[DUELS], winner == duel.uid, {}
    rewards = {} if left else {story.COIN: rules["reward"]["win" if won else "lose"]}
    templates = []
    if won:
        if random.random() < rules["reward"]["itemChance"]:
            rewards[item.drop()] = 1
        placed = {number for _, creatures in duel.rounds for number in creatures.get(duel.uid, ())}
        templates = sorted({progress["creatures"][str(number)][0] for number in placed & set(duel.squad)})
        for template in templates:
            progress["collection"][str(template)][2] += 1
    if not left:
        progress["counts"]["duels"] += 1
        change["items"] = story.grant(progress, rewards)
        first = story.first_duel(duel.battle)
        if first and (won or duel.battle in rules["practice"].copy()):
            change["vars"] = story.advance(progress, first[0], first[1]["operationId"])
            if change["vars"] and "awardId" in first[1]["operationParams"]:
                change.update(story.award(progress, first[1]["operationParams"]["awardId"]))
    duel.settle(winner, rewards)
    return change, templates
