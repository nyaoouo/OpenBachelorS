def squad_buff_fields(theme, current, kind):
    items, relics = theme["items"], theme["relics"]
    for _, owned in current["inventory"]["relic"]:
        item_id = owned["id"]
        if item_id in items and items[item_id]["type"] == "BAND":
            for _, buff in relics[item_id]["buffs"]:
                if buff["key"] == kind:
                    yield {field["key"]: field for _, field in buff["blackboard"]}
