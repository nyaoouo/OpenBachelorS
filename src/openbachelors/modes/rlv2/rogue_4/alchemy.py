"""rogue_4 萨卡兹的无终奇语: 去伪存真, part of module FRAGMENT (alchemyData and alchemyFormulaData)."""
from math import inf
from random import Random

from ...run_economy import economy
from ..game import roguelike_pending, roguelike_theme, record_roguelike_fact
from ..items import available_run_relics
from ..relic_draw import draw_relics
from ..relic_gifts import gifts
from ..route import theme_module
from . import node_upgrade
from .disaster import more_failures
from .relics import INTERPRETED
from .rules import ALCHEMY


THEME = "rogue_4"
FAIL_ITEM = "rogue_4_fragment_D_15"
FAIL_STEP, RARE_STEP, RAISED_STEP = "node_update_13", "node_update_11", "node_update_15"


def ingredients(current, indices):
    """The two different unused pieces the request names, or None."""
    if not isinstance(indices, list) or len(indices) != 2 or indices[0] == indices[1]:
        return None
    fragments = current["module"]["fragment"]["fragments"]
    if any(index not in fragments or fragments[index]["used"] for index in indices):
        return None
    return [fragments[index] for index in indices]


def fixed_result(piece_ids):
    """What a fixed formula of the two pieces gives, or None."""
    for _, row in theme_module(THEME, "fragment")["alchemyFormulaData"]:
        if sorted(row["fragmentIds"].copy()) == sorted(piece_ids):
            item = {"id": row["rewardId"], "count": row["rewardCount"]}
            return {"items": [item], "isSSR": row["rewardItemType"] == "RELIC", "isFail": False}
    return None


def recipe(piece_ids, values, held):
    """The client's choice: the first row of these types whose square sum the values reach, then a squad's override."""
    module = theme_module(THEME, "fragment")
    types = sorted(module["fragmentData"][piece_id]["type"] for piece_id in piece_ids)
    total = sum(value * value for value in values)
    rows = module["alchemyData"]
    row = next(
        (row for _, row in rows
         if sorted(row["fragmentTypeList"].copy()) == types and row["fragmentSquareSum"] <= total),
        None,
    )
    if row is not None and row["overrideRecipeId"] and not held.isdisjoint(row["overrideConditionBandIds"].copy()):
        row = rows[row["overrideRecipeId"]]
    return row


def random_result(row, rng, current, relics):
    """Outcome of a recipe without fixed product; relics are (id, rarity) the run may still get."""
    fail_chance = economy("alchemy.fail_chance")[node_upgrade.upgraded(current, FAIL_STEP)] + more_failures(current)
    if rng.random() < fail_chance:
        return {"items": [{"id": FAIL_ITEM, "count": 1}], "isSSR": False, "isFail": True}
    rare = node_upgrade.upgraded(current, RARE_STEP) and rng.random() < (
        economy("alchemy.rare_chance")[node_upgrade.upgraded(current, RAISED_STEP)]
    )
    kind = rng.choices(
        ("RELIC", "SHIELD", "POPULATION"), (row["relicProp"], row["shieldProp"], row["populationProp"]),
    )[0]
    rarity = "SUPER_RARE" if rare else row["poolRarity"]
    if rare or kind == "RELIC":
        pool = [relic for relic in relics if relic[1] == rarity] or relics
        if pool:
            picked = draw_relics(rng, pool, 2 if kind == "RELIC" else 1, economy("event.relic_rarity"))
            return {"items": [{"id": item_id, "count": 1} for item_id, _ in picked], "isSSR": rare, "isFail": False}
        kind = "POPULATION"
    item = {"id": f"{THEME}_{kind.lower()}", "count": economy("alchemy.amounts")[row["poolRarity"]]}
    return {"items": [item], "isSSR": False, "isFail": False}


def alchemy_pending(locked=False):
    # The client says of a node which cannot interpret that 哲学年代 closes it.
    return {"index": "e_24", "type": "ALCHEMY", "content": {"alchemy": {"canAlchemy": not locked}}}


def reward_pending(result):
    return {"index": "e_25", "type": "ALCHEMY_REWARD", "content": {"alchemyReward": result}}


def place(zone, node_index, node_type):
    """Add the 去伪存真 of a short floor on a free row of column two; no other node is taken from the floor."""
    nodes = zone["nodes"]
    row = next((y for y in range(1, 4) if node_index(2, y) not in nodes), None)
    if row is None or node_index(2, 0) not in nodes:
        return
    node = {"index": node_index(2, row), "pos": {"x": 2, "y": row}, "type": node_type}
    node["next"] = [dict(line) for line in nodes[node_index(2, 0)]["next"]]
    nodes[node["index"]] = node
    for other in nodes.values():
        if other["pos"]["x"] == 1:
            other["next"].append(dict(node["pos"]))


class AlchemyMixin:
    """What a rogue_4 run does for 去伪存真."""

    def hosted_kinds(self, floor):
        kinds = super().hosted_kinds(floor)
        return kinds if kinds is None else {**kinds, "alchemy": (ALCHEMY, inf)}

    def place_side_routes(self, zone, floor):
        # The hosted nodes have taken their rows by now.
        if (
            floor in economy("alchemy.floors") and zone["id"] == f"zone_{floor}"
            and all(node["type"] != ALCHEMY for node in zone["nodes"].values())
        ):
            place(zone, self.get_node_idx, ALCHEMY)
        super().place_side_routes(zone, floor)

    def open_route_node(self, node_type_int):
        if node_type_int != ALCHEMY:
            return False
        current = self.player_data["rlv2"]["current"]
        current["player"]["state"] = "PENDING"
        current["player"]["pending"] = [alchemy_pending(self.locks_alchemy(current))]
        return True

    def node_type_name(self, node):
        if node["type"] == ALCHEMY:
            return "ALCHEMY"
        return super().node_type_name(node)

    def rlv2_alchemy(self):
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "ALCHEMY")
        if pending is None:
            return self.unavailable_theme_action()
        if self.request_json.get("leave"):
            self.finish_story_scene()
            return
        if not pending["content"]["alchemy"]["canAlchemy"]:
            return self.unavailable_theme_action()
        indices = self.request_json.get("fragmentIndex")
        selected = ingredients(current, indices)
        if selected is None:
            return self.unavailable_theme_action()
        piece_ids = [piece["id"] for piece in selected]
        result = fixed_result(piece_ids) or self.random_alchemy(current, indices, selected)
        if result is None:
            return self.unavailable_theme_action()
        for item in result["items"]:
            if item["id"] == f"{THEME}_shield":
                item["count"] *= economy("alchemy.shield_factor")
        self.spend_fragments(
            current["module"]["fragment"],
            {"usedIds": indices, "spentWeight": sum(piece["weight"] for piece in selected)},
        )
        gained = gifts(roguelike_theme(self.theme_id), current["inventory"], INTERPRETED)
        self.pay_relic_items(current, list(gained))
        current["player"]["pending"] = [reward_pending(result), alchemy_pending()]
        self.record_node_fact("alchemy", fragmentIds=piece_ids)

    def random_alchemy(self, current, indices, selected):
        theme = roguelike_theme(self.theme_id)
        held = {relic["id"] for _, relic in current["inventory"]["relic"]}
        row = recipe(
            [piece["id"] for piece in selected], [piece["value"] for piece in selected], held,
        )
        if row is None:
            return None
        relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
        # Bag ids are never reused, so each pair is drawn once in a run.
        rng = Random(f"{self.procedural_seed()}:alchemy:{':'.join(sorted(indices))}")
        return random_result(row, rng, current, relics)

    def rlv2_alchemyReward(self):
        current = self.player_data["rlv2"]["current"]
        pending = roguelike_pending(current, "ALCHEMY_REWARD")
        if pending is None:
            return self.unavailable_theme_action()
        items = pending["content"]["alchemyReward"]["items"].copy()
        index = self.request_json.get("index")
        if type(index) is not int or not 0 <= index < len(items):
            return self.unavailable_theme_action()
        item_id, count = items[index]["id"], items[index]["count"]
        theme = roguelike_theme(self.theme_id)
        if theme["items"][item_id]["type"] == "RELIC":
            self.add_run_relic(item_id)
        else:
            self.grant_band_item(current, theme, item_id, count)
        current["player"]["pending"] = [alchemy_pending()]
        record_roguelike_fact(
            self.player_data, "item_gain", itemId=item_id, count=count, source="alchemy",
        )
        self.record_node_fact("alchemy_complete")
