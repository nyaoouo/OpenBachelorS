from ..util.faketime import faketime


def player_owns_skin(player_data, skin_id):
    owned = player_data["skin"]["characterSkins"]
    return skin_id in owned and owned[skin_id] > 0


def grant_opening_skin(player_data, skin_id, timestamp=None):
    if player_owns_skin(player_data, skin_id):
        return False
    skin = player_data["skin"]
    skin["characterSkins"][skin_id] = 1
    skin["skinTs"][skin_id] = int(faketime()) if timestamp is None else timestamp
    return True
