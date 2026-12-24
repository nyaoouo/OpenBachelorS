"""What a finished battle's report says: the counters of its enemies and operators and its extra info."""
from collections import Counter

from ..char_build.equipment import opening_battle_stats


_ENEMY_COUNTERS = {0: "HP_ZERO", 1: "FALLDOWN", 2: "REACH_EXIT", 3: "ENCOUNTER", 4: "DEADLIKE_REACH_EXIT"}
_CHAR_COUNTERS = {0: "SPAWN", 1: "DEAD", 2: "WITHDRAW"}
_EXITS = ("REACH_EXIT", "DEADLIKE_REACH_EXIT")


class Battle:
    def __init__(self, player_data, attempt, summary):
        self.player_data = player_data
        self.attempt = attempt
        self.summary = summary
        self._stats = None
        self._enemies = self._chars = None

    @property
    def stats(self):
        if self._stats is None:
            self._stats = opening_battle_stats(self.summary)
        return self._stats

    @property
    def enemies(self):
        if self._enemies is None:
            self._enemies = _counters(self.stats.get("enemyStats"), "enemyId", _ENEMY_COUNTERS)
        return self._enemies

    @property
    def chars(self):
        if self._chars is None:
            self._chars = _counters(self.stats.get("charStats"), "charId", _CHAR_COUNTERS)
        return self._chars

    def extra(self):
        info = self.stats.get("extraBattleInfo")
        return info if isinstance(info, dict) else {}


def _counters(rows, id_field, names):
    totals = Counter()
    if not isinstance(rows, list):
        return totals
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("Key"), dict):
            continue
        key, value = row["Key"], row.get("Value")
        counter, unit = key.get("counterType"), key.get(id_field)
        if type(value) is not int or value <= 0 or not isinstance(unit, str):
            continue
        if type(counter) is int:
            counter = names.get(counter)
        if isinstance(counter, str):
            totals[(unit, counter)] += value
    return totals


def exits(battle, enemy_id):
    return sum(battle.enemies[(enemy_id, name)] for name in _EXITS)


def positive_number(value):
    return type(value) in (int, float) and value > 0
