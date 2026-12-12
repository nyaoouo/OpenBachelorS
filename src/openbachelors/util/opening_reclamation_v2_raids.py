NATURAL_SOURCE = "opening-natural"
INHERITED_SOURCE = "opening-challenge-inherited"
CHALLENGE_D31_SOURCE = "opening-challenge-d31"
CHALLENGE_D34_SOURCE = "opening-challenge-d34"
CHALLENGE_D40_SOURCE = "opening-challenge-d40"
CHALLENGE_D43_SOURCE = "opening-challenge-d43"
REST_MODE = 2

_CHALLENGE_MAP = "sandbox_1_main_0"
_CHALLENGE_WAVES = {
    31: (CHALLENGE_D31_SOURCE, "wilder_group", ("n3259", "nB32E")),
    34: (CHALLENGE_D34_SOURCE, "pilot_group", ("n35C1", "n3259", "nB32E")),
    40: (CHALLENGE_D40_SOURCE, "dva_group", ("nCFA1", "n35C1", "n3259", "nB32E")),
    43: (CHALLENGE_D43_SOURCE, "ghking_group", ("n3259", "nB32E")),
}
_CHALLENGE_SOURCES = {source for source, _, _ in _CHALLENGE_WAVES.values()}


def advance_reclamation_raids(world, detail):
    main = world["main"]
    nodes = main["map"].get("node")
    if not nodes:
        return
    raids = main.setdefault("enemy", {}).setdefault("enemyRush", {})
    game, status = main["game"], world["status"]
    day = game["day"]
    natural_active = False
    for raid in raids.values():
        source = raid.get("src", {}).get("id")
        if (
            (source not in (NATURAL_SOURCE, INHERITED_SOURCE) and source not in _CHALLENGE_SOURCES)
            or not any(row[0] > 0 for row in raid["enemy"])
        ):
            continue
        if source == NATURAL_SOURCE:
            natural_active = True
        if source != INHERITED_SOURCE and day <= raid["day"]:
            continue
        if len(raid["path"]) > 1:
            raid["path"] = raid["path"][1:]

    if status["mode"] == REST_MODE:
        return
    wave = _CHALLENGE_WAVES.get(day)
    if wave and status.get("isChallenge") and game["mapId"] == _CHALLENGE_MAP:
        source, group_key, path = wave
        home = detail["mapData"][_CHALLENGE_MAP]["centerNodeId"]
        if (
            home == path[-1] and all(node in nodes for node in path)
            and all(
                target in nodes[origin]["relate"]["adj"] and origin in nodes[target]["relate"]["adj"]
                for origin, target in zip(path, path[1:])
            )
        ):
            # A defeated wave still owns its challenge day.
            if not any(
                raid.get("src", {}).get("id") == source and raid["day"] == day
                for raid in raids.values()
            ):
                groups = detail["rushEnemyData"]["rushEnemyGroupConfigs"]["BOSS"]
                group = next(row for _, row in groups if row["enemyGroupKey"] == group_key)
                _append_raid(raids, group, day, list(path), source, 2)
            return

    const = detail["gameConst"]
    if (natural_active and not status.get("isChallenge")) or (day - 1) % const["daysBetweenAssessment"]:
        return
    if any(raid.get("src", {}).get("id") == NATURAL_SOURCE and raid["day"] == day for raid in raids.values()):
        return
    home = detail["mapData"][game["mapId"]]["centerNodeId"]
    if home not in nodes or not nodes[home]["relate"]["adj"]:
        return
    neighbor = nodes[home]["relate"]["adj"][0]
    groups = [
        group for _, group in detail["rushEnemyData"]["rushEnemyGroupConfigs"]["NORMAL"]
        if group["enemyGroupKey"].startswith("normal_group") and not len(group["dynamicEnemy"])
    ]
    # Keep the original first wave and rotate only fixed, non-event enemy rosters.
    cycle = max(0, (day - 1) // const["daysBetweenAssessment"] - int(not status.get("isChallenge")))
    group = groups[cycle % len(groups)]
    _append_raid(raids, group, day, [neighbor, home], NATURAL_SOURCE, 0)


def _append_raid(raids, group, day, path, source, raid_type):
    suffix = day
    while f"er_{suffix}" in raids:
        suffix += 1
    # The cadence is local. The group and wire projection use the shipped configuration.
    uid = f"er_{suffix}"
    raids[uid] = {
        "enemyRushType": raid_type,
        "groupKey": group["enemyGroupKey"],
        "state": 0,
        "day": day,
        "path": path,
        "enemy": [[unit["count"], unit["count"]] for _, unit in group["enemy"]],
        "badge": 0,
        "src": {"type": 0, "id": source},
    }
    return uid
