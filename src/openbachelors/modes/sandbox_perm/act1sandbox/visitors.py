"""act1sandbox 沙中之火: story chains of the visitors (PRTS 绿洲记录), their talks, and the black market."""
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..sandbox_1.talks import read_talks
from .goods import PREFIX, gain, owned, pay


STORY = "opening_act1sandbox_story"
# The talks that still wait for another answer.
RETRY = STORY + "_retry"
# What the talk scripts give, take and mark, by the answer that leads there.
TALKS = "data/act1sandbox_talks.json"
# The tiles a visitor stands on: one of a short list for each level, one for each person in the market.
SPOTS = "data/act1sandbox_visitor_spots.json"
_NPC, _SPOT = "npc_sandbox_0_", "_spot"
SOURCE = "opening-story"
_HOME, _MARKET, _OPEN = 1, 13, 2
# The client draws the face of a visitor on a block only for a pin of a quest (1); the market's (2) shows none.
_SRC_QUEST, _SRC_MARKET = 1, 2
# The base, the market and the small paths, which cannot be entered.
_NO_VISIT = (_HOME, _MARKET, 9, 10)
_GOLD = PREFIX + "gold"
_TRAPS = {
    "trademan": "trap_415_trademan", "oldisin": "trap_432_oldisin", "sandsdr": "trap_433_sandsdr",
    "mantic": "trap_434_klmantc", "trsrhuntr": "trap_435_trsrhuntr",
}
_DIALOGS = "dialog_sandbox_0_"
# Their pictures stand in the client's list under the name of the figure (features/act1sandbox).
_NAMES = {"trademan": "联络员", "oldisin": "老伊辛", "sandsdr": "“沙卒”", "mantic": "曼提柯杀手", "trsrhuntr": "寻宝人"}


def _talk(name, person, where="map"):
    return ("npc", name, person, where)


def _event(name, where="map"):
    return ("event", "event_" + name, None, where)


# chain -> (what it needs first: {chain: steps done}, its steps in order)
CHAINS = {
    "main": ({}, (
        _talk("main_1", "trademan"), _talk("main_2", "oldisin", "market"), _talk("main_3", "oldisin"),
        _talk("main_4", "trademan"), _talk("main_5", "sandsdr", "market"), _talk("main_6", "sandsdr"),
    )),
    "a": ({"main": 6}, (
        _talk("main_7a", "oldisin", "market"), _event("main8a"), _event("main9a"), _event("main10a"),
        _talk("main_11a", "trsrhuntr"), _talk("main_12a", "trsrhuntr"),
    )),
    "b": ({"main": 6, "mantic": 3}, (
        _talk("main_7b", "mantic", "market"), _talk("main_8b", "sandsdr"), _talk("main_9b", "sandsdr", "market"),
        _talk("main_10b", "oldisin"), _event("main11b"), _talk("main_12b", "mantic"), _talk("main_13b", "mantic"),
        _event("main14b", "market"), _talk("main_15b", "mantic"), _event("main16b"), _event("main17b", "market"),
        _talk("main_18b", "mantic"), _talk("main_19b", "mantic"), _event("main20b"),
    )),
    "mantic": ({}, (
        _talk("mantic_1", "mantic"), _talk("mantic_2", "mantic"), _talk("mantic_3", "mantic"), _event("mantic4"),
        _event("mantic5"), _talk("mantic_6", "mantic"), _event("mantic7"), _event("mantic8"),
        _talk("mantic_9", "mantic"), _talk("mantic_10", "sandsdr"),
    )),
    "trademan": ({"main": 1}, (
        _talk("trademan_1", "trademan", "market"), _event("trademan2"), _talk("trademan_3", "trademan", "market"),
        _talk("trademan_4", "trademan"), _event("trademan5"), _talk("trademan_6", "trademan", "market"),
    )),
}
# The keepsake that ends a step and lasts over runs, by (chain, steps done).
KEEPSAKES = {
    ("main", 4): "craft_6", ("a", 4): "craft_7", ("b", 2): "craft_9", ("b", 8): "craft_10",
    ("mantic", 3): "craft_12", ("mantic", 10): "craft_13", ("trademan", 6): "craft_14",
}
# The talk that takes the place of one which was answered otherwise, with its speaker.
_AGAIN = {"main_4": ("main_sp4", "oldisin"), "main_11a": ("main_sp11a", "trsrhuntr")}
_APPRAISALS = 14
_CHATTER = {
    **{f"oldisin_market_{n}": "oldisin" for n in range(1, 4)},
    **{f"sandsdr_market_{n}": "sandsdr" for n in range(1, 8)},
    **{f"trademan_market_{n}": "trademan" for n in range(1, 4)},
    **{f"mantic_market_{n}": "mantic" for n in range(1, 4)},
}
# 联络员 sells more to the holder of 太阳谷名片; 寻宝人 comes to whoever carries a fossil.
_PREMIUM_TALKS = {f"trademan_market_pro_{n}": "trademan" for n in range(1, 4)}
_APPRAISER = {f"trsrhuntr_market_{n}": "trsrhuntr" for n in range(1, _APPRAISALS + 1)}
# The mark of a talk script that lets a person stand in the market; 联络员 comes after the first talk.
_MARKS = {"oldisin": "market_isin", "mantic": "market_klmantic", "sandsdr": "market_sandsdr"}
_APPEAR = ("main_6", "main_10b", "main_12b", "main_13b", "main_15b", "main_18b", "main_19b", "mantic_6")


def _names():
    steps = [step[1:] for _, rows in CHAINS.values() for step in rows if step[0] == "npc"]
    market = [*_CHATTER.items(), *_PREMIUM_TALKS.items(), *_APPRAISER.items()]
    return [*steps, *((*row, "map") for row in _AGAIN.values()), *((*row, "market") for row in market)]


def _npc_id(name, spot=None):
    return _NPC + name + ("" if spot is None else f"{_SPOT}{spot}")


def _npc_name(npc_id):
    return npc_id.removeprefix(_NPC).partition(_SPOT)[0]


def table_rows():
    """npcData, which the edition's table has no rows for; a visitor of the map has one row per tile."""
    spots, npcs = const_json_loader[SPOTS].copy(), {}
    for name, person, where in _names():
        if name in _CHATTER or name in _PREMIUM_TALKS or name in _APPRAISER:
            dialogs = {"REACT": _DIALOGS + name}
        else:
            dialogs = {"REACT": _DIALOGS + name + "_click"}
            if name in _APPEAR:
                dialogs["BEFORE"] = _DIALOGS + name + "_appear"
        places = [(None, spots["market"][person])] if where == "market" else enumerate(spots["spots"])
        for number, spot in places:
            npc_id = _npc_id(name, number)
            npcs[npc_id] = {
                "npcId": npc_id, "trapId": _TRAPS[person], "npcType": "NORMAL", "dialogIds": dialogs,
                # The client reads the location of a visitor with a REACT talk without a check.
                "npcLocation": spot["pos"], "npcOrientation": spot["facing"], "picId": _TRAPS[person],
                "picName": _NAMES[person], "showPic": True, "reactSkillIndex": 0,
            }
    return {"npcData": npcs}


def _progress(world):
    return world.player_data.extra_save.save_obj.setdefault(STORY, dict.fromkeys(CHAINS, 0))


def forget(world, removed):
    """Rewind only the lost milestones and the chains whose prerequisites they supplied."""
    progress = _progress(world)
    retry = _retry(world)
    reset = set()
    for (chain, step), name in KEEPSAKES.items():
        if PREFIX + name in removed:
            progress[chain] = min(progress[chain], step - 1)
            reset.add(chain)
    for chain, (needs, steps) in CHAINS.items():
        if any(key in reset and progress[key] < done for key, done in needs.items()):
            progress[chain] = 0
            reset.add(chain)
        if chain not in reset:
            continue
        for _, name, *_ in steps[progress[chain]:]:
            if name in retry:
                retry.remove(name)
    for n, person in ((6, "oldisin"), (9, "sandsdr"), (12, "mantic")):
        if f"{PREFIX}craft_{n}" in removed:
            progress.pop(_MARKS[person], None)
    if PREFIX + "craft_14" in removed:
        world.run["visitors"]["later"] = True


def chain_done(world, chain):
    return _progress(world)[chain] >= len(CHAINS[chain][1])


def _gone(world):
    """PRTS: after 消失的联络员 he is not in the market again in that run."""
    return _progress(world)["trademan"] >= len(CHAINS["trademan"][1]) - 1 and not world.run["visitors"]["later"]


def _market(world):
    return next((key for key, info in world.main["map"]["node"] if info["type"] == _MARKET), None)


def _taken(world, node_id):
    """The tiles of a block which a visitor or a building already has."""
    pins, stage = world.main["npc"]["node"], world.main["stage"]["node"][node_id]
    rows = pins[node_id].copy() if node_id in pins else []
    visitors = [world.detail["npcData"][row["id"]]["npcLocation"].copy() for row in rows]
    return visitors + [row["pos"] for row in stage["building"].copy()]


def _free_spot(world):
    """(block, tile number) for a visitor of the map, a block without one first; (None, None) if none is free."""
    spots = const_json_loader[SPOTS].copy()
    pins, found = world.main["npc"]["node"], []
    for node_id, info in world.main["map"]["node"]:
        # The training levels mark no tile for a visitor.
        if info["state"] != _OPEN or info["type"] in _NO_VISIT or info["stageId"] not in spots["stages"]:
            continue
        taken = _taken(world, node_id)
        free = [number for number in spots["stages"][info["stageId"]] if spots["spots"][number]["pos"] not in taken]
        if free:
            found.append((node_id, free[0]))
    alone = [row for row in found if row[0] not in pins or not len(pins[row[0]])]
    return random.choice(alone or found) if found else (None, None)


def _place(world, where):
    market = _market(world)
    if where == "market" and market:
        return market
    nodes = [
        key for key, info in world.main["map"]["node"]
        if info["state"] == _OPEN and info["type"] not in _NO_VISIT
    ]
    return random.choice(nodes) if nodes else None


def _pin_npc(world, node_id, name, spot=None):
    npcs, state = world.main["npc"]["node"], world.run["visitors"]
    rows = npcs[node_id].copy() if node_id in npcs else []
    dialog = {"2": {}}
    if name in _APPEAR:
        dialog["1"] = {}
    # The client keys the marker of a visitor by its instance number.
    state["inst"] = (state["inst"] if "inst" in state else 0) + 1
    source = _SRC_MARKET if node_id == _market(world) else _SRC_QUEST
    npcs[node_id] = [*rows, {
        "id": _npc_id(name, spot), "instId": state["inst"], "type": 1, "enable": True, "dialog": dialog, "badge": 0,
        "src": {"type": source, "id": SOURCE},
    }]


def _clear(world):
    for key in ("npc", "event"):
        pins = world.main[key]["node"]
        for node_id, rows in pins.copy().items():
            kept = [row for row in rows if "src" not in row or row["src"]["id"] != SOURCE]
            if len(kept) != len(rows):
                pins[node_id] = kept


def _offer(world):
    """Bring the next step of every chain whose turn it is; none on day 1 or after day 9."""
    _clear(world)
    first, last = economy("event.story_days")
    if not first <= world.day <= last:
        return
    progress, state = _progress(world), world.run["visitors"]
    state["steps"] = {}
    for chain, (needs, steps) in CHAINS.items():
        at = progress[chain]
        if at >= len(steps) or any(progress[key] < done for key, done in needs.items()):
            continue
        # The last talk of 联络员 belongs to a later run than the step before it.
        if chain == "trademan" and at == len(steps) - 1 and not state["later"]:
            continue
        kind, name, _, where = steps[at]
        if name in _retry(world):
            name = _AGAIN[name][0]
        spot = None
        if kind == "npc" and where == "map":
            node_id, spot = _free_spot(world)
        else:
            node_id = _place(world, where)
        if not node_id:
            continue
        if kind == "npc":
            _pin_npc(world, node_id, name, spot)
        else:
            from .encounters import add_pin

            add_pin(world, node_id, name, SOURCE)
        state["steps"][name] = chain
    market = _market(world)
    taken = world.main["npc"]["node"]
    if market and not (market in taken and len(taken[market])):
        people = [person for person, mark in _MARKS.items() if mark in progress]
        if "mantic" not in people and progress["mantic"] >= 3:  # her talk moves on without the answer of the mark
            people.append("mantic")
        if progress["main"] and not _gone(world):
            people.append("trademan")
        if people:
            _pin_npc(world, market, _chatter(world, sorted(people)))


def _chatter(world, people):
    """The market talk of one of these."""
    # 黄沙钱币 makes 沙卒 easier to meet.
    coin = PREFIX + "craft_9" in world.theme["bag"]["craft"].copy()
    often = economy("event.sandsdr_weight") if coin else 1
    person, = random.choices(people, [often if key == "sandsdr" else 1 for key in people])
    if person == "oldisin":
        from .endings import prophecy

        return prophecy(world)
    talks = _CHATTER
    if person == "trademan" and PREFIX + "craft_14" in world.theme["bag"]["craft"].copy():
        talks = _PREMIUM_TALKS
    return random.choice([key for key, value in talks.items() if value == person])


def appraiser(world):
    """Call 寻宝人 to the market while the run holds a fossil."""
    market = _market(world)
    if not market or PREFIX + "craft_5" not in world.theme["bag"]["craft"].copy():
        return
    pins = world.main["npc"]["node"]
    rows = pins[market].copy() if market in pins else []
    if not any(row["id"].removeprefix("npc_sandbox_0_") in _APPRAISER for row in rows):
        _pin_npc(world, market, random.choice(list(_APPRAISER)))


def _retry(world):
    return world.player_data.extra_save.save_obj.setdefault(RETRY, [])


def _advance(world, name, answered=True):
    chain = world.run["visitors"]["steps"].pop(name, None)
    if chain is None:
        return
    progress, retry = _progress(world), _retry(world)
    step = CHAINS[chain][1][progress[chain]][1]
    if not answered:
        if step in _AGAIN and step not in retry:
            retry.append(step)
        return
    if step in retry:
        retry.remove(step)
    progress[chain] += 1
    if keepsake := KEEPSAKES.get((chain, progress[chain])):
        gain(world, {PREFIX + keepsake: 1})


def event_done(world, event_id):
    if event_id in ("event_mantic4", "event_mantic8"):
        coins = world.theme["bank"]["coin"]
        coins[_GOLD] -= owned(world, _GOLD) * economy("event.tax_percent") // 100
    _advance(world, event_id)
    pins, market = world.main["npc"]["node"], _market(world)
    if event_id == "event_trademan5" and market in pins:
        pins[market] = [row for row in pins[market].copy() if not row["id"].startswith("npc_sandbox_0_trademan")]


def _settle_item(world, name, count, rewards, *, scored):
    item = PREFIX + name
    if count > 0:
        rewards.extend(gain(world, {item: count}, gathered=scored))
    elif name.startswith("craft_"):
        world.theme["bag"]["craft"] = [kept for kept in world.theme["bag"]["craft"].copy() if kept != item]
    else:
        pay(world, {item: min(-count, owned(world, item))})


def _sales(script, choices):
    """The rows of a talk by what it sells: what one answer takes, with what that and the answers after it give."""
    sales = [[]]
    for answer in ("", *choices):
        rows = script.get(answer, [])
        if any(kind == "item" and count < 0 for kind, _, count in rows):
            sales.append([])
        sales[-1] += rows
    return sales


def _affordable(world, rows):
    keepsakes = world.theme["bag"]["craft"].copy()
    return all(
        PREFIX + key in keepsakes if key.startswith("craft_") else owned(world, PREFIX + key) >= -count
        for kind, key, count in rows if kind == "item" and count < 0
    )


def battle_finished(world, attempt, output, outcome):
    scripts, dialogs = const_json_loader[TALKS], world.detail["dialogData"]
    for npc, phase, choices, finished in read_talks(world.detail, output):
        if not finished:
            continue
        name = _npc_name(npc)
        avg = dialogs[world.detail["npcData"][npc]["dialogIds"][phase]]["avgId"]
        stem = avg.rsplit("/", 1)[1].removeprefix("dialog_sandbox_0_")
        script = scripts[stem].copy() if stem in scripts else {}
        rows = []
        # A talk may sell more than once a visit; a sale the goods at hand no longer cover is left out whole.
        for sale in _sales(script, choices):
            if not _affordable(world, sale):
                continue
            rows += sale
            for kind, key, count in sale:
                if kind == "item":
                    # PRTS: what 联络员 sells does not count for the score.
                    _settle_item(world, key, count, outcome["rewards"], scored=not name.startswith("trademan_market"))
        _progress(world).update({key: count for kind, key, count in rows if kind == "set" and key in _MARKS.values()})
        if any(kind == "set" and key.endswith("_enemy_rush") for kind, key, _ in rows):
            # PRTS: after 老伊辛's warning the raid comes from afar.
            node_id = None if name == "main_10b" else attempt["node"]
            world.run["encounters"]["raids"].append({"node": node_id, "kind": "elite"})
        if phase == "BEFORE":
            continue
        # A step of the main story is passed only by the answer that leads farthest.
        marks = [count for found in script.values() for kind, key, count in found if (kind, key) == ("set", "route_main")]
        _advance(world, name, not marks or max(marks) in [count for _, key, count in rows if key == "route_main"])
        pins = world.main["npc"]["node"]
        if attempt["node"] in pins:
            pins[attempt["node"]] = [row for row in pins[attempt["node"]].copy() if row["id"] != npc]


def created(world):
    progress = _progress(world)
    world.run["visitors"] = {
        "steps": {}, "later": progress["trademan"] >= len(CHAINS["trademan"][1]) - 1,
    }
    lasting = [PREFIX + item for (chain, step), item in KEEPSAKES.items() if progress[chain] >= step]
    gain(world, dict.fromkeys(lasting, 1))
    _offer(world)
    appraiser(world)


def day_started(world):
    _offer(world)
    appraiser(world)
