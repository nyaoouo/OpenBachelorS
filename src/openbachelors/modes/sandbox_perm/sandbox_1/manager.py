from copy import deepcopy

from ....const.filepath import SANDBOX_PERM_TABLE, SANDBOX_TMPL_JSON
from ....util.const_json_loader import const_json_loader
from ....mission.missions import apply_mission_changes, copy_mission_state
from ..topics import _fill_missing
from .base import STARTER_PLANTER, advance_v2_base, refresh_repair_discount, refresh_trap_limits
from .base_animal import PEN_KEY
from .guides import GAME_START_GUIDE, offer_v2_guide
from .layout import (
    DAY, SEASON, WEEK, fill_layouts, heal_leaders, refresh_layouts, renew_blocks,
)
from .missions import (
    EXPEDITION_YIELDS, STONE_MISSION_READY_DAY, SUPPLY_GROUPS_PAID, TOWN_MISSION_DAYS,
    advance_supply_week, advance_v2_missions, refresh_v2_missions,
)
from .progress import (
    ASSESSMENT_KEY,
    begin_v2_progress,
    raid_points,
    record_v2_assessment,
    record_v2_new_day,
    record_v2_progress,
    v2_prosperity_balance,
)
from .racing import LEGACY_RACE_TOKEN, RACE_CATCHES, RACE_CLAIMS, refresh_v2_racing
from .raids import advance_reclamation_raids
from .rare_raids import (
    CRABS, FORTRESS_WINS, RALLY, THIEF, THIEVES_SEEN, advance_rare_raids,
)
from .rare_animals import advance_rare_animals
from .rift import (
    FIXED_RIFT2_REVISIT_STATE, RIFT_EXTRA_FIELDS, VARIANT_RIFT_STATE, active_rift, discard_rift_ap,
    expire_rift_order_visit, legacy_rift_info, next_rift_day, team_level_from_tech,
)
from .encounters import advance_event_effects, refresh_encounters
from .story import STORY_KEY, STORY_ORIGIN_KEY
from .story_progress import (
    STARTER_HUNT_NODE, advance_story, close_story_intro, offer_story_intro, project_story_gates, resume_closed_story,
)
from .visitors import VISITS, refresh_visitors
from .weather import refresh_weather
from .special import (
    BATTLE_ATTEMPT_KEY,
    SPECIAL_KEY,
    active_challenge,
    challenge_next_day,
    clear_side_battles,
    record_v2_zone_unlock,
)
from ....util.run_random import restart_mode
from ...run_economy_choice import new_run_tier


V2_TOPIC = "sandbox_1"
V2_TEMPLATE = "SANDBOX_V2"
ECONOMY_TIER = "opening_reclamation_v2_economy_tier"
WORLD_FIELDS = (
    "status", "base", "main", "rift", "riftInfo", "quest", "mission", "troop",
    "cook", "build", "bag", "tech", "bank", "buff", "supply", "shop", "racing",
)
# The client cannot read null in these; it is what a world has before they open.
EMPTY_PARTS = {"shop": {"unlock": False, "day": 0, "slots": []}, "mission": {"squad": []}}
WORLD_EXTRA_FIELDS = (
    *RIFT_EXTRA_FIELDS, VARIANT_RIFT_STATE, FIXED_RIFT2_REVISIT_STATE, RACE_CATCHES, RACE_CLAIMS, STORY_KEY,
    STONE_MISSION_READY_DAY, TOWN_MISSION_DAYS, PEN_KEY, SUPPLY_GROUPS_PAID,
    EXPEDITION_YIELDS, FORTRESS_WINS, THIEVES_SEEN, VISITS, CRABS, ECONOMY_TIER,
)
ACTIVE = 1
SETTLE_DATE = 2
SEASON_TYPES = {"NONE": 0, "DRY": 1, "RAINY": 2}
V2_CHALLENGE_MODE = 0
STANDARD_RUNES = ("normal_mode_buff1", "normal_mode_buff3")
LOAD_COOLDOWN = 30
V2_STARTER_STAMP = "starterSupply"
V2_GUIDE_NODE = "n918E"
ORDINARY_SURVIVAL_ACHIEVEMENTS = (
    (30, "achieve_2_16"), (60, "achieve_2_17"), (100, "achieve_2_18"), (150, "achieve_2_19"),
)


_V2_CLIENT_TOPIC_PATH = ("sandboxPerm", "template", V2_TEMPLATE, V2_TOPIC)
_ASSESSMENT_RAIDS_PATH = ("main", "report", "settle", "detail", "enemyRush")


def _v2_client_topic(data, path=_V2_CLIENT_TOPIC_PATH):
    for key in path:
        data = data.get(key)
        if not isinstance(data, dict):
            return
    return data


def _project_v2_rift_team_level(topic, profile):
    rift = topic.get("riftInfo")
    if "riftInfo" in topic and not isinstance(rift, dict):
        return
    tech = topic.get("tech")
    current = topic
    if profile is not None:
        # A checkpoint can change the effective level by changing only tech.unlock.
        if not (
            isinstance(tech, dict) and "unlock" in tech
            or isinstance(rift, dict) and "teamLv" in rift
        ):
            return
        # Reading nested live OverlayJson dictionaries adds empty pending delta entries.
        current = _v2_client_topic(profile.copy())
        if current is None:
            return

    current_rift = current.get("riftInfo")
    if not isinstance(current_rift, dict) or type(current_rift.get("teamLv")) is not int:
        return
    current_tech = current.get("tech")
    unlocked = current_tech.get("unlock") if isinstance(current_tech, dict) else None
    if not isinstance(unlocked, list):
        unlocked = []
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][V2_TEMPLATE][V2_TOPIC]
    level = team_level_from_tech(detail, [key for key in unlocked if isinstance(key, str)])
    topic.setdefault("riftInfo", {})["teamLv"] = max(current_rift["teamLv"], level)


def _project_v2_shop_slots(topic):
    shop = topic.get("shop")
    if not isinstance(shop, dict) or not isinstance(shop.get("slots"), list):
        return

    table = const_json_loader[SANDBOX_PERM_TABLE]
    goods = table["detail"][V2_TEMPLATE][V2_TOPIC]["shopGoodData"]
    for slot in shop["slots"]:
        if not isinstance(slot, dict):
            continue
        for client_key, saved_key in (("id", "goodId"), ("count", "stock")):
            if saved_key in slot:
                slot.setdefault(client_key, slot[saved_key])
        if "price" not in slot:
            # The client marks every price that is not negative as a discount.
            price, good_id = slot.get("nowPrice"), slot.get("goodId", slot.get("id"))
            full = goods[good_id]["value"] if isinstance(good_id, str) and good_id in goods else None
            slot["price"] = -1 if price is None or price == full else price


def _project_v2_assessment_raids(topic, deleted):
    raids = topic
    for key in _ASSESSMENT_RAIDS_PATH:
        raids = raids.get(key)
        if not isinstance(raids, dict):
            return
    omitted = []
    for kind, row in tuple(raids.items()):
        if isinstance(row, list) and len(row) == 2 and all(type(value) is int for value in row):
            continue
        # Older local reports stored only the weighted points.
        points_per_raid = raid_points().get(kind)
        if type(row) is int and points_per_raid and row > 0 and row % points_per_raid == 0:
            raids[kind] = [row // points_per_raid, row]
        else:
            del raids[kind]
            omitted.append(kind)

    if omitted and deleted is not None:
        # An incremental load can replace valid client rows with unusable legacy values.
        for key in (*_V2_CLIENT_TOPIC_PATH, *_ASSESSMENT_RAIDS_PATH[:-1]):
            deleted = deleted.setdefault(key, {})
            if not isinstance(deleted, dict):
                return
        keys = deleted.setdefault(_ASSESSMENT_RAIDS_PATH[-1], [])
        if isinstance(keys, list):
            keys.extend(kind for kind in omitted if kind not in keys)


def _keep_healed_leaders(rows, saved, lost):
    """Send leader health that a loaded day lacks as values: a list of beaten raids takes the place of `lost`."""
    for uid, parts in lost.items():
        if uid not in saved or "boss" not in parts or not any(count for count, _ in saved[uid]["enemy"]):
            continue
        row = rows.setdefault(uid, {})
        if isinstance(parts, list):
            row["boss"] = None
        else:
            row["boss"] = {**row.get("boss", {}), **{key: {"hpRatio": 10000, "modeIndex": 0} for key in parts["boss"]}}


def _project_v2_raids(topic, path, profile, deleted, base=None):
    """Show every living raid of the topic at `path` with the days until it arrives; state 1 means arrived.

    With `base`, a raid whose way ends elsewhere never arrives.
    """
    current = None
    for world in ("main", "rift"):
        rows = topic.get(world)
        for part in ("enemy", "enemyRush"):
            rows = rows.get(part) if isinstance(rows, dict) else None
        if not isinstance(rows, dict) or not rows:
            continue
        if current is None:
            current = topic if profile is None else _v2_client_topic(profile.copy(), path)
        saved = current[world]["enemy"]["enemyRush"]
        beaten = [uid for uid in rows if uid in saved and not any(count for count, _ in saved[uid]["enemy"])]
        for uid in rows.keys() & saved.keys():
            # The client may have dropped this raid before, so a change always carries the whole row.
            row = {key: value for key, value in saved[uid].items() if key not in ("wait", "full")}
            days = max(0, len(row["path"]) - 1)
            state = int(not days)
            if row["enemyRushType"] == RALLY:
                state = 0 if saved[uid].get("wait") else 1 + state
            elif row["enemyRushType"] == THIEF or base is not None and row["path"][-1] != base:
                days, state = days + 1, 0
            rows[uid] = {**row, "day": days, "state": state}
        for uid in beaten:
            del rows[uid]
        if beaten and deleted is not None:
            level = deleted
            for key in (*path, world, "enemy"):
                level = level.setdefault(key, {})
                if not isinstance(level, dict):
                    return
            known = level.get("enemyRush")
            if isinstance(known, dict):
                _keep_healed_leaders(rows, saved, known)
            level["enemyRush"] = [*(known if isinstance(known, list) else ()), *beaten]


def _project_main_nodes(topic, profile, extra, detail, camp):
    main = topic.get("main")
    if not main or extra is None:
        return
    current = topic if profile is None else _v2_client_topic(profile.copy())
    saved = current["main"]
    if not saved or "stage" not in saved:
        return
    home = detail["mapData"][saved["game"]["mapId"]]["centerNodeId"]
    dead = any(
        base["isDead"] and base["key"] == detail["gameConst"]["baseTrapId"]
        for base in saved["stage"]["node"].get(home, {}).get("base", ())
    )
    # Only the reply is locked. A checkpoint can revive the base without changing any node in the save.
    if dead or profile is not None and "base" in main.get("stage", {}).get("node", {}).get(home, {}):
        nodes = main.setdefault("map", {}).setdefault("node", {})
        for key, node in saved["map"]["node"].items():
            if key != camp and node["state"] == 2:
                nodes.setdefault(key, {})["state"] = 0 if dead else 2
    if not dead:
        project_story_gates(current, main, extra)


def _project_v2_locked_nodes(topic, profile, extra):
    # Saves mark a locked block with 1, which the client reads as unlocked. Its view of the forward camp
    # needs the weather, which it loads only for an unlocked block; otherwise the map stays blank.
    detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][V2_TEMPLATE][V2_TOPIC]
    camp = detail["mapData"][detail["gameConst"]["mainMapId"]]["monthModeNodeId"]
    _project_main_nodes(topic, profile, extra, detail, camp)
    for key in ("main", "rift"):
        rows = topic.get(key)
        for part in ("map", "node"):
            rows = rows.get(part) if isinstance(rows, dict) else None
        for node_id, node in rows.items() if isinstance(rows, dict) else ():
            if isinstance(node, dict) and node.get("state") == 1 and node_id != camp:
                node["state"] = 0


def _project_v2_squads(topic, path, profile):
    mission = topic.get("mission")
    rows = mission.get("squad") if isinstance(mission, dict) else None
    if not isinstance(rows, list):
        return
    for row in rows:
        # Expedition/Squad uses these JSON names, and "day" counts the days left.
        row["id"], row["char"] = row["expeditionId"], row["charList"]
        if "day" not in row:
            world = topic if profile is None else _v2_client_topic(profile.copy(), path)
            row["day"] = max(0, row["endDay"] - world["main"]["game"]["day"])


def project_v2_for_client(response_data, *, profile=None, deleted=None, extra=None):
    topic = _v2_client_topic(response_data)
    if topic is None:
        return

    _project_v2_rift_team_level(topic, profile)
    _project_v2_shop_slots(topic)
    _project_v2_assessment_raids(topic, deleted)
    cook = topic.get("cook")
    if isinstance(cook, dict) and type(cook.get("drink")) is int:
        # Gameplay counts bottles, while the client expects food energy.
        table = const_json_loader[SANDBOX_PERM_TABLE]
        basic = table["detail"][V2_TEMPLATE][V2_TOPIC]["basicConst"]
        cook["drink"] *= basic["drinkCostOnce"]

    _project_v2_squads(topic, _V2_CLIENT_TOPIC_PATH, profile)
    _project_v2_locked_nodes(topic, profile, extra)
    _project_v2_raids(topic, _V2_CLIENT_TOPIC_PATH, profile, deleted)
    _project_v2_daily(topic)


def _project_v2_daily(topic):
    daily = topic
    for key in ("main", "report", "daily"):
        daily = daily.get(key)
        if not isinstance(daily, dict):
            return

    mission = daily.get("mission")
    rewards = mission.get("reward") if isinstance(mission, dict) else None
    for rows in (rewards, daily.get("baseProduct")):
        if isinstance(rows, list):
            # ReportGainItem uses the JSON name "id" for itemId.
            for row in rows:
                if isinstance(row, dict) and "itemId" in row:
                    row.setdefault("id", row.pop("itemId"))


def active_reclamation_battle(extra):
    attempt = extra.get(BATTLE_ATTEMPT_KEY)
    if attempt and "finish" not in attempt:
        return attempt


def _season(game_const, day):
    first = game_const["firstSeasonDuration"]
    if day <= first:
        return {"type": SEASON_TYPES["NONE"], "remain": first - day + 1, "total": first}
    durations = game_const["seasonDurationLoop"].copy()
    offset = (day - first - 1) % sum(durations)
    for index, duration in enumerate(durations):
        if offset < duration:
            season = game_const["seasonTransitionLoop"][index]
            return {"type": SEASON_TYPES[season], "remain": duration - offset, "total": duration}
        offset -= duration


def _start_main(detail):
    game_const = detail["gameConst"]
    map_id = game_const["mainMapId"]
    graph = detail["mapData"][map_id]
    home = graph["centerNodeId"]
    old = const_json_loader[SANDBOX_TMPL_JSON]["template"][V2_TEMPLATE][V2_TOPIC]["main"]
    topology = old["map"]["node"]
    start_visible = {home, *topology[home]["relate"]["adj"].copy()}
    home_zone = topology[home]["zone"]
    nodes = {}
    stages = {}
    for node_id, _ in graph["nodes"]:
        node = topology[node_id]
        nodes[node_id] = {
            "zone": node["zone"],
            "type": node["type"],
            "state": 2 if node_id in start_visible else 1,
            "relate": node["relate"].copy(),
            "stageId": node["stageId"],
            "weatherLv": 0,
        }
        stages[node_id] = {
            "id": node["stageId"], "state": 0, "view": "", "building": [], "action": [],
        }
    stages[home]["base"] = [
        trap.copy()
        for _, trap in old["stage"]["node"][home]["base"]
        if trap["key"] == game_const["baseTrapId"]
    ]
    stages[home]["animal"] = []
    stages[home]["trap"] = [
        {**trap.copy(), "hpRatio": 10000, "isDead": 0}
        for _, trap in old["stage"]["node"][home]["trap"] if trap["key"] == STARTER_PLANTER
    ]
    fill_portable(stages, graph)
    fill_layouts({"stage": {"node": stages}})
    return {
        "game": {"mapId": map_id, "day": 1, "maxDay": 0, "ap": 2, "maxAp": 2},
        "map": {
            "season": _season(game_const, 1),
            "zone": {zone: {"state": int(zone == home_zone), "weather": 0}
                     for zone, _ in graph["zones"]},
            "node": nodes,
        },
        "stage": {"node": stages},
        "enemy": {"enemyRush": {}, "rareAnimal": {}},
        "npc": {"node": {}, "favor": {}},
        "report": {"settle": None, "daily": None},
        "event": {"node": {home: [{
            "id": "questevent_baselvl", "scene": detail["eventData"]["questevent_baselvl"]["enterSceneId"],
            "instId": 1, "state": 0, "badge": 0, "day": 1, "src": {"type": 1, "id": "guide_baselvl1"},
        }]}, "effect": []},
    }


def fill_portable(stages, graph):
    """The camp vehicle of the monthly battle; the client shows its health on that page."""
    camp = graph["monthModeNodeId"]
    if camp in stages and "port" not in stages[camp]:
        old = const_json_loader[SANDBOX_TMPL_JSON]["template"][V2_TEMPLATE][V2_TOPIC]["main"]
        stages[camp]["port"] = old["stage"]["node"][camp]["port"].copy()


def _open_starter_guide(main):
    map_data = main["map"]
    node = map_data["node"][V2_GUIDE_NODE]
    node["state"] = 2
    zone = map_data["zone"][node["zone"]]
    if not zone["state"]:
        zone["state"] = 1
        return node["zone"]
    return None


def _grant_starter(theme, detail, checkpoints):
    main = theme["main"]
    drinks = main["game"]["maxAp"] * detail["basicConst"]["miniSquadDrinkCost"]
    theme["cook"]["drink"] = drinks
    opened_zone = _open_starter_guide(main)
    daily = checkpoints.get("daily")
    if daily is not None:
        daily["cook"]["drink"] = drinks
        _open_starter_guide(daily["main"])
    checkpoints[V2_STARTER_STAMP] = True
    return opened_zone


def recover_v2_starter(theme, detail, extra):
    checkpoints = extra.get(ASSESSMENT_KEY, {})
    if (
        V2_STARTER_STAMP in checkpoints or BATTLE_ATTEMPT_KEY in extra or extra.get(SPECIAL_KEY)
        or any(checkpoints.get(key) for key in ("battle_days", "craft_days", "assessments"))
    ):
        return
    daily = checkpoints.get("daily")
    archive = theme["archive"]
    status = theme["status"]
    if (
        not daily or archive["daily"] is None or archive["daily"]["day"] != 1
        or "loadTimes" not in archive or archive["loadTimes"] or len(archive["save"])
        or status["state"] != ACTIVE or status["isChallenge"]
        or ("isRift" in status and status["isRift"])
    ):
        return

    main = daily.get("main", {})
    game = main.get("game", {})
    guide = main.get("map", {}).get("node", {}).get(V2_GUIDE_NODE)
    if (
        game.get("day") != 1 or game.get("maxDay") != 0
        or game.get("ap") != 2 or game.get("maxAp") != 2
        or guide is None or guide["state"] != 1
        or daily.get("cook") != {"drink": 0, "extraDrink": 0, "book": {}, "food": {}}
        or daily.get("bag") != {"material": {}, "craft": []}
    ):
        return
    # Guide flags, squad preparation and the refreshed status version can differ at the same dawn.
    fields = ("main", "cook", "bag", "base", "build", "bank", "tech", "quest")
    if any(
        key not in theme or key not in daily or copy_mission_state(theme[key]) != daily[key]
        for key in fields
    ):
        return
    _grant_starter(theme, detail, checkpoints)


def _checkpoint_day(snapshot):
    if not isinstance(snapshot, dict):
        return
    main = snapshot.get("main")
    game = main.get("game") if isinstance(main, dict) else None
    if isinstance(game, dict) and type(game.get("day")) is int:
        return game["day"]


def _snapshot_metadata(world, timestamp, slot):
    main = world["main"]
    game = main["game"]
    return {
        "slot": slot, "day": game["day"], "maxAp": game["maxAp"],
        "season": main["map"]["season"], "ts": timestamp,
    }


def _daily_report(from_day, *, season_change=False, is_load=False):
    return {
        "isLoad": is_load, "fromDay": from_day, "seasonChange": season_change,
        "mission": None, "baseProduct": [],
    }


def day_tier(player_data):
    """The tier of numbers the current day took at its start, None for a save without one."""
    return player_data.extra_save.save_obj.get(ECONOMY_TIER)


class OpeningReclamationV2:
    def __init__(self, player_data, timestamp):
        self.player_data = player_data
        self.timestamp = timestamp
        sandbox = player_data["sandboxPerm"]
        self.theme = sandbox["template"][V2_TEMPLATE][V2_TOPIC]
        self.summary = sandbox["summary"][V2_TEMPLATE][V2_TOPIC]
        self.archive = self.theme["archive"]
        self.detail = const_json_loader[SANDBOX_PERM_TABLE]["detail"][V2_TEMPLATE][V2_TOPIC]
        self.game_const = self.detail["gameConst"]
        self.extra = player_data.extra_save.save_obj
        self.checkpoints = self.extra.get(ASSESSMENT_KEY, {})

    def _game(self):
        if "main" not in self.theme or self.theme["main"] is None:
            return None
        main = self.theme["main"]
        return main["game"] if "game" in main else None

    def _require_main_world(self):
        if self._game() is None:
            return {"result": 1, "error": "Reclamation Algorithm run is inactive"}
        status = self.theme["status"]
        if status["isChallenge"] or ("isRift" in status and status["isRift"]):
            return {"result": 1, "error": "This action requires the main Reclamation world"}

    def _require_playable_world(self):
        if not active_challenge(self):
            return self._require_main_world()

    def leave_interrupted_battle(self):
        """Drop a battle whose report never came; its costs are not returned."""
        if active_reclamation_battle(self.extra):
            self.extra.pop(BATTLE_ATTEMPT_KEY)
        side = self.extra.get(SPECIAL_KEY, {})
        for kind in ("month", "race"):
            if kind in side and "finish" not in side[kind]:
                side.pop(kind)

    def _require_day_transition(self, *, challenge=False, rift=False):
        if not (rift and active_rift(self)):
            error = self._require_playable_world() if challenge else self._require_main_world()
            if error:
                return error
        return self._require_base()

    def _require_base(self):
        main = self.theme["main"]
        if "stage" not in main:
            return
        stages = main["stage"]["node"]
        game = self._game()
        home = self.detail["mapData"][game["mapId"]]["centerNodeId"]
        if home in stages and "base" in stages[home]:
            for _, base in stages[home]["base"]:
                if base["key"] == self.game_const["baseTrapId"] and base["isDead"]:
                    return {"result": 1, "error": "Restore a checkpoint after the base was destroyed"}

    def take_tier(self):
        """A day that begins plays on the chosen tier; its checkpoint keeps it."""
        self.extra[ECONOMY_TIER] = new_run_tier("sandbox_perm")

    def _world(self):
        world = {
            key: copy_mission_state(self.theme[key]) for key in WORLD_FIELDS if key in self.theme
        }
        for key in WORLD_EXTRA_FIELDS:
            if key in self.extra:
                world[key] = deepcopy(self.extra[key])
        return world

    def _restore_world(self, world):
        previous = self._world()
        for key in WORLD_EXTRA_FIELDS:
            previous.pop(key, None)
        state = {
            key: value for key, value in world.items()
            if key not in WORLD_EXTRA_FIELDS and key != LEGACY_RACE_TOKEN
        }
        # Keep removals and sibling updates in the same serialized player delta.
        state = {**dict.fromkeys(previous), **state}
        for key, part in EMPTY_PARTS.items():
            if key in state and state[key] is None:
                state[key] = deepcopy(part)
        apply_mission_changes(self.theme, previous, state)
        for key in WORLD_EXTRA_FIELDS:
            if key in world:
                self.extra[key] = deepcopy(world[key])
            else:
                self.extra.pop(key, None)
        refresh_repair_discount(self.theme)
        refresh_trap_limits(self.theme)

    def _save_daily(self, world):
        self.archive["daily"] = _snapshot_metadata(world, self.timestamp, -1)
        self.checkpoints["daily"] = world
        self.extra[ASSESSMENT_KEY] = self.checkpoints

    def _mode_runes(self, mode):
        if mode == V2_CHALLENGE_MODE:
            return []
        return [rune for rune in STANDARD_RUNES if rune in self.detail["runeDatas"]]

    def switch_mode(self, request):
        mode = request.get("mode")
        if type(mode) is not int or not 0 <= mode < len(self.detail["basicConst"]["diffList"]):
            return {"result": 1, "error": "Unknown Reclamation Algorithm difficulty"}
        if self._game() is not None:
            error = self._require_main_world()
            if error:
                return error
            _fill_missing(self.theme, {"buff": {"rune": {"global": [], "node": {}, "char": {}}}})
            runes = self.theme["buff"]["rune"]
            previous = runes["global"].copy()
            updated = [rune for rune in previous if rune not in STANDARD_RUNES]
            updated.extend(self._mode_runes(mode))
            if updated != previous:
                runes["global"] = updated
        status = self.theme["status"]
        if status["mode"] != mode:
            status["mode"] = mode
        return {}

    def create_game(self, _request):
        if self._game() is not None:
            return {}
        restart_mode(self.player_data, V2_TOPIC)
        self.take_tier()
        basic = self.detail["basicConst"]
        mode = self.theme["status"]["mode"]
        self.theme["status"] = {
            "state": ACTIVE, "ts": self.timestamp, "mode": mode, "exploreMode": True,
            "isRift": False, "isGuide": False, "isChallenge": False,
        }
        main = _start_main(self.detail)
        refresh_weather(main)
        self.theme["main"] = main
        self.theme["troop"] = {
            "squad": [{"slots": [], "tools": []} for _ in range(basic["totalSquadCnt"])],
            "food": {}, "usedChar": [],
        }
        self.theme["cook"] = {"drink": 0, "extraDrink": 0, "book": {}, "food": {}}
        self.theme["build"] = {"book": {}, "building": {}, "tactical": {}, "animal": {}}
        self.theme["buff"] = {"rune": {"global": self._mode_runes(mode), "node": {}, "char": {}}}
        refresh_encounters(self.theme, self.detail)
        self.summary["day"] = 1
        self.summary["inChallenge"] = False
        self.archive["save"] = []
        self.archive["nextLoadTs"] = 0
        self.archive["loadTimes"] = 0
        self.archive["loadTs"] = self.timestamp
        self.checkpoints = {}
        opened_zone = _grant_starter(self.theme, self.detail, self.checkpoints)
        if opened_zone is not None:
            record_v2_zone_unlock(self, opened_zone)
        begin_v2_progress(self.player_data, self.theme)
        if V2_STARTER_STAMP in self.checkpoints:
            self.extra[STORY_ORIGIN_KEY] = "ready"
        self.extra.pop(BATTLE_ATTEMPT_KEY, None)
        self.extra.pop(PEN_KEY, None)
        self.extra[SUPPLY_GROUPS_PAID] = 0
        daily = self._world()
        # Day-one rewind bypasses the intro, so it must retain a route out of the outposts.
        daily["main"]["map"]["node"][STARTER_HUNT_NODE]["state"] = 2
        self._save_daily(daily)
        offer_story_intro(self)
        offer_v2_guide(self, GAME_START_GUIDE)
        return {}

    def guide_load(self, request):
        if self._game() is None:
            self.create_game(request)
        error = self._require_main_world()
        if error:
            return error
        resume_closed_story(self)
        if self._game()["day"] == 1:
            self.theme["status"]["isGuide"] = True
            if not active_reclamation_battle(self.extra):
                offer_story_intro(self)
        return {}

    def discard_ap(self, _request):
        if active_rift(self):
            return discard_rift_ap(self)
        error = self._require_day_transition(challenge=True)
        if error:
            return error
        game = self._game()
        self.leave_interrupted_battle()
        if game["ap"]:
            game["ap"] = 0
        return {}

    def _next_world(self, *, ordinary=True):
        self.take_tier()
        world = self._world()
        main = world["main"]
        game = main["game"]
        day = game["day"]
        game["day"] = day + 1
        game["maxDay"] = max(game.get("maxDay", 0), day)
        game.setdefault("maxAp", 2)
        game["ap"] = game["maxAp"]
        region = main.setdefault("map", {})
        prior = region.get("season", _season(self.game_const, day))
        season = _season(self.game_const, day + 1) if ordinary else prior
        region["season"] = season
        main.setdefault("report", {})["daily"] = _daily_report(
            day, season_change=prior["type"] != season["type"],
        )
        rules = [DAY]
        if day % self.game_const["daysBetweenAssessment"] == 0:
            rules.append(WEEK)
        if prior["type"] != season["type"]:
            rules.append(SEASON)
        renew_blocks(main, rules)
        heal_leaders(main)
        refresh_weather(main, renew=prior["type"] != season["type"])
        world.setdefault("troop", {})["usedChar"] = []
        world["status"]["isGuide"] = False
        world["status"]["state"] = ACTIVE
        if ordinary:
            interval = self.game_const["daysBetweenAssessment"]
            if day % interval == 0:
                advance_supply_week(world, self.player_data["troop"]["chars"])
            advance_v2_base(world, self.detail, day + 1, interval)
            self.town_goods = advance_v2_missions(world, day + 1, self.detail)
        advance_reclamation_raids(world, self.detail)
        if ordinary:
            advance_rare_raids(world, self.detail)
            advance_rare_animals(world)
        advance_event_effects(world, self.detail)
        if ordinary:
            advance_story(world, self.detail, self.extra.get(STORY_ORIGIN_KEY))
            refresh_visitors(world, world, self.detail)
            expire_rift_order_visit(world)
            refresh_v2_missions(world, world, self.detail)
            refresh_encounters(world, self.detail)
        return world

    def settle_day(self, _request):
        """Close the settlement page, which the client opens after an assessment day has ended."""
        status = self.theme["status"]
        if status["state"] == SETTLE_DATE:
            status["state"] = ACTIVE
        return {}

    def _assess(self, day):
        if self.checkpoints.get("assessment_day") == day:
            return
        _fill_missing(self.theme["main"], {"report": {}})
        report = self.theme["main"]["report"]
        previous = {"settle": copy_mission_state(report["settle"])} if "settle" in report else {}
        apply_mission_changes(report, previous, {"settle": record_v2_assessment(self, day)})
        self.checkpoints["assessment_day"] = day

    def _save_assessment(self, day, world):
        limit = self.game_const["maxSaveCnt"]
        prior = self.archive["save"].copy() if "save" in self.archive else []
        kept = [save for save in prior if save["day"] != day][1 - limit:]
        occupied = {save["slot"] for save in kept}
        slot = next(index for index in range(limit) if index not in occupied)
        metadata = _snapshot_metadata(world, self.timestamp, slot)
        metadata["day"] = day
        # The client takes the last one as the latest, for its list and for the start of a trial.
        self.archive["save"] = [*kept, metadata]
        self.archive["daily"] = None
        known = self.checkpoints.get("assessments", {})
        self.checkpoints["assessments"] = {
            str(save["day"]): known[str(save["day"])]
            for save in kept if str(save["day"]) in known
        }
        self.checkpoints["assessments"][str(day)] = world
        self.checkpoints.pop("daily", None)
        self.extra[ASSESSMENT_KEY] = self.checkpoints

    def _record_ordinary_survival(self, day):
        if type(day) is not int:
            return
        record_v2_progress(self, day, ORDINARY_SURVIVAL_ACHIEVEMENTS)

    def next_day(self, _request):
        if active_rift(self):
            return next_rift_day(self)
        error = self._require_day_transition(challenge=True)
        if error:
            return error
        game = self._game()
        day = game["day"]
        if game["ap"] != 0:
            return {"result": 1, "error": "Reclamation Algorithm decisions remain"}
        self.leave_interrupted_battle()
        if active_challenge(self):
            return challenge_next_day(self)
        is_assessment = day % self.game_const["daysBetweenAssessment"] == 0
        if is_assessment:
            self._assess(day)
        close_story_intro(self)
        world = self._next_world()
        self._restore_world(world)
        self.summary["day"] = day + 1
        self.extra.pop("cur_node_id", None)
        if is_assessment:
            # The client shows the settlement and sends settleDay only in this state, already on the new day.
            self.theme["status"]["state"] = SETTLE_DATE
            self._save_assessment(day, world)
        else:
            self._save_daily(world)
        self._record_ordinary_survival(day)
        from .player_summary import record_mission

        daily = world["main"]["report"]["daily"]
        record_v2_new_day(self, daily["baseProduct"], self.town_goods)
        record_mission(self, daily["mission"])
        return {}

    def restore_checkpoint(self, world):
        additions = {}
        if "racing" not in world:
            additions["racing"] = copy_mission_state(self.theme["racing"])
            if LEGACY_RACE_TOKEN in world:
                additions["racing"]["token"] = world[LEGACY_RACE_TOKEN]
        if "riftInfo" not in world:
            additions["riftInfo"] = legacy_rift_info(self, world)
        self._restore_world({**world, **additions})
        refresh_v2_racing(self.theme)
        refresh_layouts(self.theme)
        v2_prosperity_balance(self.player_data, self.theme)

    def load(self, request):
        error = self._require_main_world()
        if error:
            return error
        if "day" not in request:
            return {}
        day = request["day"]
        if type(day) is not int or day < 1:
            return {"result": 1, "error": "Unknown Reclamation Algorithm checkpoint"}
        daily = self.checkpoints.get("daily")
        if _checkpoint_day(daily) == day:
            world = daily
            expected_day = day
        else:
            world = self.checkpoints.get("assessments", {}).get(str(day))
            expected_day = day + 1
        if _checkpoint_day(world) != expected_day:
            return {"result": 1, "error": "Reclamation Algorithm checkpoint is unavailable"}
        main = world["main"]
        if (
            main["game"].get("mapId") != self.game_const["mainMapId"] or not isinstance(main.get("map"), dict)
            or any(not isinstance(world.get(key), dict) for key in ("status", "base", "bank", "bag", "cook", "troop"))
            or world["status"].get("isChallenge") or world["status"].get("isRift")
            or not isinstance(world["bank"].get("coin"), dict)
        ):
            return {"result": 1, "error": "Invalid Reclamation Algorithm checkpoint"}
        if "nextLoadTs" in self.archive and self.timestamp < self.archive["nextLoadTs"]:
            return {"result": 1, "error": "Reclamation Algorithm load is cooling down"}

        from_day = self._game()["day"]
        close_story_intro(self)
        self.restore_checkpoint(world)
        self.theme["main"]["report"]["daily"] = _daily_report(from_day, is_load=True)
        target_day = world["main"]["game"]["day"]
        self.summary["day"] = target_day
        self.summary["inChallenge"] = self.theme["status"]["isChallenge"]
        self.archive["loadTs"] = self.timestamp
        self.archive["nextLoadTs"] = self.timestamp + LOAD_COOLDOWN
        loads = self.archive["loadTimes"] if "loadTimes" in self.archive else 0
        self.archive["loadTimes"] = loads + 1
        self.checkpoints.pop("assessment_day", None)
        self.extra.pop("cur_node_id", None)
        self.extra.pop(BATTLE_ATTEMPT_KEY, None)
        clear_side_battles(self.extra)
        for key in ("battle_days", "craft_days"):
            activity = self.checkpoints.get(key, {})
            for date in list(activity):
                if int(date) >= target_day:
                    del activity[date]
        removals = self.checkpoints.get("supply_removals", {})
        for char, date in list(removals.items()):
            if date >= target_day:
                del removals[char]
        if daily and _checkpoint_day(daily) != target_day:
            self.archive["daily"] = None
            self.checkpoints.pop("daily", None)
        return {}

    def settle_game(self, _request):
        from .player_summary import record_world

        if self._game() is None:
            return {}
        error = self._require_main_world()
        if error:
            return error
        tech = self.theme["tech"]
        development = self.detail["developmentData"]
        refund = tech["token"] + sum(
            development[tech_id]["tokenCost"]
            for tech_id in set(tech["unlock"].copy()) if tech_id in development
        )
        basic = self.detail["basicConst"]
        status = self.theme["status"]
        reset = {
            "status": {
                "ver": status["ver"], "state": 0, "isChallenge": False, "mode": status["mode"],
            },
            "base": {"baseLv": self.detail["baseUpdate"][0]["baseLevel"]},
            "quest": {"pending": [], "complete": []},
            "bag": {"material": {}, "craft": []},
            "bank": {
                "book": [],
                "coin": {basic["goldItemId"]: 0, basic["dimensioncoinItemId"]: 0},
            },
            "tech": {"token": refund, "cent": 0, "unlock": []},
        }
        record_world(self)
        self._restore_world(reset)
        self.archive["save"] = []
        self.archive["daily"] = None
        self.archive["nextLoadTs"] = 0
        self.archive["loadTimes"] = 0
        self.summary["day"] = 0
        self.summary["inChallenge"] = False
        self.extra.pop(ASSESSMENT_KEY, None)
        self.extra.pop(STORY_ORIGIN_KEY, None)
        self.extra.pop(BATTLE_ATTEMPT_KEY, None)
        clear_side_battles(self.extra)
        self.extra.pop("cur_node_id", None)
        return {}
