from .challenge import investigation_rules


REST = 16
SACRIFICE = 1024


def investigation_scene_choices(game, scene, *, progress=None):
    rules = investigation_rules(game, progress)
    return rules.scenes.get(scene) if rules is not None else None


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
