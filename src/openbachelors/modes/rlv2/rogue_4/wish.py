"""rogue_4 萨卡兹的无终奇语: 得偿所愿 of a run which holds 美愿时代的留恋: one more relic, or all of them for 构想."""
from random import Random

from ....const.filepath import CHARACTER_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..game import roguelike_theme
from ..items import available_run_relics
from ..nodes import node_scene, register_season_content
from ..relic_draw import draw_relics
from ..wish import LEAVE, WishNodes, owned_relics
from .rules import IDEA, THEME


FOND_RELIC = "rogue_4_relic_explore_6"
ENTER, FOND_ENTER = "scene_ro4_chest_enter", "scene_ro4_chest2_enter"
_RESULTS = ("scene_ro4_chest2_1", "scene_ro4_chest2_2")
# The table has 21 options 我好像见过这个！ of one text, as many as the relics below; any of them shows any relic.
_SEEN, _MORE, _ALL = "choice_ro4_chest2_5", "choice_ro4_chest2_6", "choice_ro4_chest2_10"
_ALL_COST = 3
# 轰鸣, 久居, 奥秘, 烟花, 波纹, 扣挠, 掠食 and 裂岩之手, in the order of PRTS.
_HANDS = tuple(f"rogue_4_relic_{name}" for name in (
    "hand_6", "hand_4", "hand_5", "hand_7", "hand_3", "legacy_165", "hand_1", "hand_2",
))
_GOBLET, _COIN_TOY = "rogue_4_relic_legacy_146", "rogue_4_relic_legacy_174"
_KINGS = tuple(f"rogue_4_relic_{name}" for name in ("legacy_150", "legacy_154", "fight_7", "fight_8"))
_MORTAL_KING = "rogue_4_relic_fight_27"
_FIENDS = tuple(f"rogue_4_relic_fight_{number}" for number in (14, 15, 28))


def _hand(theme, hand):
    """The branches a 分支之手 serves and the 磁盘 of its name, None without one."""
    buffs = theme["relics"][hand]["buffs"]
    rows = [{row["key"]: row["valueStr"] for _, row in buff["blackboard"]} for _, buff in buffs]
    branches = {name for row in rows for name in row.get("selector.sub_profession", "").split("|") if name}
    return branches, next((row["reliance_relics"] for row in rows if "reliance_relics" in row), None)


def remembered(theme, current):
    """The relics 我好像见过这个！ asks for in turn: the note of 希望时代的涂鸦 in PRTS 想象实体图鉴."""
    characters, held = const_json_loader[CHARACTER_TABLE], owned_relics(current)
    prop = current["player"]["property"]
    team = [characters[char["charId"]] for _, char in current["troop"]["chars"]]
    six = {char["subProfessionId"] for char in team if char["rarity"] == "TIER_6"}
    five = six | {char["subProfessionId"] for char in team if char["rarity"] == "TIER_5"}
    hands = {hand: _hand(theme, hand) for hand in _HANDS}
    yield from (hand for hand, (branches, _) in hands.items() if branches & six)
    yield from (disk for hand, (branches, disk) in hands.items() if disk and hand in held and branches & five)
    if prop["gold"] >= 150:
        yield _GOBLET
    if prop["gold"] >= 80:
        yield _COIN_TOY
    if prop["hp"]["current"] == 1:
        yield from _KINGS
    if _MORTAL_KING in held and prop["hp"]["current"] >= prop["hp"]["max"]:
        yield from _FIENDS


class FondWish(WishNodes):
    """WISH content of a rogue_4 run."""

    def owns(self, route, scene_id):
        fond = self.content(route) is not None and scene_id in (FOND_ENTER, *_RESULTS)
        return fond or super().owns(route, scene_id)

    def fond_offer(self, route, record):
        """{option: relic id} of the page."""
        current = route.player_data["rlv2"]["current"]
        picks = self.picks(route, record)
        shown = {choice.replace("_chest_", "_chest2_"): picks[choice] for choice in self.offer(route, picks)}
        record = route.node_record(self, create=True)
        if "more" not in record:
            theme = roguelike_theme(route.theme_id)
            pool = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
            pool = [relic for relic in pool if relic[0] not in picks.values()]
            left = {item_id for item_id, _ in pool}
            if seen := next((item_id for item_id in remembered(theme, current) if item_id in left), None):
                record["more"], record["seen"] = [seen], True
            else:
                rng = Random(f"{route.procedural_seed()}:wish-more:{route.node_record_key()}")
                record["more"] = [item_id for item_id, _ in draw_relics(rng, pool, 1, economy("wish.rarity"))]
        shown.update((_SEEN if "seen" in record else _MORE, item_id) for item_id in record["more"].copy())
        return shown

    def scene(self, route, scene_id, record):
        current = route.player_data["rlv2"]["current"]
        # A page already shown without the relic stays as it is.
        if scene_id == ENTER and "picks" not in record and FOND_RELIC in owned_relics(current) or (
            scene_id == ENTER and "more" in record
        ):
            scene_id = FOND_ENTER
        if scene_id in _RESULTS:
            return node_scene(route.theme_id, scene_id, [LEAVE])
        if scene_id != FOND_ENTER:
            return super().scene(route, scene_id, record)
        offer = self.fond_offer(route, record)
        return node_scene(
            route.theme_id, scene_id, [*offer, _ALL] if offer else [LEAVE],
            {choice: [(item_id, 1)] for choice, item_id in offer.items()}, {_ALL: [(IDEA, _ALL_COST)]},
        )

    def rewards(self, route, scene_id, choice_id, record):
        if scene_id != FOND_ENTER:
            return super().rewards(route, scene_id, choice_id, record)
        offer = self.fond_offer(route, record)
        if choice_id == _ALL:
            return [(item_id, 1) for item_id in offer.values()]
        return [(offer[choice_id], 1)] if choice_id in offer else []

    def costs(self, route, scene_id, choice_id, record):
        return [(IDEA, _ALL_COST)] if choice_id == _ALL else []


register_season_content(THEME, "WISH", FondWish())
