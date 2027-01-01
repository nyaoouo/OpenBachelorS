"""act12d6 刻俄柏的灰蕈迷境: 边缘系统 and 收藏品全开模式 before the choice of a squad."""
from ....features.act12d6 import PREPARATION
from ....push_message import toast
from ....resource.state import active_resources
from ..game import RUN_PROGRESS, roguelike_theme
from ..items import starting_roguelike_property
from ..meta import apply_roguelike_talents, unlock_roguelike_talent
from ..nodes import node_scene
from ..progress import roguelike_init
from ..relic_unlock import EXTRA_RELICS


ALL_OPEN = "act12d6AllOpen"
PREP = "outBuffPage"
PAGES = {
    "edge": ("back_main", "supply", "combat"),
    "supply": ("back_edge", "outbuff_gold", "outbuff_hp"),
    "combat": ("back_edge", "outbuff_atk", "survival"),
    "survival": ("back_combat", "outbuff_def", "outbuff_maxhp"),
}


def _offer(player_data, page):
    extra = player_data.extra_save.save_obj
    cards = []
    if page == "main":
        names = ("start_all", "close", "edge") if extra.get(ALL_OPEN) else ("start", "open", "edge")
    else:
        names = PAGES[page]
    buff = player_data["rlv2"]["outer"]["act12d6"]["buff"]
    choices = roguelike_theme("act12d6")["choices"]
    for name in names:
        if name.startswith("outbuff_"):
            level = 1
            while f"{name}_{level}" in buff["unlocked"]:
                level += 1
            name = f"{name}_{level}"
            if f"choice_{name}" not in choices:
                continue
        cards.append(f"choice_{name}")
    return node_scene("act12d6", "scene_startbuff_enter", cards)["content"]["scene"]


class Preparation:
    def add_init_support(self, current, progress):
        super().add_init_support(current, progress)
        # An older publication still has the topic but none of these cards.
        if not active_resources().settings.get(PREPARATION):
            return
        progress[PREP] = "main"
        pending = current["player"]["pending"]
        pending.insert(0, {
            "type": "GAME_INIT_SUPPORT", "index": "e_4",
            "content": {"initSupport": {"scene": _offer(self.player_data, "main")}},
        })
        for index, event in enumerate(pending, 1):
            [content] = event["content"].values()
            content["step"] = [index, len(pending)]

    def band_is_locked(self, band_id, mode=None):
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if mode is None and progress.get(ALL_OPEN):
            return False
        return super().band_is_locked(band_id, mode)

    def _depart(self, current, progress):
        del progress[PREP]
        pages = current["player"]["pending"].copy()[1:]
        if self.player_data.extra_save.save_obj.get(ALL_OPEN):
            progress[ALL_OPEN] = True
            for item in pages[0]["content"]["initRelic"]["items"].values():
                item["count"] = 1
            progress[EXTRA_RELICS] = [
                key for key, row in roguelike_theme(self.theme_id)["items"]
                if row["type"] == "RELIC" and row["unlockCondDesc"]
            ]
        current["player"]["pending"] = pages

    def _upgrade(self, current, node):
        result = unlock_roguelike_talent(self.player_data, self.theme_id, node)
        if result:
            return "好看的蘑菇不足。"
        # No squad or ordinary support has been selected yet. Rebuild from the original starting values.
        game, player = current["game"], current["player"]
        init = roguelike_init(roguelike_theme(self.theme_id), game["mode"], game["modeGrade"])
        player["property"] = starting_roguelike_property(init, player["property"]["maxLevel"])
        apply_roguelike_talents(self.player_data, self.theme_id, current)
        return "升级成功。"

    def choose_init_support(self):
        extra = self.player_data.extra_save.save_obj
        progress = extra.get(RUN_PROGRESS, {})
        if PREP not in progress:
            return super().choose_init_support()
        current = self.player_data["rlv2"]["current"]
        pending = current["player"]["pending"].copy()
        page = pending[0]["content"]["initSupport"]
        choice = self.request_json["choice"]
        if choice not in page["scene"]["choices"]:
            return True
        key = choice.removeprefix("choice_")
        if key in ("start", "start_all"):
            self._depart(current, progress)
        else:
            text = ""
            if key in ("open", "close"):
                extra[ALL_OPEN] = key == "open"
            elif key.startswith("outbuff_"):
                text = self._upgrade(current, key)
            else:
                progress[PREP] = key.removeprefix("back_")
            page["scene"] = _offer(self.player_data, progress[PREP])
            current["player"]["pending"] = pending
            if text or key == "edge":
                buff = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]
                self.response.update(toast(f"{text}剩余好看的蘑菇：{buff['pointOwned'] - buff['pointCost']}"))
        self.response["items"] = []
        return True
