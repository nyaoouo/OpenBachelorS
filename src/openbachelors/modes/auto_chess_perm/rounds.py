"""act3autochess 卫戍协议:规程: the course of a round: extra choice, rest phase, fight, what follows it."""

import copy
from math import lcm

from ...util.faketime import faketime
from ...util.run_random import weighted_sample
from . import board, effects, pieces, shop, wire
from .state import rules, season_table
from .wire import GameState


# The client shows the end of a rest phase or a team state; nothing happens then.
FAR_SECONDS = 86400
BATTLE_GRACE_SECONDS = 5
# How long a client may still report when the time of a fight is up. What it killed while its connection was gone
# comes only with its report of the end, when no enemy is left.
LATE_REPORT_SECONDS, BREAK_REPORT_SECONDS = 3, 60
EXTRA_CHOICES = 3
# The client draws the enemies of all rounds once, and the operators in play never change: no copy of them is needed.
UNCHANGED = frozenset({"enemies"})


def _battle_row(run, number):
    rows = season_table()["battleDataDict"][run["modeId"]]
    return rows[str(number)][0]


def start_round(run, number, timestamp):
    """Begin a round with its extra choice, or with the rest phase."""
    game = run["game"]
    if number > 1:
        game["upgradePrice"] = max(game["upgradePrice"] - 1, 0)
    game.update(round=number, forceEndTs=timestamp + FAR_SECONDS, ready=None, choice=None, thisRound=new_counts())
    if season_table()["skillInfoDataDict"][game["skill"]["skillId"]]["skillAvailType"] == "ROUND_RESET":
        game["skill"]["usedCount"] = 0
    grow_command(run)
    if _battle_row(run, number)["isSpPrepare"]:
        game["choice"] = _new_choice(run)
    if game["choice"] is None:
        _start_rest(run)
    else:
        game["state"] = GameState.SP_PREPARE


def new_counts():
    """What is counted within a round; an effect may keep its own counts here too."""
    return {"coinCost": 0, "refreshes": 0, "gained": {}}


# Extra choice

def _fits(run, effect_id):
    """An extra is offered when its effects are built and its bonds and enemies belong to the mode."""
    bonds = board.bonds_in_play(run)
    closed = season_table()["modeDataDict"][run["modeId"]]["inactiveEnemyKey"].copy()
    rows = [buff.params for buff in pieces.buffs(effect_id)]
    named = [bond for row in rows for name in ("bond", "bond_list") for bond in row.get(name, "").split(",") if bond]
    return (
        effects.supported(effect_id) and all(bond in bonds for bond in named)
        and not any(row.get("enemy_id") in closed for row in rows)
    )


def _units(run, pool):
    """{effect id or item: weight} of a pool."""
    if "units" in pool:
        return {unit: 1 for unit in pool["units"] if _fits(run, unit)}
    # A tier is drawn by its weight, an item within it by the copies left.
    tiers = {tier: shop.candidates(run, items=True, tier=int(tier)) for tier in pool["itemTiers"]}
    totals = {tier: sum(found.values()) for tier, found in tiers.items() if found}
    whole = lcm(*totals.values())
    drawn = {
        pieces.catalog()[identifier].chess_id: pool["itemTiers"][tier] * count * whole // totals[tier]
        for tier, found in tiers.items() for identifier, count in found.items()
    }
    # Single items beside the tiers, also ones the shop does not sell.
    single = pool["items"].copy() if "items" in pool else {}
    return drawn | {chess_id: weight * whole for chess_id, weight in single.items()}


def _new_choice(run):
    game, rng = run["game"], effects.draws(run, "extra")
    pools = rules()["extraPools"].copy()
    # The order goes by how many extra choices the mode has.
    extras = sum(rows[0]["isSpPrepare"] for _, rows in season_table()["battleDataDict"][run["modeId"]])
    names = rules()["extraOrder"][str(extras)][game["stats"]["choices"]].copy()
    # A pool too small for a choice gives way to the others, until all effects are built.
    for name in weighted_sample(rng, names, len(names)) + [name for name in pools if name not in names]:
        pool, fixed = pools[name], []
        units = _units(run, pool)
        if "always" in pool and pool["always"] in units:
            fixed = [pool["always"]]
            del units[pool["always"]]
        picked = fixed + weighted_sample(rng, units, EXTRA_CHOICES - len(fixed))
        if len(picked) == EXTRA_CHOICES:
            rng.shuffle(picked)
            game["stats"]["choices"] += 1
            return {"id": pool["choiceId"], "units": picked, "picked": -1}
    return None


def pick_extra(run, slot):
    """Take one of the extras and go on to the rest phase; False for a slot that is not there."""
    game = run["game"]
    if game["state"] != GameState.SP_PREPARE or slot >= len(game["choice"]["units"]):
        return False
    unit = game["choice"]["units"][slot]
    game["choice"]["picked"] = slot
    if unit.startswith("chess_"):
        shop.gain(run, pieces.identifier_of(unit))
    else:
        add_extra(run, unit)
    _start_rest(run)
    return True


def add_extra(run, effect_id):
    """Put a chosen effect in force for the rest of the game; its entry may take its row out of game["extras"]."""
    row = {"effectInstId": board.new_inst(run), "effectId": effect_id}
    run["game"]["extras"].append(row)
    board.fire(run, "taken", effects=[one for one in board.in_force(run) if one.extra is row])
    return row


def add_enemies(run, enemy_id, count, coin, *, rounds=1, on_win=False, guarded=False, position=0, group=-1,
                inst_id=None):
    """Add enemies to the next `rounds` fights: `coin` for each one killed, or once for a fight in which nothing got
    through (`on_win`), or for each one that lives, until it is lost (`guarded`). They count as enemies of the round
    and come apart from the others, or instead of its enemies with the action index `group`."""
    run["game"]["effectEnemies"].append({
        "effectInstId": board.new_inst(run) if inst_id is None else inst_id, "enemyId": enemy_id, "count": count,
        "fixedPosition": position, "coin": coin, "rounds": rounds, "onWin": on_win, "guarded": guarded, "group": group,
    })


# Rest phase

def _start_rest(run):
    game = run["game"]
    game["state"] = GameState.PREPARE
    board.fire_traits(run, "SERVER_PREP_START")
    for item in [item for item in game["equips"] if board.wearer(run, item) is None]:
        board.fire(run, "held", effects=board.item_effects(None, item))
    board.fire(run, "prep_start")
    fast = season_table()["modeDataDict"][run["modeId"]]["modeDifficulty"] == "FAST"
    income = rules()["fastIncome" if fast else "income"]
    income = board.fold(run, "income", income[min(game["round"], len(income)) - 1])
    later, game["nextCoin"] = game["nextCoin"], 0
    shop.gain_coins(run, income + later)
    shop.fill(run)
    # From now on goods kept by freezing lie there like new ones.
    shop.freeze(run, False)


def ready(run, timestamp):
    """End the rest phase and begin the fight of the round."""
    game = run["game"]
    if game["state"] != GameState.PREPARE:
        return
    game["ready"] = copy.deepcopy({key: value for key, value in game.items() if key not in UNCHANGED})
    game.update(offers=[], selfChoice=None)
    for row in [row for row in game["chars"] + game["equips"] if row["position"] is None]:
        if "equipInstIds" in row or board.wearer(run, row) is None:
            shop.discard(run, row)
    board.fire_traits(run, "SERVER_PREP_FIN")
    board.fire(run, "prep_fin")
    game["coin"] = board.fold(run, "carry", 0)
    game["goods"] = [good for good in game["goods"] if good["isFrozen"]]
    for bond in board.active_bonds(run):
        game["stats"]["bondFights"][bond] = game["stats"]["bondFights"].get(bond, 0) + 1
    fight_of(run).start(run, timestamp)


def back_to_rest(run, timestamp):
    """Undo a fight that was left: the game is again as it was when the player got ready."""
    game = run["game"]
    if game["ready"] is not None:
        kept = {key: game[key] for key in UNCHANGED}
        before = game["ready"]
        game.clear()
        game.update(before, **kept, forceEndTs=timestamp + FAR_SECONDS)


# The command of the strategy

def load_command(run, effect_id):
    """Give the player a command in its first state."""
    row = season_table()["skillInfoDataDict"][effect_id]
    target = row["unlockParam"].copy()
    run["game"]["skill"] = {
        "skillId": effect_id, "isActive": True, "cost": row["skillCost"], "usedCount": 0,
        "limitedCount": row["skillAvailCount"] if row["skillAvailType"] != "COOLDOWN" else 0, "availableRound": 0,
        "unlockValue": 0, "unlockTarget": int(target[0]) if target else 0,
    }
    board.fire(run, "taken", effects=[one for one in board.in_force(run) if one.effect_id == effect_id])


def growth(run, row):
    """What the next stage of a command counts, None for a command without one; `row` of skillInfoDataDict."""
    game = run["game"]
    return {
        "band_skill_load_by_round": game["round"], "band_skill_load_by_shop_lv": game["shopLevel"],
        "band_skill_load_by_coin_cost": game["stats"]["coinCost"],
    }.get(row["unlockType"])


def grow_command(run):
    """Exchange a command for its next stage once the round, the shop level or the funds spent allow it."""
    game = run["game"]
    while True:
        row = season_table()["skillInfoDataDict"][game["skill"]["skillId"]]
        reached = growth(run, row)
        if reached is None:
            return
        game["skill"]["unlockValue"] = min(reached, game["skill"]["unlockTarget"])
        if reached < game["skill"]["unlockTarget"]:
            return
        load_command(run, row["unlockEffectId"])


def offer_commands(run, choice_id, effect_ids):
    """Let the player exchange the command for one of these; `choice_id` is a SKILL_CHANGE row of
    effectChoiceInfoDict. An offer left open ends with the rest phase."""
    run["game"]["selfChoice"] = {"id": choice_id, "units": effect_ids}


def pick_self_choice(run, slot):
    choice = run["game"]["selfChoice"]
    if choice is not None and 0 <= slot < len(choice["units"]):
        run["game"]["selfChoice"] = None
        if choice.get("personal"):
            add_extra(run, choice["units"][slot])
        else:
            load_command(run, choice["units"][slot])


def use_command(run, params):
    """Use the command on its target and pay for it, if its entries can do anything."""
    game, skill = run["game"], run["game"]["skill"]
    row = season_table()["skillInfoDataDict"][skill["skillId"]]
    target = None
    if row["targetType"] == "COMMON_CHESS":
        # [chess type, instance id]
        target = board.find(game["chars"], params[1])
    elif row["targetType"] == "SHOP_SLOT":
        target = next((good for good in game["goods"] if good["slotId"] == params[0]), None)
    elif row["targetType"] == "MAP_TILE":
        target = params[0]
    if (
        row["skillType"] != "ACTIVE" or skill["cost"] > game["coin"] or skill["availableRound"] > game["round"]
        or 0 < skill["limitedCount"] <= skill["usedCount"] or (game["offers"] and row["isUnusableAtSpecialRecruit"])
        or (target is None and row["targetType"] != "NO_TARGET")
    ):
        return
    own = [effect for effect in board.in_force(run) if effect.effect_id == skill["skillId"]]
    cost = skill["cost"]
    if False in board.fire(run, "use", target, effects=own):
        return
    shop.spend(run, cost)
    skill["usedCount"] += 1
    if row["skillAvailType"] == "COOLDOWN" and row["skillAvailCount"]:
        skill["availableRound"] = game["round"] + row["skillAvailCount"]
    board.fire(run, "used", effects=own)


# Fights

def is_boss_round(run):
    return run["game"]["round"] >= run["rounds"]


def fight_of(run):
    boss = effects.FIGHTS.get("BOSS_BATTLE") if is_boss_round(run) else None
    return boss or effects.FIGHTS.get("BATTLE")


def enemy_rows(run):
    """The enemies of the round with fresh ids, those of effects last, as `SelfBattle` lists them."""
    game, rows = run["game"], []
    replaced = {row["group"] for row in game["effectEnemies"]}
    for row in game["enemies"]:
        if row["round"] == game["round"] and row["actionIndex"] not in replaced:
            first = board.new_inst(run, row["count"])
            rows.append({
                "enemyId": row["enemyKey"], "actionIndex": row["actionIndex"],
                "instIds": list(range(first, first + row["count"])),
            })
    for row in game["effectEnemies"]:
        # A leader round ends with its last enemy, which a guarded one would never be.
        if row["guarded"] and is_boss_round(run):
            continue
        first = board.new_inst(run, row["count"])
        rows.append({
            "enemyId": row["enemyId"], "actionIndex": row["group"], "effectInstId": row["effectInstId"],
            "instIds": list(range(first, first + row["count"])),
        })
    return rows


def battle_end(run, timestamp):
    return timestamp + rules()["roundSeconds"][run["game"]["round"] - 1] + BATTLE_GRACE_SECONDS


def pay_kills(run, killed):
    """Count the ids `killed` and pay for the enemies of effects among them; called once at the end of a fight."""
    game = run["game"]
    # Older games started without the count.
    game["stats"]["kills"] = game["stats"].get("kills", 0) + len(killed)
    sources = {row["effectInstId"]: row for row in game["effectEnemies"] if not row["onWin"]}
    for row in game["selfBattle"]:
        source = sources.get(row.get("effectInstId"))
        if source is None:
            continue
        count = len(killed.intersection(row["instIds"]))
        if source["guarded"]:
            if count:
                source["rounds"] = 1  # lost for good
            count = len(row["instIds"]) - count
        shop.gain_coins(run, source["coin"] * count)


def end_fight(run, left, timestamp):
    """What follows a fight in which `left` enemies were not killed: hit points, effects, the next round or the
    end of the game."""
    game = run["game"]
    game["hpCost"] = min(left, board.constant("costPlayerHpLimit"))
    game["hp"] = max(game["hp"] - game["hpCost"], 0)
    game["streak"] = min(game["streak"], 0) - 1 if left else max(game["streak"], 0) + 1
    for row in game["effectEnemies"]:
        row["rounds"] -= 1
        if row["onWin"] and not left:
            shop.gain_coins(run, row["coin"])
    board.fire_traits(run, "SERVER_BATTLE_FIN")
    board.fire(run, "battle_fin", left)
    game.update(
        tempLayers={}, selfBattle=[],
        effectEnemies=[row for row in game["effectEnemies"] if row["rounds"] > 0],
        specialEffects=[row for row in game["specialEffects"] if not row["once"]],
    )

    number, hidden = game["round"], game["round"] > run["rounds"]
    alive = game["hp"] > 0
    if alive:
        game["stats"]["passed"] = number
    if is_boss_round(run):
        game["bossRecords"].append({
            "bossId": run["hiddenBossId"] if hidden else run["bossId"], "isDead": alive, "isHidden": hidden,
        })
    if hidden or not alive:
        finish(run, False)
    elif number < run["rounds"] or _hidden_round_opens(run):
        start_round(run, number + 1, timestamp)
    else:
        finish(run, True)


def _hidden_round_opens(run):
    game, over = run["game"], rules()["hiddenBossOver"]
    layers = sum(game["layers"].get(bond, 0) for bond in board.active_bonds(run))
    return bool(run["hiddenBossId"]) and layers > over["layers"] and game["hp"] > over["hp"]


def finish(run, won):
    # Once the final leader is beaten the game is won, however the hidden round ends.
    won = won or run["game"]["stats"]["passed"] >= run["rounds"]
    run["game"].update(state=GameState.SETTLE, selfBattle=[], ready=None,
                       settleState=wire.SETTLE_SUCCESS if won else wire.SETTLE_FAILED)


# The ordinary fight, which the client fights alone; it reports the end, but plays on when the time is up

class TimedFight:
    """An ordinary fight in memory: its kills, and whether its time is up."""

    KEPT = ("killed", "late")

    def __init__(self, run):
        self.end, self.late = run["game"]["forceEndTs"], LATE_REPORT_SECONDS
        self.killed, self.over, self.broken = set(), False, False

    def step(self):
        now = faketime()
        if self.broken:
            self.end, self.late, self.broken = max(self.end, now), BREAK_REPORT_SECONDS, False
        self.over = now >= self.end + self.late
        return []

    def receive(self, message_id, body):
        if message_id == wire.ENEMY_KILLED:
            self.killed.add(body["enemyInstId"])
        return []


def _time_up(run, fight, timestamp):
    """Every enemy still alive counts as one that got through."""
    game = run["game"]
    guarded = {row["effectInstId"] for row in game["effectEnemies"] if row["guarded"]}
    left = {
        inst_id for row in game["selfBattle"] if row.get("effectInstId") not in guarded for inst_id in row["instIds"]
    } - fight.killed
    pay_kills(run, fight.killed)
    end_fight(run, len(left), timestamp)


def _start_battle(run, timestamp):
    run["game"].update(
        state=GameState.BATTLE, selfBattle=enemy_rows(run), forceEndTs=battle_end(run, timestamp),
    )


def _battle_status(run):
    return {"selfBattles": [{"uidIndex": wire.OWN_INDEX, "enemies": run["game"]["selfBattle"]}]}


def _receive(run, message_id, body, timestamp):
    if message_id == wire.LAYERS_ADDED:
        add_reported_layers(run, body["layers"])
    # The client repeats the report when the answer takes long.
    elif message_id == wire.BATTLE_OVER and body["round"] == run["game"]["round"]:
        run["game"]["thisRound"]["alive"] = [row["instId"] for row in body["charStatus"] if row["hpRatio"]]
        killed = {kill["enemyInstId"] for kill in body["kills"]}
        pay_kills(run, killed)
        left = len(set(body["escaped"]) - killed) + len(set(body["escapedTokens"]) - killed)
        end_fight(run, left, timestamp)


def add_reported_layers(run, rows):
    """The layers operators gained in the fight."""
    names = {row["identifier"]: bond for bond, row in season_table()["bondInfoDict"].copy().items()}
    for row in rows:
        board.add_layers(run, [names[row["identifier"]]], row["added"], temporary=row["isTemp"])


ENTRIES = (effects.Fight(
    id="BATTLE", start=_start_battle, status=_battle_status, receive=_receive, live=TimedFight, finish=_time_up,
),)
