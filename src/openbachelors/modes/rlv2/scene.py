from functools import cache

from . import THEMES, theme_of


INCIDENT = 32
REWARD_PREVIEW_TYPES = ("NONE", "ITEM", "MISSION")
# Not in the client's itempic/relic_icons: a preview or price would put a red placeholder over the option's icon.
UNPICTURED_TYPES = (
    "CHAOS", "CHAOS_PURIFY", "COPPER_DRAW_NUM", "CUSTOM_TICKET", "DICE_POINT", "EXP", "FEATURE", "HP", "HPMAX",
    "MAX_WEIGHT", "POPULATION", "SAN_POINT", "SHIELD", "SPECIAL_ZONE_AP", "SQUAD_CAPACITY", "STASH_RECRUIT_LIMIT",
    "VISION",
)


@cache
def _scene_index():
    return {
        scene: theme.scene_choices
        for theme in THEMES if theme.scene_choices is not None
        for scene in theme.scene_choices.choices
    }


def is_configured_scene(theme_id, scene_id):
    return theme_of(theme_id).scene_choices is not None and scene_id in _scene_index()


def client_reward_preview(pending):
    """Give a scene's reward previews the client's reward type (ITEM); costs keep their item type.

    For the page only: a payment reads the scene the server builds anew.
    """
    for additional in pending["content"]["scene"]["choiceAdditional"].values():
        additional["costs"] = [cost for cost in additional["costs"] if cost["type"] not in UNPICTURED_TYPES]
        additional["rewards"] = [
            reward if reward["type"] in REWARD_PREVIEW_TYPES else {**reward, "type": "ITEM"}
            for reward in additional["rewards"] if reward["type"] not in UNPICTURED_TYPES
        ]
    return pending


def build_story_scene(theme, scene_id, hope, lamp=0):
    scenes = _scene_index()[scene_id]
    choices = {}
    additional = {}
    for choice_id in scenes.choices[scene_id]:
        choice = theme["choices"][choice_id]
        hope_cost = scenes.hope_costs.get(choice_id)
        lamp_threshold = scenes.lamp_thresholds.get(choice_id)
        available = (
            (hope_cost is None or hope >= hope_cost[1])
            and (lamp_threshold is None or lamp >= lamp_threshold)
        )
        choices[choice_id] = int(available)
        costs, rewards = [], []
        if hope_cost is not None:
            costs = [{"id": hope_cost[0], "count": hope_cost[1], "type": "POPULATION"}]
        elif choice_id in scenes.rewards:
            item_id = choice["displayData"]["itemId"]
            rewards = [{
                "id": item_id, "count": scenes.rewards[choice_id],
                "type": theme["items"][item_id]["type"],
            }]
        additional[choice_id] = {"costs": costs, "rewards": rewards}
    return {
        "index": "e_7",
        "type": "SCENE",
        "content": {"scene": {"id": scene_id, "choices": choices, "choiceAdditional": additional}},
    }
