from ..util.faketime import faketime


DRAW_HISTORY_KEY = "headhunting_history"
DRAW_HISTORY_LIMIT = 100


def record_draw(player_data, pool_id, rewards):
    history = player_data.extra_save.save_obj.setdefault(DRAW_HISTORY_KEY, [])
    history.append({
        "createdAt": int(faketime()),
        "poolId": pool_id,
        "charIds": [reward["charId"] for reward in rewards],
    })
    del history[:-DRAW_HISTORY_LIMIT]
