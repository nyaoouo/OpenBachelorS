"""行动奖励: the choice between the squad and the tickets of a run whose last one passed enough floors."""
from random import Random

from ..run_economy import economy
from . import theme_of
from .game import RUN_PROGRESS, record_roguelike_fact, roguelike_pending, roguelike_theme
from .incident_events import ALL, POOL_PREFIX
from .items import available_run_relics
from .nodes import node_scene
from .progress import FLOORS_PASSED, ORDINARY_MODES
from .relic_draw import draw_relics
from .scene import client_reward_preview


# Run progress: {"offer": options shown, "picks": choices left, "taken": options taken, "tickets": slots gained here}.
SUPPORT = "initSupport"
ONE, SEVERAL = "GAME_INIT_SUPPORT", "GAME_INIT_SUPPORT_MULTI"
CONTENT = {ONE: "initSupport", SEVERAL: "initSupportMulti"}
# pool id of an option -> the rarity of its relic
RELIC_POOLS = {"pool_relic": None, "pool_relic_normal": "NORMAL", "pool_relic_rare": "RARE"}


def insert_opening_page(current, page):
    """Add a page after the choice of the squad and number the steps of all pages anew."""
    pages = current["player"]["pending"].copy()
    pages.insert(1, page)
    for number, each in enumerate(pages, 1):
        [content] = each["content"].values()
        content["step"] = [number, len(pages)]
    current["player"]["pending"] = pages


class InitSupportRoute:
    """The page in a run; can_pay, pay_node_cost, credit_node_reward and resolve_node_pool are those of the season."""

    def init_support_extras(self, progress):
        """When a run which gets the page starts: (choices more than one, ids of options shown besides the drawn)."""
        return 0, ()

    def add_init_support(self, current, progress):
        """Once in createGame, after the season has set up the new run."""
        support = theme_of(self.theme_id).init_support
        game = current["game"]
        passed = self.player_data.extra_save.save_obj.get(FLOORS_PASSED, {}).get(self.theme_id, 0)
        if (
            support is None or game["mode"] not in ORDINARY_MODES or game["predefined"]
            or passed < economy("support.floors_passed")
        ):
            return
        choices = roguelike_theme(self.theme_id)["choices"]
        drawable = [row[0] for row in support.options if not choices[row[0]]["isHiddenChoice"]]
        drawn = Random(f"{progress['map_seed']}:init-support").sample(drawable, economy("support.options"))
        more, forced = self.init_support_extras(progress)
        shown = [row[0] for row in support.options if row[0] in drawn or row[0] in forced]
        progress[SUPPORT] = {"offer": shown, "picks": 1 + more, "taken": [], "tickets": []}
        kind = SEVERAL if more else ONE
        insert_opening_page(current, {"index": "e_3", "type": kind, "content": {CONTENT[kind]: {"step": []}}})

    def support_state(self):
        """The record of the page, None in a run without one."""
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS) if self.player_data.is_opening else None
        return progress[SUPPORT] if progress and SUPPORT in progress else None

    def support_page(self, current):
        return roguelike_pending(current, ONE) or roguelike_pending(current, SEVERAL)

    def support_row(self, choice_id):
        return next(row for row in theme_of(self.theme_id).init_support.options if row[0] == choice_id)

    def support_costs(self, current, choice_id):
        """The costs of an option now, None while the run cannot pay them."""
        items, costs = roguelike_theme(self.theme_id)["items"], []
        for item_id, count in self.support_row(choice_id)[1]:
            kind = items[item_id]["type"]
            if count == ALL:
                count = current["player"]["property"]["gold"]
            if count <= 0 or not self.can_pay(current, cost := {"id": item_id, "count": count, "type": kind}):
                return None
            costs.append(cost)
        return costs

    def support_rewards(self, current, choice_id):
        """The rewards of an option with its pools drawn."""
        theme = roguelike_theme(self.theme_id)
        items = theme["items"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        key, rewards = f"{progress['map_seed']}:init-support:{choice_id}", []
        for item_id, count in self.support_row(choice_id)[2]:
            if item_id in RELIC_POOLS:
                pool = available_run_relics(
                    theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
                    run_progress=progress,
                )
                rarity = RELIC_POOLS[item_id]
                pool = [relic for relic in pool if rarity in (None, relic[1])] or pool
                picked = [relic[0] for relic in draw_relics(Random(key), pool, count, economy("event.relic_rarity"))]
            elif item_id.startswith(POOL_PREFIX):
                picked = [self.resolve_node_pool(item_id, f"{key}:{number}") for number in range(count)]
            else:
                rewards.append({"id": item_id, "count": count, "type": items[item_id]["type"]})
                continue
            rewards.extend({"id": picked_id, "count": 1, "type": items[picked_id]["type"]} for picked_id in picked)
        return rewards

    def show_init_support(self):
        """When the page may have come up: fill it for what the run has now, or pass over it with nothing open."""
        if (state := self.support_state()) is None:
            return
        current = self.player_data["rlv2"]["current"]
        if self.support_page(current) is None:
            return
        rows = {choice: self.support_row(choice) for choice in state["offer"]}
        opened = {
            choice: int(choice not in state["taken"] and self.support_costs(current, choice) is not None)
            for choice in rows
        }
        pending = current["player"]["pending"].copy()
        page = pending[0]
        if not state["picks"] or not any(opened.values()):
            current["player"]["pending"] = pending[1:]
            return
        plain = {
            choice: [(item, count) for item, count in row[2] if not item.startswith(POOL_PREFIX)]
            for choice, row in rows.items()
        }
        costs = {
            choice: [(item, 1 if count == ALL else count) for item, count in row[1]] for choice, row in rows.items()
        }
        scene_id = theme_of(self.theme_id).init_support.scene
        shown = client_reward_preview(node_scene(self.theme_id, scene_id, rows, plain, costs))
        scene = {**shown["content"]["scene"], "choices": opened}
        if page["type"] == SEVERAL:
            del scene["choiceAdditional"]
            scene["chance"] = state["picks"]
        page["content"][CONTENT[page["type"]]]["scene"] = scene
        current["player"]["pending"] = pending

    def choose_init_support(self):
        """Answer a selectChoice on the page; False when another page is open."""
        if (state := self.support_state()) is None:
            return False
        current = self.player_data["rlv2"]["current"]
        if self.support_page(current) is None:
            return False
        choice_id = self.request_json.get("choice")
        if choice_id in state["taken"]:
            return True
        costs = self.support_costs(current, choice_id) if choice_id in state["offer"] else None
        if costs is None:
            self.response.update(result=1, error="Unavailable Integrated Strategies choice")
            return True
        known, rewards = self.recruit_slots(), self.support_rewards(current, choice_id)
        for cost in costs:
            self.pay_node_cost(current, cost)
            if cost["type"] == "GOLD":
                record_roguelike_fact(
                    self.player_data, "item_spend", itemId=cost["id"], count=cost["count"], source="scene",
                )
        for reward in rewards:
            self.credit_node_reward(current, reward, "scene")
            record_roguelike_fact(
                self.player_data, "item_gain", itemId=reward["id"], count=reward["count"], source="scene",
            )
        state["taken"].append(choice_id)
        state["picks"] -= 1
        state["tickets"].extend(slot for slot, _ in current["inventory"]["recruit"] if slot not in known)
        self.response["items"] = rewards
        self.show_init_support()
        return True

    def list_support_tickets(self):
        """After the initial recruit set is chosen: the tickets gained on the page stand among the first ones."""
        if (state := self.support_state()) is None or not state["tickets"]:
            return
        current = self.player_data["rlv2"]["current"]
        if roguelike_pending(current, "GAME_INIT_RECRUIT") is None:
            return
        pending = current["player"]["pending"].copy()
        recruit = pending[0]["content"]["initRecruit"]
        recruit["tickets"].extend(slot for slot in state["tickets"] if slot not in recruit["tickets"])
        current["player"]["pending"] = pending
