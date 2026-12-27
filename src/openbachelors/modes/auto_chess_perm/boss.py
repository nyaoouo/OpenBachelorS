"""act3autochess 卫戍协议:规程: the leader rounds, which the client plays in lockstep with the server's steps."""

from . import rounds, wire
from .effects import Fight
from .state import common_table, rules, season_table
from .wire import GameState


GROUP = 1  # BossPlayerGroup
# AutoChessBattleStepActionOperate: what the client reports, and what the steps tell it.
ENEMY_KILLED, ENEMY_ESCAPED, COST_BOSS_HP, SUMMONED_ENEMY_ESCAPED, ADD_BOND_LAYER = 1, 2, 3, 4, 12
ENEMY_FINISHED, BOSS_STATE_CHANGED, BATTLE_STATE_CHANGED, BOSS_DAMAGE_STATS = 7, 8, 9, 20
# The client starts to play at this step (AutoChessStepModeManager.m_ignoredSeqNum).
FIRST_STEP = 40
STEPS_PER_UPDATE = 10


def _boss_id(run):
    return run["bossId"] if run["game"]["round"] == run["rounds"] else run["hiddenBossId"]


def _boss_hp(run):
    return season_table()["bossInfoDict"][_boss_id(run)]["bloodDataDict"][run["modeId"]]


def _seconds():
    """The countdown of a leader round; hit points are lost each second after it."""
    return rules()["roundSeconds"][-1]


def _start(run, timestamp):
    # The countdown shown ends bossTurnHpReduceTime before forceEndTs.
    overtime = common_table()["turnInfoDataDict"][run["modeId"]][str(run["game"]["round"])]["bossTurnHpReduceTime"]
    wait = int(FIRST_STEP * rules()["bossStepSeconds"])
    run["game"].update(
        state=GameState.BOSS_BATTLE, selfBattle=rounds.enemy_rows(run),
        forceEndTs=timestamp + wait + _seconds() + overtime,
    )


def _round_info(run):
    return {"bossRound": {
        "isHidden": run["game"]["round"] > run["rounds"], "bossId": _boss_id(run), "hp": run["game"]["hp"],
        "groups": [{"group": GROUP, "players": [wire.OWN_INDEX]}],
    }}


def _status(run):
    enemies = run["game"]["selfBattle"]
    return _round_info(run) | {"bossBattle": {
        # The leader comes from the level file and counts as one more enemy.
        "group": GROUP, "bossHp": _boss_hp(run), "enemyCount": sum(len(row["instIds"]) for row in enemies) + 1,
        "enemies": [{"group": GROUP, **row} for row in enemies],
    }}


def _receive(run, message_id, body, timestamp):
    if message_id == wire.LAYERS_ADDED:
        rounds.add_reported_layers(run, body["layers"])


class BossFight:
    """A leader round in memory: the client reports damage and enemies, the steps carry the results."""

    KEPT = ("hp", "boss_hp", "killed", "escaped", "layers", "damage", "steps", "actions", "costs")

    def __init__(self, run):
        game = run["game"]
        self.pieces = {char["instId"]: char["chessIdentifier"] for char in game["chars"]}
        self.enemies = {inst_id for row in game["selfBattle"] for inst_id in row["instIds"]}
        self.hp, self.boss_hp = game["hp"], _boss_hp(run)
        self.killed, self.escaped, self.layers, self.damage = set(), set(), [], {}
        self.steps, self.actions, self.costs = [], [], []
        pause = rules()["bossStepSeconds"]
        self.duration, self.second = round(pause * 1000), round(1 / pause)
        self.last_step = FIRST_STEP + _seconds() * self.second

    @property
    def over(self):
        """Lost at 0 hit points; won when the leader fell and all enemies are done or the time is up."""
        ended = self.hp <= 0 or self.boss_hp <= 0 and (
            self.enemies <= self.killed | self.escaped or len(self.steps) >= self.last_step
        )
        # The client is told of the end by one more step.
        return ended and not self.actions and not self.costs

    def step(self):
        """The next step of the client, with what happened since the last one."""
        number = len(self.steps)
        if number > self.last_step and (number - self.last_step) % self.second == 0 and self.boss_hp > 0:
            self._lose_hp()
        if self.costs:
            self.actions.append(_action(BOSS_STATE_CHANGED, self.boss_hp, GROUP, *self.costs))
            self.costs = []
        if number % STEPS_PER_UPDATE == 0 and self.damage:
            ranking = sorted(self.damage.items(), key=lambda row: -row[1])
            self.actions.append(_action(
                BOSS_DAMAGE_STATS, *(value for row in ranking for value in (wire.OWN_INDEX, *row)),
            ))
        step = {"seq": number, "duration": self.duration, "actions": self.actions}
        self.actions = []
        self.steps.append(step)
        return [(wire.STEP, step)]

    def receive(self, message_id, body):
        """Take a report of the client, or send again the steps from the one it asks for."""
        if message_id == wire.HISTORY:
            return [(wire.HISTORY_STEPS, {"steps": self.steps[body["seq"]:]})]
        if message_id != wire.ACTIONS:
            return []
        # After a new connection the client counts from the first step again, but fights on and repeats no report.
        for action in body["actions"]:
            self._report(action["kind"], action["params"], body["seq"])
        return []

    def _report(self, kind, params, seq):
        if kind == COST_BOSS_HP:
            damage, attacker = params[:2]
            self.boss_hp = max(self.boss_hp - damage, 0)
            # The client gives the leader its health back when a cost is not acknowledged by its step.
            self.costs.append(seq)
            if attacker in self.pieces:
                piece = self.pieces[attacker]
                self.damage[piece] = self.damage.get(piece, 0) + damage
            self._tell_state()
        elif kind == ENEMY_KILLED:
            self._finish_enemy(self.killed, params[0])
        elif kind in (ENEMY_ESCAPED, SUMMONED_ENEMY_ESCAPED) and params[0] not in self.escaped:
            self._lose_hp()
            self._finish_enemy(self.escaped, params[0])
        elif kind == ADD_BOND_LAYER:
            _, bond, temporary, added, _ = params
            self.layers.append({"identifier": bond, "added": added, "isTemp": bool(temporary)})

    def _finish_enemy(self, done, inst_id):
        done.add(inst_id)
        self.actions.append(_action(ENEMY_FINISHED, inst_id))
        self._tell_state()

    def _lose_hp(self):
        self.hp = max(self.hp - 1, 0)
        self._tell_state()

    def _tell_state(self):
        self.actions = [action for action in self.actions if action["kind"] != BATTLE_STATE_CHANGED]
        done = len(self.enemies & (self.killed | self.escaped)) + (self.boss_hp <= 0)
        self.actions.append(_action(BATTLE_STATE_CHANGED, self.hp, done))


def _action(kind, *params):
    return {"kind": kind, "params": list(params)}


def _finish(run, fight, timestamp):
    game, health = run["game"], _boss_hp(run)
    rounds.add_reported_layers(run, fight.layers)
    rounds.pay_kills(run, fight.killed)
    game["stats"]["kills"] += fight.boss_hp <= 0
    game["stats"]["bossDamage"] = max(
        game["stats"].get("bossDamage", 0), (health - fight.boss_hp) * 100 // health,
    )
    # `end_fight` takes off what the last result shows, 10 at most; more is taken off here.
    left = min(game["hp"] - fight.hp, season_table()["constData"]["costPlayerHpLimit"])
    game["hp"] = fight.hp + left
    if game["round"] == run["rounds"]:
        # The settlement asks for it; the hidden round may cost the rest.
        game["kept"]["clearHp"] = fight.hp
    rounds.end_fight(run, left, timestamp)


ENTRIES = (Fight(
    id="BOSS_BATTLE", start=_start, preview=_round_info, status=_status, receive=_receive, live=BossFight,
    finish=_finish,
),)
