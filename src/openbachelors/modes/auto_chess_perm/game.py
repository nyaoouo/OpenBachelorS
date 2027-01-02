"""act3autochess 卫戍协议:规程: the state of a solo game, the client's messages, and what the client is shown.

The state is `run["game"]`, plain JSON; `handle` answers the messages of the client and `status` is its
`SceneStatus`.
"""

from . import board, rounds, shop, spells, wire
from .state import common_table, rules, season_table
from .wire import OWN_INDEX, GameState, RuntimeState


RUNTIME_STATES = {
    GameState.LOADING: RuntimeState.LOADING_NOT_READY,
    GameState.SP_PREPARE: RuntimeState.PREPARATION_NOT_READY,
    GameState.PREPARE: RuntimeState.PREPARATION_NOT_READY,
    GameState.BATTLE: RuntimeState.BATTLE_NOT_COMPLETE,
    GameState.BOSS_BATTLE: RuntimeState.BATTLE_NOT_COMPLETE,
    GameState.SETTLE: RuntimeState.BATTLE_COMPLETE,
}


def new_game(run, operators):
    """Give the run the state of a game before the client has loaded; `operators` are the [identifier, tier]
    pairs in play."""
    band = season_table()["bandDataListDict"][run["bandId"]]
    run["game"] = {
        "state": GameState.LOADING, "round": 0, "hp": band["totalHp"], "forceEndTs": 0,
        # Funds now and those already due for the next rest phase.
        "coin": 0, "nextCoin": 0,
        "shopLevel": 1, "upgradePrice": 0, "freeRefresh": 0,
        # Goods {slotId, chessIdentifier, isFrozen}; free offers that cover them; special refreshes to come.
        "goods": [], "offers": [], "wishes": [], "refreshSeq": 0,
        # {identifier of an unmerged piece: copies left}
        "stock": shop.open_stock(operators),
        # The pieces, see `board`; "tokens" are positions the client keeps for the tokens of operators.
        "chars": [], "equips": [], "tokens": [], "nextInst": 1,
        "maxDeployment": board.constant("maxBattleChessCnt"),
        # {bond: layers}, the temporary ones for one fight
        "layers": {}, "tempLayers": {},
        # The command of the strategy as `wire.skill`.
        "skill": None,
        # Chosen extras in force {effectInstId, effectId}; enemies of effects; effects and counters for the client.
        "extras": [], "effectEnemies": [], "specialEffects": [], "marks": [],
        # The extra choice of the round {id, units, picked}.
        "choice": None,
        # A command exchange or a spell challenge in the rest phase {id, units, personal?}.
        "selfChoice": None,
        # For the entries of effects: their counts of the round and of the game.
        "thisRound": rounds.new_counts(), "kept": {},
        "draws": {},
        # Enemies of all rounds as the client drew them, and those of the fight.
        "enemies": [], "selfBattle": [],
        # Hit points lost in the last fight, and the fights in a row without a loss, below 0 those with one.
        "hpCost": None, "streak": 0,
        "settleState": None, "bossRecords": [],
        # The state at the end of the rest phase, to which a fight that is left goes back.
        "ready": None,
        # For the settlement: "passed" rounds, "gained" {identifier}, "bondFights" {bond: fights it was active in},
        # "bossDamage" the best percentage of a leader's hit points.
        "stats": {
            "passed": 0, "coinCost": 0, "refreshes": 0, "upgrades": 0, "sold": 0, "equipped": 0, "merges": 0,
            "kills": 0, "bossDamage": 0,
            "choices": 0, "gained": {}, "maxLayers": {}, "bondFights": {},
        },
    }
    run["game"]["upgradePrice"] = shop.level_row(run)["initialUpgradePrice"]
    rounds.load_command(run, band["effectId"])


def finished(game):
    return game["state"] == GameState.SETTLE


def left_fight(run, timestamp):
    """A client that starts afresh cannot enter a fight: from loading it goes to a waiting page for state 4
    (AutoChessGameManager._GetNextState). It gets the rest phase before the fight again."""
    if not finished(run["game"]):
        rounds.back_to_rest(run, timestamp)


def load(run, enemies, timestamp):
    """The client has loaded and sent the enemies of all rounds; the first list is kept."""
    game = run["game"]
    if not game["enemies"]:
        game["enemies"] = enemies
    if game["state"] == GameState.LOADING:
        rounds.start_round(run, 1, timestamp)


def _store(run):
    game = run["game"]
    if game["offers"]:
        kind = game["offers"][0]["kind"]
        goods = [{**good, "price": 0} for good in game["offers"][0]["goods"]]
    else:
        kind = wire.GOODS_NORMAL
        goods = [{**good, "price": shop.price(run, good["chessIdentifier"])} for good in game["goods"]]
    return {
        "level": game["shopLevel"], "coin": game["coin"], "upgradePrice": game["upgradePrice"],
        "refreshPrice": shop.refresh_price(run), "goodsType": kind, "freeRefreshCnt": game["freeRefresh"],
        "specialRefresh": bool(game["wishes"]), "goods": goods, "refreshSeq": game["refreshSeq"] % 256,
    }


def _positions(run):
    game = run["game"]
    return [
        *({"instId": char["instId"], "position": char["position"], "direction": char["direction"],
           "chessType": wire.ITEM_CHAR} for char in game["chars"] if char["position"] is not None),
        *({"instId": item["instId"], "position": item["position"],
           "chessType": wire.ITEM_MAGIC if board.piece_of(item).magic else wire.ITEM_EQUIP}
          for item in game["equips"] if item["position"] is not None),
        *game["tokens"],
    ]


def _bonds(run):
    game, table = run["game"], season_table()["bondInfoDict"]
    return [
        {"isActive": active, "layers": game["layers"].get(bond, 0), "tmpLayers": game["tempLayers"].get(bond, 0),
         "identifier": table[bond]["identifier"], "charCnt": count}
        for bond, (count, active) in board.bond_counts(run).items()
    ]


def preparation(run):
    """`PreparationStatus` of the player."""
    game = run["game"]
    counts = game["thisRound"]
    equips, traps = [], []
    for item in game["equips"]:
        if item["position"] is not None or board.wearer(run, item) is not None:
            shown = traps if board.piece_of(item).magic else equips
            shown.append({"instId": item["instId"], "chessIdentifier": item["chessIdentifier"]})
    choice = game["selfChoice"]
    return {
        "uidIndex": OWN_INDEX, "hp": game["hp"], "round": game["round"], "store": _store(run),
        "selfChoice": choice and {"slots": _slots(choice["units"]), "id": choice["id"]},
        "chars": [
            {key: char[key] for key in ("instId", "equipInstIds", "chessIdentifier", "bondMaxAdd", "soldPrice")}
            for char in game["chars"] if char["position"] is not None
        ],
        "equips": equips, "traps": traps,
        "positions": _positions(run), "bonds": _bonds(run), "maxDeployment": game["maxDeployment"],
        "effectEnemies": [
            {key: row[key] for key in ("effectInstId", "enemyId", "count", "fixedPosition", "coin")}
            for row in game["effectEnemies"]
        ],
        "analytics": {
            "chessCounts": [
                {"chessIdentifier": int(identifier), "count": count}
                for identifier, count in counts["gained"].items()
            ],
            "coinCost": min(counts["coinCost"], shop.MAX_COIN),
        },
        "effectStatus": {"progress": game["marks"] + board.shown_counts(run)},
        "specialEffects": [{"effectId": row["effectId"], "param": row["param"]} for row in game["specialEffects"]],
        "skill": game["skill"],
    }


def _slots(units):
    return [{"unitId": unit, "slotId": slot} for slot, unit in enumerate(units)]


def _choice(run):
    """`SpPreparation`: the extras to choose from; the player is the only one in the queue."""
    choice = run["game"]["choice"]
    return {
        "slots": _slots(choice["units"]),
        "players": [{"uidIndex": OWN_INDEX, "choice": choice["picked"]}], "spId": choice["id"],
        "finTs": run["game"]["forceEndTs"], "queueIndex": 0 if choice["picked"] < 0 else -1,
    }


def status(run, loading=False):
    """`SceneStatus`; `loading` shows the first message to a client that starts afresh."""
    game = run["game"]
    phase = GameState.LOADING if loading else game["state"]
    types = common_table()["enemyTypeDatas"]
    enemies = game["enemies"] or [
        {"enemyType": types[kind]["typeIdentifier"], "round": number}
        for number, kind in enumerate(run["roundTypes"], 1)
    ]
    perfect, lossy = max(game["streak"], 0), max(-game["streak"], 0)
    value = {
        "watchIndex": -1, "state": phase, "round": max(game["round"], 1), "forceEndTs": game["forceEndTs"],
        "players": [{
            "uidIndex": OWN_INDEX, "gameFinish": phase == GameState.SETTLE, "connectState": wire.ONLINE,
            "shopLevel": game["shopLevel"], "hp": game["hp"], "state": RUNTIME_STATES[phase],
            "streak": perfect, "hpNotChangedStreak": perfect, "hpChangedStreak": lossy,
        }],
        "roundEnemies": enemies, "preparation": [preparation(run)],
        "effects": [
            {"effectId": row["effectId"]} for row in rules()["enemyEffects"].copy()
            if run["modeId"] in row["modes"] and row["fromRound"] <= game["round"] <= row["toRound"]
        ],
    }
    fight = rounds.fight_of(run)
    if phase in (GameState.BATTLE, GameState.BOSS_BATTLE):
        value.update(fight.status(run))
    elif phase == GameState.PREPARE and fight.preview is not None:
        value.update(fight.preview(run))
    if phase == GameState.SP_PREPARE:
        value["spPreparation"] = _choice(run)
    if game["hpCost"] is not None:
        value["lastResults"] = [{"uidIndex": OWN_INDEX, "hpCost": game["hpCost"]}]
    if phase == GameState.SETTLE:
        value["settle"] = {"settleState": game["settleState"], "bossRecords": game["bossRecords"]}
    return value


def _rest_action(run, message_id, body):
    """Carry out what the player does in the rest phase; returns the replies."""
    code = wire.BUY_FAILED
    if message_id == wire.BUY and shop.buy(run, body["slotId"], body["special"]):
        code = wire.BUY_OK
    elif message_id == wire.MOVE and board.move(run, body["positions"]) and not board.tidy(run):
        return [(wire.MOVED, {"uidIndex": OWN_INDEX, "positions": _positions(run), "bonds": _bonds(run)})]
    elif message_id == wire.FREEZE:
        shop.freeze(run, body["isFrozen"])
        return [(wire.FROZEN, {"uidIndex": OWN_INDEX, "isFrozen": body["isFrozen"]})]
    elif message_id == wire.REFRESH:
        shop.refresh(run)
    elif message_id == wire.UPGRADE:
        shop.upgrade(run)
    elif message_id == wire.SELL:
        shop.sell(run, body["instId"])
    elif message_id == wire.EQUIP:
        shop.equip(run, body["charInstId"], body["equipInstId"], body["replace"], body["unloadInstId"])
    elif message_id == wire.USE_MAGIC:
        spells.cast(run, body["instId"], body["positions"])
    elif message_id == wire.FREE_PICK:
        rounds.pick_self_choice(run, body["slotId"])
    elif message_id == wire.USE_SKILL:
        rounds.use_command(run, body["params"])
    rounds.grow_command(run)
    return _shown(run, message_id, body, code)


def _shown(run, message_id, body, code=wire.BUY_FAILED):
    """The rest-phase state, in the answer to a purchase when this was one."""
    if message_id == wire.BUY:
        return [(wire.BOUGHT, {"requestId": body["requestId"], "code": code, "preparation": preparation(run)})]
    return [(wire.PREPARATION, preparation(run))]


def handle(run, message_id, body, timestamp):
    """The replies to a message of the scene; one out of turn gets the state again."""
    game = run["game"]
    if message_id == wire.GIVE_UP:
        if not finished(game):
            rounds.finish(run, False)
    elif game["state"] == GameState.PREPARE and game["selfChoice"] and game["selfChoice"].get("personal"):
        if message_id == wire.FREE_PICK:
            return _rest_action(run, message_id, body)
        return _shown(run, message_id, body)
    elif message_id == wire.READY_UP:
        if body["readyType"] == wire.READY:
            rounds.ready(run, timestamp)
    elif message_id == wire.SP_PICK:
        if rounds.pick_extra(run, body["slotId"]):
            choice = game["choice"]
            return [
                (wire.SP_PICKED, {"pick": {"uidIndex": OWN_INDEX, "choice": choice["picked"]},
                                  "finTs": game["forceEndTs"], "queueIndex": -1}),
                (wire.SCENE_STATUS, status(run)),
            ]
    elif message_id in (wire.LAYERS_ADDED, wire.BATTLE_OVER):
        if game["state"] in (GameState.BATTLE, GameState.BOSS_BATTLE):
            rounds.fight_of(run).receive(run, message_id, body, timestamp)
        if message_id == wire.LAYERS_ADDED:
            return []
    elif game["state"] == GameState.PREPARE:
        return _rest_action(run, message_id, body)
    else:
        return _shown(run, message_id, body)
    return [(wire.SCENE_STATUS, status(run))]
