from random import Random


SAMI_TRAVELER_START_GROUP = "ro3_recruit_group_c1"
SAMI_TRAVELER_TICKET = "rogue_3_recruit_ticket_all"

_REST = 16
_REST_SCENE = "scene_ro3_rest1_enter"
_FINAL_BOSSES = ("ro3_b_4", "ro3_b_5")


def sami_traveler_floor(floor, seed, node_index, types):
    if floor == 5:
        rng = Random(f"{seed}:sami-investigation-traveler:{floor}")
        second = (types["boss"], rng.choice(_FINAL_BOSSES))
    elif floor == 3:
        second = (types["boss"], "ro3_b_1")
    else:
        second = (types["battle"], f"ro3_n_{floor}_2")

    shop = (types["shop"], None)
    layout = (shop, (types["battle"], f"ro3_n_{floor}_1"), (_REST, _REST_SCENE), second)
    if floor < 5:
        layout += (shop,)

    nodes = {}
    for x, (kind, content) in enumerate(layout):
        key = node_index(x, 0)
        node = {"index": key, "pos": {"x": x, "y": 0}, "type": kind, "next": []}
        if x < len(layout) - 1:
            node["next"] = [{"x": x + 1, "y": 0}]
        elif kind == types["shop"]:
            node["zone_end"] = True
        if kind == _REST:
            node["realContent"] = {"scene": content}
        elif content is not None:
            node["stage"] = content
        nodes[key] = node
    return nodes
