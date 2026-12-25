from collections import defaultdict

from ..user.guide import mapping_items


def _highest_pack_selected(pack_nodes, selected, nodes, runes):
    groups = defaultdict(list)
    for node_id in pack_nodes:
        node = nodes[node_id]
        group = node["mutualExclusionGroup"]
        if group is None:
            if node_id not in selected:
                return False
        else:
            groups[group].append((runes[node["runeId"]]["score"], node_id))

    for alternatives in groups.values():
        highest = max(score for score, _ in alternatives)
        if not any(score == highest and node_id in selected for score, node_id in alternatives):
            return False
    return True


def score_opening_crisis_selection(
    season, map_id, node_ids, *, unlocked_keypoints=(), completed_rotation_maps=()
):
    maps = season["mapDetailDataMap"]
    if map_id not in maps:
        raise ValueError("unknown_crisis_map")
    detail = maps[map_id]
    nodes = detail["nodeDataMap"]
    runes = detail["runeDataMap"]
    daily = detail["dailyRuneUnlcokDataMap"]

    selected = set(node_ids)
    if len(selected) != len(node_ids):
        raise ValueError("duplicate_crisis_rune")

    unlocked_keypoints = set(unlocked_keypoints)
    completed_rotation_maps = set(completed_rotation_maps)
    rune_ids = []
    groups = set()
    score = [0] * 6
    for node_id in node_ids:
        if node_id not in nodes or nodes[node_id]["nodeType"] != "NORMAL":
            raise ValueError("unknown_crisis_rune")
        # Rotating maps grant main-site runes after all of their keypoints are completed.
        if node_id in daily and daily[node_id]["mapAttachOn"] not in completed_rotation_maps:
            raise ValueError("locked_crisis_rune")
        node = nodes[node_id]
        group = node["mutualExclusionGroup"]
        if group is not None:
            if group in groups:
                raise ValueError("exclusive_crisis_runes")
            groups.add(group)
        rune_id = node["runeId"]
        rune_ids.append(rune_id)
        rune = runes[rune_id]
        if rune["dimension"] >= 0:
            score[rune["dimension"]] += rune["score"]

    reachable = {
        node_id for node_id, node in mapping_items(nodes)
        if node["nodeType"] == "START"
        or (node["nodeType"] == "KEYPOINT" and node_id in unlocked_keypoints)
    }
    pending = list(reachable)
    while pending:
        for neighbor in nodes[pending.pop()]["adjacentNodeList"].copy():
            # As in the client, a path may cross a keypoint that is not completed yet.
            passable = neighbor in selected or nodes[neighbor]["nodeType"] == "KEYPOINT"
            if passable and neighbor not in reachable:
                reachable.add(neighbor)
                pending.append(neighbor)
    if not selected <= reachable:
        raise ValueError("disconnected_crisis_runes")

    pack_nodes = defaultdict(list)
    for node_id, node in mapping_items(nodes):
        if node["nodeType"] == "NORMAL" and node["slotPackId"] is not None:
            pack_nodes[node["slotPackId"]].append(node_id)

    completed = []
    for pack_id, pack in mapping_items(detail["bagDataMap"]):
        if pack_nodes[pack_id] and _highest_pack_selected(
            pack_nodes[pack_id], selected, nodes, runes
        ):
            completed.append(pack_id)
            score[pack["dimension"]] += pack["rewardScore"]

    return {
        "runeIds": rune_ids,
        "completedPackIds": completed,
        "score": score,
        "total": sum(score),
    }
