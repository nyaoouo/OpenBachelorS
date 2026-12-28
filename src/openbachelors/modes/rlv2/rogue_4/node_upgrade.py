"""rogue_4 萨卡兹的无终奇语, module NODE_UPGRADE: 印象固化 (modules.rogue_4.nodeUpgrade).

What the steps of 诡意行商 change in the shop stands in shop.py, the odds of 去伪存真 in alchemy.py.
"""
from random import Random

from ..base import ThemeModule
from ..challenge_map import REST
from ..game import RUN_PROGRESS, roguelike_pending, roguelike_theme, record_roguelike_fact
from ..meta import refresh_roguelike_shop_bank
from ..progress import ORDINARY_MODES
from ..relic_unlock import UNLOCKED_RELICS, parse
from ..rest import SAFE_CORNER_NODES, SafeCornerNodes
from ..route import theme_module
from ..side_route import add_side_route
from .duel import DUEL
from .nodes import thought_pool


THEME = "rogue_4"
# Torappu.RoguelikeEventType numbers of the node types the table upgrades.
NODE_TYPES = {16: "REST", 4096: "BATTLE_SHOP", 131072: "ALCHEMY"}
# Step -> (node type name, item id or kind of 思绪, count) paid on entering the node.
ENTRY_GIFTS = {
    "temp_update_1": ("REST", "rogue_4_shield", 3),
    "temp_update_6": ("SHOP", "rogue_4_gold", 3),
    "temp_update_7": ("ALCHEMY", "WISH", 1),
    "temp_update_8": ("ALCHEMY", "INSPIRATION", 1),
    "temp_update_9": ("ALCHEMY", "rogue_4_fragment_I_1", 1),
}
THOUGHTS = ("WISH", "INSPIRATION")
MORE_OPTIONS_STEP, MORE_OPTIONS = "temp_update_2", 5
HELPER_STEP = "temp_update_3"
HELPER_CHOICE, HELPER_REWARD = "choice_ro4_rest3_11", ("rogue_4_recruit_ticket_all", 1)
PATHS_STEP = "node_update_5"
# 予人安眠, for the 灌铅胸牌 of the bag.
MOURN_CHOICE, BADGE = "choice_ro4_rest4_11", "rogue_4_fragment_D_09"
MOURN_REWARDS = (("rogue_4_population", 3), ("rogue_4_max_weight", 3), ("rogue_4_upgrade_ticket_all", 1))
# §1 of 安全的角落 also ends the 年代.
CLEARING_CHOICE = "choice_ro4_rest1_5"
# §1 to §4 of 安全的角落 put a better option in the place of one of the usual ones.
BETTER_CHOICES = {
    "choice_ro4_rest1_1": ("node_update_1", CLEARING_CHOICE, ("rogue_4_hpmax", 3)),
    "choice_ro4_rest1_7": ("node_update_2", "choice_ro4_rest1_8", ("rogue_4_fragment_I_1", 3)),
    "choice_ro4_rest1_9": ("node_update_3", "choice_ro4_rest1_10", ("rogue_4_max_weight", 3)),
    "choice_ro4_rest1_4": ("node_update_4", "choice_ro4_rest1_6", ("rogue_4_squad_capacity", 2)),
}


def table():
    return theme_module(THEME, "nodeUpgrade")["nodeUpgradeDataMap"]


def initialize(current, unlocked, seed):
    """The module of an ordinary run; unlocked maps a node type to the account's permanent steps."""
    infos = {}
    for node_type, row in table():
        temporary = Random(f"{seed}:node-temp:{node_type}").choice(
            [item["upgradeId"] for _, item in row["tempItemList"]]
        )
        infos[node_type] = {"tempUpgrade": temporary, "upgradeList": unlocked.get(node_type, [])}
    current["module"]["nodeUpgrade"] = {"nodeTypeInfoMap": infos}


def next_step(node_type, upgrade_list, temporary):
    """(upgrade id, cost in ideas, permanent) of what the node type offers next, or None."""
    row = table()[node_type]
    for item in sorted(row["permItemList"].copy(), key=lambda item: item["nodeLevel"]):
        if item["upgradeId"] not in upgrade_list:
            return item["upgradeId"], item["costItemCount"], True
    for _, item in row["tempItemList"]:
        if item["upgradeId"] == temporary and temporary not in upgrade_list:
            return item["upgradeId"], item["costItemCount"], False
    return None


def upgraded(current, upgrade_id):
    """Whether the run has this permanent or temporary step of 印象固化."""
    module = current["module"]
    if "nodeUpgrade" not in module:
        return False
    return any(
        upgrade_id in info["upgradeList"].copy() for _, info in module["nodeUpgrade"]["nodeTypeInfoMap"]
    )


def opened_relics(infos):
    """Ids of the locked relics whose text asks for no more permanent steps of a node than the run has."""
    steps = {}
    for node_type, info in infos:
        bought = info["upgradeList"].copy()
        for _, item in table()[node_type]["permItemList"]:
            name = item["nodeName"].partition("§")[0]
            steps[name] = steps.get(name, 0) + (item["upgradeId"] in bought)
    for item_id, item in roguelike_theme(THEME)["items"]:
        condition = parse(item["unlockCondDesc"]) if item["unlockCondDesc"] else None
        if condition is not None and condition[0] == "node_upgrades" and steps.get(condition[1], 0) >= condition[2]:
            yield item_id


def draw_corner_paths(zone, node_index):
    """§5: side routes between a 安全的角落 and the nodes above and below it."""
    nodes = zone["nodes"] if isinstance(zone["nodes"], dict) else zone["nodes"].copy()
    for node in list(nodes.values()):
        if node["type"] != REST:
            continue
        x, y = node["pos"]["x"], node["pos"]["y"]
        column = {other["pos"]["y"]: other["type"] for other in nodes.values() if other["pos"]["x"] == x}
        rows = list(column)
        above = max((row for row in rows if row < y), default=None)
        below = min((row for row in rows if row > y), default=None)
        for row in (above, below):
            if row is not None and column[row] != DUEL:
                add_side_route(zone, node_index, x, y, row, key=True)


class UpgradedCorner(SafeCornerNodes):
    """安全的角落 of a run, with what its steps of 印象固化 change."""

    def content(self, route):
        corner = super().content(route)
        if corner is None:
            return None
        current = route.player_data["rlv2"]["current"]
        first = {}
        for choice, reward in corner["first"].items():
            if choice in BETTER_CHOICES and upgraded(current, BETTER_CHOICES[choice][0]):
                _, choice, reward = BETTER_CHOICES[choice]
            first[choice] = reward
        count = MORE_OPTIONS if upgraded(current, MORE_OPTIONS_STEP) else corner["count"]
        return {**corner, "first": first, "count": count}

    def choices(self, route, corner, scene_id, record):
        offer = super().choices(route, corner, scene_id, record)
        if scene_id != corner["enter"]:
            return offer
        if upgraded(route.player_data["rlv2"]["current"], HELPER_STEP):
            offer = [*offer, HELPER_CHOICE]
        return [*offer, MOURN_CHOICE] if BADGE in route.held_thoughts() else offer

    def rewards(self, route, scene_id, choice_id, record):
        if choice_id == HELPER_CHOICE:
            return [HELPER_REWARD]
        if choice_id == MOURN_CHOICE:
            return list(MOURN_REWARDS)
        return super().rewards(route, scene_id, choice_id, record)

    def costs(self, route, scene_id, choice_id, record):
        return [(BADGE, 1)] if choice_id == MOURN_CHOICE else []

    def chosen(self, route, record, scene_id, choice_id):
        if choice_id == CLEARING_CHOICE:
            route.clear_disaster(route.player_data["rlv2"]["current"])
        return super().chosen(route, record, scene_id, choice_id)


CORNER = UpgradedCorner()


class NodeUpgradeMixin:
    """What a rogue_4 run does for 印象固化."""

    def start_node_upgrade(self, rlv2_obj, progress):
        game = rlv2_obj["game"]
        if game["mode"] in ORDINARY_MODES and not game["predefined"]:
            collect = self.player_data["rlv2"]["outer"][self.theme_id]["collect"]
            steps = collect["nodeUpgrade"] if "nodeUpgrade" in collect else {}
            unlocked = {node_type: row["unlockList"].copy() for node_type, row in steps.copy().items()}
            initialize(rlv2_obj, unlocked, progress["map_seed"])
            self.open_step_relics(rlv2_obj["module"]["nodeUpgrade"]["nodeTypeInfoMap"].items(), progress)

    def open_step_relics(self, infos, progress):
        """The relics of §4 of 诡意行商 and §2 and §4 of 去伪存真 join the random pool of the run."""
        held = progress.get(UNLOCKED_RELICS, [])
        progress[UNLOCKED_RELICS] = sorted({*held, *opened_relics(infos)})

    def rlv2_upgradeNode(self):
        current = self.player_data["rlv2"]["current"]
        if not self.fragment_actions_open(current) or "nodeUpgrade" not in current["module"]:
            return self.unavailable_theme_action()
        node_type = self.request_json.get("nodeType")
        if type(node_type) is int:
            node_type = NODE_TYPES.get(node_type)
        infos = current["module"]["nodeUpgrade"]["nodeTypeInfoMap"]
        if not isinstance(node_type, str) or node_type not in infos:
            return self.unavailable_theme_action()
        info = infos[node_type]
        step = next_step(node_type, info["upgradeList"].copy(), info["tempUpgrade"])
        if step is None:
            return self.unavailable_theme_action()
        upgrade_id, cost, permanent = step
        payment = self.idea_payment(current, cost)
        if payment is None:
            return self.unavailable_theme_action()
        self.spend_fragments(current["module"]["fragment"], payment)
        info["upgradeList"] = [*info["upgradeList"].copy(), upgrade_id]
        if permanent:
            self.keep_upgrade(node_type, upgrade_id)
            self.open_step_relics(infos, self.player_data.extra_save.save_obj[RUN_PROGRESS])
        self.record_node_fact("perm_upgrade" if permanent else "temp_upgrade", upgradeId=upgrade_id)
        if upgrade_id == PATHS_STEP:
            self.open_corner_paths()
        if roguelike_pending(current, "SHOP") is not None:
            self.mark_refreshable_shop(current)
            refresh_roguelike_shop_bank(self.player_data)
        # A 安全的角落 already open shows its options anew.
        pending = roguelike_pending(current, "SCENE")
        corner = CORNER.content(self)
        if pending is not None and corner is not None and pending["content"]["scene"]["id"] == corner["enter"]:
            self.show_story_scene(corner["enter"])

    def keep_upgrade(self, node_type, upgrade_id):
        collect = self.player_data["rlv2"]["outer"][self.theme_id]["collect"]
        if "nodeUpgrade" not in collect:
            collect["nodeUpgrade"] = {}
        if node_type not in collect["nodeUpgrade"]:
            collect["nodeUpgrade"][node_type] = {"unlockList": []}
        row = collect["nodeUpgrade"][node_type]
        if upgrade_id not in row["unlockList"].copy():
            row["unlockList"] = [*row["unlockList"].copy(), upgrade_id]

    def open_corner_paths(self):
        """The paths of §5 on the floor the player is on."""
        current = self.player_data["rlv2"]["current"]
        zones = current["map"]["zones"]
        key = str(current["player"]["cursor"]["zone"])
        if key in zones:
            draw_corner_paths(zones[key], self.get_node_idx)

    def place_side_routes(self, zone, floor):
        super().place_side_routes(zone, floor)
        if upgraded(self.player_data["rlv2"]["current"], PATHS_STEP):
            draw_corner_paths(zone, self.get_node_idx)

    def hosted_content(self, scene_id):
        content = super().hosted_content(scene_id)
        return CORNER if content is SAFE_CORNER_NODES else content

    def grant_step_gifts(self, current, theme, node):
        """What the temporary steps give each time the player enters a node of their type."""
        for step, (node_type, item_id, count) in ENTRY_GIFTS.items():
            if self.node_type_name(node) != node_type or not upgraded(current, step):
                continue
            if item_id in THOUGHTS:
                cursor = current["player"]["cursor"]
                rng = Random(f"{self.procedural_seed()}:step-gift:{cursor['zone']}:{node['index']}")
                item_id = rng.choice(thought_pool((item_id,)))
            self.grant_band_item(current, theme, item_id, count)
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=item_id, count=count, source="node_upgrade",
            )

    def corner_rolled(self, current, kind):
        if kind == "REST" and upgraded(current, PATHS_STEP):
            self.open_corner_paths()


ENTRY = ThemeModule(id="NODE_UPGRADE")
