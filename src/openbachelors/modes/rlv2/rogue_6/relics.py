"""The held relics of 黑流树海 whose effects the server applies on the route."""
from random import Random

from ..game import RUN_PROGRESS, opening_roguelike_theme, record_opening_roguelike_fact
from .scrap import (
    add_blackflow_scrap, blackflow_scrap_progress, current_blackflow_scrap, discard_blackflow_scrap,
    pioneer_scrap_draw,
)
from .seeds import apply_blackflow_goods
from .ending_4 import BLACKFLOW_SUN
from ..effects import Relic, RelicEffect
from ..relics import (
    add_relic_layers, due_layer_rewards, relic_fields, relic_layers, set_relic_layers,
)
from ..recruit import mark_relic_spent


BLACKFLOW_RELIC_SHOPS = "blackflowRelicShops"
BLACKFLOW_LAYER_REWARDS = "blackflowLayerRewards"
# Local chance per layer of 黑流树海笔记; no source gives it.
NOTEBOOK_PERCENT = 2


class BlackflowRelicMixin:
    """Hooks of the Blackflow manager; layers and pickups go through the shared relic code."""

    def add_run_relic(self, item_id):
        slot = super().add_run_relic(item_id)
        if self.player_data.is_opening and self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            self.pay_blackflow_pickup(current, slot, item_id)
            self.refresh_blackflow_relics(current)
        return slot

    def pay_blackflow_pickup(self, current, slot, item_id):
        theme = opening_roguelike_theme(self.theme_id)
        if "scrap" not in current["module"] or theme["items"][item_id]["type"] != "RELIC":
            return
        scrap, progress = current["module"]["scrap"], blackflow_scrap_progress(self.player_data)
        seed = f"{self.procedural_seed()}:{slot}:{item_id}"
        for index, (_, buff) in enumerate(theme["relics"][item_id]["buffs"] if item_id in theme["relics"] else ()):
            fields = {row["key"]: row for _, row in buff["blackboard"]}
            if buff["key"] == "immediate_reward":
                resource, count = fields["id"]["valueStr"], int(fields["count"]["value"])
                if resource.startswith("pool_scrap_"):
                    for number in range(count):
                        item = pioneer_scrap_draw(resource, f"{seed}:{index}:{number}", start=current["game"]["start"])
                        add_blackflow_scrap(scrap, progress, item)
                elif resource in theme["items"] and theme["items"][resource]["type"] == "MAX_WEIGHT":
                    scrap["limit"] += count
            elif buff["key"] == "scrap_fill_up":
                for _ in range(scrap["limit"] - len(scrap["inventory"])):
                    add_blackflow_scrap(scrap, progress, fields["id"]["valueStr"])
            elif buff["key"] == "rand_gain_char_buff":
                self.give_random_char_buff(current, fields, seed)

    def give_random_char_buff(self, current, fields, seed):
        buff_id = fields["char_buff_list"]["valueStr"]
        troop = current["troop"]["chars"]
        chars = sorted(
            inst_id for inst_id, char in troop if "charBuff" not in char or buff_id not in char["charBuff"].copy()
        )
        for inst_id in Random(seed).sample(chars, min(int(fields["count"]["value"]), len(chars))):
            char = troop[inst_id]
            char["charBuff"] = [*(char["charBuff"].copy() if "charBuff" in char else ()), buff_id]

    def refresh_blackflow_relics(self, current):
        """Recount the node kinds met and reveal what a held relic keeps in sight."""
        facts = self.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
        # 流窜的“居民” are marks on a node, not a kind of their own.
        kinds = {fact["nodeType"] for fact in facts if fact["kind"] == "node_enter"} - {"BATTLE_SAVAGE"}
        quiet = {kind for kind in kinds if not kind.startswith("BATTLE_")}
        set_relic_layers(
            opening_roguelike_theme(self.theme_id), current, "layer_meet_node_types",
            lambda fields: len(quiet if "node" in fields else kinds),
        )
        self.reveal_blackflow_held(current)

    def reveal_blackflow_held(self, current):
        """Reveal the merchants, or every node of a floor, that held relics keep in sight."""
        theme = opening_roguelike_theme(self.theme_id)
        zones, zone_key = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
        if zone_key not in zones:
            return
        opened = any(
            zones[zone_key]["id"] in fields["force_clear_zones"]["valueStr"].split(",")
            for fields in relic_fields(theme, current["inventory"], "map_gen_delta") if "force_clear_zones" in fields
        )
        if not opened and next(relic_fields(theme, current["inventory"], "immediate_zone_clear"), None) is None:
            return
        count = 0
        for _, node in zones[zone_key]["nodes"]:
            if "visibility" in node and node["visibility"] and (
                opened or self.node_type_name(node) in ("SHOP", "SCRAP_SHOP")
            ):
                node["visibility"] = 0
                count += 1
        if count:
            apply_blackflow_goods(
                current, self.player_data.extra_save.save_obj[RUN_PROGRESS], "reveal", count=count,
            )

    def move_cursor(self, position):
        moved = super().move_cursor(position)
        if moved and self.has_blackflow_route():
            current = self.player_data["rlv2"]["current"]
            if self.node_type_name(self.get_current_node()) == "SCRAP_SHOP":
                self.count_blackflow_shop(current)
            self.refresh_blackflow_relics(current)
        return moved

    def move_to_shop(self):
        # The shop on the starting cell opens without a move.
        super().move_to_shop()
        if self.has_blackflow_route():
            self.count_blackflow_shop(self.player_data["rlv2"]["current"])

    def count_blackflow_shop(self, current):
        theme = opening_roguelike_theme(self.theme_id)
        if next(relic_fields(theme, current["inventory"], "layer_node_in"), None) is None:
            return
        key = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        visited = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(BLACKFLOW_RELIC_SHOPS, [])
        if key not in visited:
            visited.append(key)
            add_relic_layers(theme, current, "layer_node_in")
            self.pay_blackflow_layer_rewards(current, "NODE_INTO")

    def count_blackflow_stage(self, current, stage_id, *, pursuit=False):
        """Count a won battle for the relics which watch its stage, or every pursuit."""
        theme = opening_roguelike_theme(self.theme_id)
        add_relic_layers(theme, current, "layer_pass_stage", stage_id=stage_id)
        if pursuit:
            add_relic_layers(theme, current, "layer_zone_end_battle")
        self.pay_blackflow_layer_rewards(current, "AFTER_BATTLE")

    def pay_blackflow_layer_rewards(self, current, trig):
        theme = opening_roguelike_theme(self.theme_id)
        for source, reward in list(due_layer_rewards(theme, current["inventory"], trig)):
            paid = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(BLACKFLOW_LAYER_REWARDS, [])
            if source in paid:
                continue
            paid.append(source)
            self.add_run_relic(reward)
            record_opening_roguelike_fact(self.player_data, "item_gain", itemId=reward, count=1, source="relic")

    def add_notebook_relic(self, current, reward):
        """One more relic to take after a battle, by a chance which grows with the layer of 黑流树海笔记."""
        theme = opening_roguelike_theme(self.theme_id)
        layer = sum(layer for layer, _ in relic_layers(theme, current["inventory"], "drop_extra_pool"))
        rng = Random(f"{self.blackflow_incident_seed(current)}:notebook")
        if rng.randrange(100) >= layer * NOTEBOOK_PERCENT:
            return
        groups = reward["rewards"]
        offered = {item["id"] for group in groups for item in group["items"]}
        candidates = [item_id for item_id, _ in self.blackflow_relic_candidates(current) if item_id not in offered]
        if candidates:
            groups.append({
                "index": len(groups), "done": False, "items": [{"sub": 0, "id": rng.choice(candidates), "count": 1}],
            })

    def survive_defeat(self, current, stage):
        """Spend a relic which keeps the run alive after a lost battle other than a boss."""
        if stage["isBoss"]:
            return False
        theme = opening_roguelike_theme(self.theme_id)
        for slot, held in current["inventory"]["relic"]:
            if held["id"] not in theme["relics"] or "spent" in held and held["spent"]:
                continue
            for _, buff in theme["relics"][held["id"]]["buffs"]:
                if buff["key"] != "battle_fail_protect":
                    continue
                gain = int(next(row["value"] for _, row in buff["blackboard"] if row["key"] == "hp"))
                hp = current["player"]["property"]["hp"]
                hp["current"] = max(1, min(hp["max"], hp["current"] + gain))
                mark_relic_spent(current, slot)
                # The client's relic row shows a used relic by this field.
                current["inventory"]["relic"][slot]["used"] = True
                progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
                # A lost excavation can be tried again on the next island.
                if (route := progress.get(BLACKFLOW_SUN)) and route["phase"] == "ashPit":
                    progress[BLACKFLOW_SUN] = {**route, "phase": "prayer"}
                return True
        return False

    def blackflow_free_landing(self, current):
        """Whether the open vehicle move is the last one of a part and costs no action point."""
        theme = opening_roguelike_theme(self.theme_id)
        if next(relic_fields(theme, current["inventory"], "vehicle_move_no_ap_cost"), None) is None:
            return False
        inventory = current_blackflow_scrap(self.player_data)["inventory"]
        inst_id = self.vehicle_landing["instId"]
        return inst_id in inventory and inventory[inst_id]["useCnt"] == 1

    def replace_broken_vehicle(self, current, inst_id):
        theme = opening_roguelike_theme(self.theme_id)
        for fields in list(relic_fields(theme, current["inventory"], "immediate_reward_on_vehicle_broken")):
            item_id = pioneer_scrap_draw(
                fields["id"]["valueStr"], f"{self.procedural_seed()}:{inst_id}:broken",
                start=current["game"]["start"],
            )
            add_blackflow_scrap(current["module"]["scrap"], blackflow_scrap_progress(self.player_data), item_id)

    def discard_scrap(self, payload):
        """Discard a part and pay what a held relic gives for it, rounded up."""
        scrap = current_blackflow_scrap(self.player_data)
        inst_id = payload.get("instId")
        value = 0
        if scrap is not None and isinstance(inst_id, str) and inst_id in scrap["inventory"]:
            value = scrap["inventory"][inst_id]["value"]
        result = discard_blackflow_scrap(self.player_data, payload, self.refresh_trade_recycle_goods)
        if result.get("result") != 1:
            current = self.player_data["rlv2"]["current"]
            theme = opening_roguelike_theme(self.theme_id)
            for fields in relic_fields(theme, current["inventory"], "scrap_discard_reward"):
                gold = int(-(-value * fields["ratio_value"]["value"] // 1))
                current["player"]["property"]["gold"] += gold
                record_opening_roguelike_fact(
                    self.player_data, "item_gain", itemId=fields["id"]["valueStr"], count=gold, source="relic",
                )
        return result


def _parts_owned(theme, current, fields):
    return len(current["module"]["scrap"]["inventory"]) if "scrap" in current["module"] else 0


# The layers only this theme counts; rogue_1 has a layer_node_in of its own, which the client counts.
EFFECTS = (
    *(
        RelicEffect(id=key, pooled=False, counted=True, counted_in="rogue_6")
        for key in ("layer_node_in", "layer_pass_stage", "layer_zone_end_battle")
    ),
    RelicEffect(id="layer_scrap_owned", pooled=False, owned_layer=_parts_owned),
)

# On the route: relics only an ordinary run serves, the artifacts which drop at random among them.
RELICS = (
    Relic(id="rogue_6_relic_cargo_13", handed_out=True),
    *(
        Relic(id=f"rogue_6_relic_{suffix}", on_route=True)
        for suffix in (
            "cargo_1", "cargo_2", "cargo_4", "cargo_5", "cargo_6", "cargo_7", "cargo_8", "cargo_9", "cargo_15",
            "cargo_16", "cargo_18", "cargo_21", "assign_15", "fight_20", "artifact_1", "artifact_3", "artifact_6",
            "artifact_7",
        )
    ),
)
