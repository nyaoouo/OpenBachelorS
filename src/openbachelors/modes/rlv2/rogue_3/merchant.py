SAMI_MERCHANT_WISH = 512

_REST = 16
_REST_SCENE = "scene_ro3_rest1_enter"
_PREFERRED_WISH_RELIC = "rogue_3_relic_legacy_75"
_SPIKED_CHEST_STAGE = "ro3_n_5_1"
_FLOOR_STAGES = {
    1: ("ro3_n_1_1", "ro3_n_1_2"),
    2: ("ro3_n_2_1", "ro3_n_2_2"),
    3: ("ro3_n_3_1", "ro3_b_1"),
    4: ("ro3_n_4_1", "ro3_n_4_2"),
    5: (_SPIKED_CHEST_STAGE, "ro3_b_4"),
}
_CHEST_STAGES = {
    stage for stages in _FLOOR_STAGES.values() for stage in stages if stage.startswith("ro3_n_")
}


def merchant_floor(floor, node_index, types):
    if floor not in _FLOOR_STAGES:
        return {}

    first, second = _FLOOR_STAGES[floor]
    empty, battle, boss = types["empty"], types["battle"], types["boss"]
    layout = (
        (empty, None), (battle, first), (_REST, _REST_SCENE),
        (boss if floor in (3, 5) else battle, second),
    )
    if floor < 5:
        layout += ((SAMI_MERCHANT_WISH if floor == 1 else empty, None),)

    nodes = {}
    for x, (kind, content) in enumerate(layout):
        key = node_index(x, 0)
        node = {"index": key, "pos": {"x": x, "y": 0}, "type": kind, "next": []}
        if x < len(layout) - 1:
            node["next"] = [{"x": x + 1, "y": 0}]
        elif floor < 5:
            node["zone_end"] = True
        if kind == _REST:
            node["realContent"] = {"scene": content}
        elif content is not None:
            node["stage"] = content
        nodes[key] = node
    return nodes


def merchant_chests(theme, stage_id):
    """The boxInfo of a battle: the two chests merchant_chest_gold pays."""
    if stage_id not in _CHEST_STAGES:
        return {}
    kind = "rare" if stage_id == _SPIKED_CHEST_STAGE else "norm"
    return {theme["gameConst"][f"{kind}BoxTrapId"]: 2}


def merchant_chest_gold(stage_id, has_lance):
    if stage_id not in _CHEST_STAGES:
        return ()
    if stage_id == _SPIKED_CHEST_STAGE:
        gold = 9 if has_lance else 4
    else:
        gold = 3 if has_lance else 2
    return gold, gold


def merchant_wish_relic(available_relics):
    fallback = None
    for item_id, _ in available_relics:
        if item_id == _PREFERRED_WISH_RELIC:
            return item_id
        if fallback is None:
            fallback = item_id
    return fallback
