from .challenge import _investigations, opening_challenge_variant


REST = 16
SACRIFICE = 1024


def investigation_scene_choices(game, scene, *, progress=None):
    registration = _investigations().get(opening_challenge_variant(game, progress))
    scenes = registration[1].scenes if registration is not None else {}
    return scenes.get(scene)


def investigation_scene(theme, scene, option_counts):
    options = {}
    for choice, count in option_counts.items():
        rewards = []
        if count:
            item_id = theme["choices"][choice]["displayData"]["itemId"]
            rewards.append({"id": item_id, "type": theme["items"][item_id]["type"], "count": count})
        options[choice] = {"costs": [], "rewards": rewards}
    return {"index": "e_7", "type": "SCENE", "content": {"scene": {
        "id": scene, "choices": dict.fromkeys(options, 1), "choiceAdditional": options,
    }}}
