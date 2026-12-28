"""rogue_4 萨卡兹的无终奇语, module DISASTER: 年代 (modules.rogue_4.disaster)."""
from collections.abc import Callable
from dataclasses import dataclass
from random import Random

from ....push_message import message, push
from ....registry import Entry, Registry
from ...run_economy import economy, floor_value
from ..base import ThemeModule
from ..battle_report import enemy_totals, report_events, report_stats
from ..chests import BEATEN
from ..game import RUN_PROGRESS, roguelike_theme
from ..route import theme_module
from .challenge import buff
from .rules import held_fields
from .weights import weigh_wonder


THEME = "rogue_4"
CALAMITY, KING, SUFFERING, FINANCE, WONDER, CROWD, PHILOSOPHY, PROSPERITY, PARADOX = (
    f"{THEME}_disaster_{number}" for number in range(1, 10)
)
RATE, LEVEL = "disaster_rate_up", "disaster_level_up"
# 结绳线头, a 遗愿 which makes them come more often.
WISH = f"{THEME}_fragment_D_18"
# 萨卡兹迷宫劝导者 at the goal logs the event, and the feature says how many steps it adds; 窗 leads to 繁荣年代.
ENVOY_EVENT, ENVOY_FEATURE = "rogue_disaster_envoy_reach_exit", f"{THEME}_featrue_extra_disaster"
WINDOW = "enemy_2091_skzgds"
# 无终安息
VOID_ZONE = "zone_portal_end_3"
# The levels which start with fewer places for operators than the 6 of all others.
SMALL_STAGES = {"ro4_b_2": 3, "ro4_b_2_b": 3, "ro4_b_9": 3}
PLACES = "level_char_limit_add"
# The effect of 修正时代 in incidents.py.
ENTER_PROSPERITY = "prosperity"
CHANGE = "disaster_change"
# Run progress: the node the player is on ended a 年代, so leaving it brings none.
ENDED = "disasterEnded"
THORN = {"selector.profession": "trap", "selector.char": "trap_760_skztzs"}
ALLIES = "WARRIOR|SNIPER|TANK|MEDIC|SUPPORT|CASTER|SPECIAL|PIONEER|TOKEN"


def _global(key, **fields):
    return buff("global_buff_normal", key=key, **fields)


def _places(buffs):
    return sum(row["blackboard"][0]["value"] for row in buffs if row["key"] == PLACES)


@dataclass(frozen=True, kw_only=True)
class Disaster(Entry):
    """One kind of 年代; the id is the `type` of its rows in disasterData."""

    # a battle starts under it: (level from 0) -> the battle buffs; the amounts are those of its texts
    battle_buffs: Callable[[int], list] | None = None


def _calamity(level):
    life = (1.0, 1.5, 2.0)[level]
    return [
        buff("level_hidden_group_enable", key="calamity"),
        buff("enemy_attribute_mul", max_hp=life, **{"selector.enemy": "enemy_2073_skzrck"}),
        buff("char_attribute_mul", max_hp=life, **THORN),
    ]


def _king(level):
    return [
        _global("enemy_atk_down", atk=(1.2, 1.35, 1.5)[level], **{"selector.tag": "sarkaz"}),
        # 年代印痕 asks the client's battle for this one before it lets an operator withdraw.
        _global("rogue_4_disaster_buff_8"),
    ]


def _suffering(level):
    fields = {"hp_ratio": (0.25, 0.5, 0.7)[level], "selector.profession": ALLIES}
    return [_global("rogue_6_char_loss_hp", **fields)]


def _finance(level):
    return [buff("char_attribute_add", cost=(2, 3, 5)[level])]


def _wonder(level):
    return [_global("enemy_max_hp_down", max_hp=(1.2, 1.3, 1.5)[level])]


def _crowd(level):
    return [buff(PLACES, value=(-1, -2, -3)[level])]


def _prosperity(level):
    return [buff("char_attribute_mul", max_hp=(0.2, 0.3, 0.5)[level])]


def _paradox(level):
    # PRTS: it turns our units black. The name of the client's prefab is spelled like this.
    return [buff("char_ability_new", key="rogue_3_SetSpineColorBalck")]


_ENTRIES = (
    Disaster(id=CALAMITY, battle_buffs=_calamity),
    Disaster(id=KING, battle_buffs=_king),
    Disaster(id=SUFFERING, battle_buffs=_suffering),
    Disaster(id=FINANCE, battle_buffs=_finance),
    Disaster(id=WONDER, battle_buffs=_wonder),
    Disaster(id=CROWD, battle_buffs=_crowd),
    Disaster(id=PHILOSOPHY),
    Disaster(id=PROSPERITY, battle_buffs=_prosperity),
    Disaster(id=PARADOX, battle_buffs=_paradox),
)
DISASTERS: Registry[Disaster] = Registry("rlv2-disasters", lambda: _ENTRIES)


def table():
    return theme_module(THEME, "disaster")["disasterData"]


def idle():
    return {"curDisaster": None, "disperseStep": 0}


def active(current):
    """(kind, level from 0) of the 年代 the run is in, or (None, 0)."""
    module = current["module"]
    disaster_id = module["disaster"]["curDisaster"] if "disaster" in module else None
    if disaster_id is None:
        return None, 0
    row = table()[disaster_id]
    return row["type"], row["level"] - 1


def more_failures(current):
    """哲学年代: what it adds to the chance of 杂念横生."""
    kind, level = active(current)
    return economy("disaster.more_fail_chance")[level] if kind == PHILOSOPHY else 0


def changes(facts):
    return [fact for fact in facts if fact["kind"] == CHANGE]


def _rates(rows, floor):
    """The chances of these rows on a floor; the first of their numbers stands for no floor."""
    for fields in rows:
        rates = [float(rate) for rate in fields["rate"]["valueStr"].split(",")]
        yield floor_value(rates[1:], floor)


class DisasterMixin:
    """What a rogue_4 run does for 年代."""

    def restore_disaster_module(self, current):
        """Runs saved before there were any get the module of a run without one."""
        if "disaster" not in current["module"]:
            current["module"]["disaster"] = idle()

    def disaster_rules(self, key):
        """The rows of an effect among those of the difficulty."""
        for row in self.get_difficulty_buff_lst(self.player_data["rlv2"]["current"]["game"]["modeGrade"]):
            if row["key"] == key:
                yield {field["key"]: field for field in row["blackboard"]}

    def disaster_chance(self, current, floor):
        rates = list(_rates(self.disaster_rules(RATE), floor)) or [floor_value(economy("disaster.chance"), floor)]
        rates += _rates(held_fields(roguelike_theme(self.theme_id), current["inventory"], RATE), floor)
        bag = current["module"]["fragment"]["fragments"] if "fragment" in current["module"] else ()
        if any(piece["id"] == WISH and not piece["used"] for _, piece in bag):
            rates.append(economy("disaster.wish_chance"))
        return sum(rates)

    def drawn_disaster(self, current):
        """The kind which a step on this floor brings, or None."""
        cursor = current["player"]["cursor"]
        rng = Random(f"{self.procedural_seed()}:disaster:{cursor['zone']}:{len(current['player']['trace'])}")
        if rng.random() >= self.disaster_chance(current, self.logical_floor(cursor["zone"])):
            return None
        if self.in_side_floor(current):
            return PARADOX
        weights = economy("disaster.kind_weights")
        return rng.choices(list(weights), weights.values())[0]

    def pass_disaster_step(self, current, zone_index):
        """The player leaves a node, for the zone of this index: one step less of a 年代, or the chance of one."""
        ended = self.player_data.extra_save.save_obj[RUN_PROGRESS].pop(ENDED, False)
        if "disaster" not in current["module"]:
            return
        zones, zone_key = current["map"]["zones"], str(current["player"]["cursor"]["zone"])
        portals = roguelike_theme(self.theme_id)["gameConst"]["portalZones"].copy()
        target = zones[str(zone_index)]["id"] if str(zone_index) in zones else None
        state = current["module"]["disaster"]
        if state["curDisaster"] is not None:
            state["disperseStep"] -= 1
            if state["disperseStep"] > 0:
                return
            self.end_disaster(current)
            ended = True
        if target == VOID_ZONE:
            # PRTS: there is always one in 无终安息.
            self.enter_disaster(current, KING)
        elif not ended:
            entering = target in portals and str(zone_index) != zone_key
            if kind := PARADOX if entering else self.drawn_disaster(current):
                self.enter_disaster(current, kind)

    def enter_disaster(self, current, kind):
        """Another 年代 which lasts ends first."""
        self.end_disaster(current)
        level = 1 + max((int(fields["level_up"]["value"]) for fields in self.disaster_rules(LEVEL)), default=0)
        disaster_id = next(key for key, row in table() if row["type"] == kind and row["level"] == level)
        steps = economy("disaster.prosperity_steps") if kind == PROSPERITY else economy("disaster.steps")
        current["module"]["disaster"] = {"curDisaster": disaster_id, "disperseStep": steps}
        weigh_wonder(current, disaster_id, 1)
        self.show_disaster_change(disaster_id, True)

    def end_disaster(self, current):
        module = current["module"]
        disaster_id = module["disaster"]["curDisaster"] if "disaster" in module else None
        if disaster_id is None:
            return
        module["disaster"] = idle()
        weigh_wonder(current, disaster_id, -1)
        self.show_disaster_change(disaster_id, False)

    def show_disaster_change(self, disaster_id, gain):
        push(self.response, message("rlv2DisasterChange", {"gain": gain, "disasterId": disaster_id}))
        self.record_node_fact(CHANGE, gain=gain, disasterId=disaster_id)

    def clear_disaster(self, current):
        """An option of the node ends the 年代."""
        if active(current)[0] is not None:
            self.end_disaster(current)
            self.player_data.extra_save.save_obj[RUN_PROGRESS][ENDED] = True

    def node_left(self, current, node):
        super().node_left(current, node)
        self.pass_disaster_step(current, current["player"]["cursor"]["zone"])

    def node_effect(self, effect, key):
        if effect != ENTER_PROSPERITY:
            return super().node_effect(effect, key)
        self.enter_disaster(self.player_data["rlv2"]["current"], PROSPERITY)

    def count_relic_battle(self, current, battle_type, *, won, perfect):
        super().count_relic_battle(current, battle_type, won=won, perfect=perfect)
        stage_id = self.node_stage(self.get_current_node())
        if active(current)[0] is not None:
            events = report_events(self.player_data, self.request_json, stage_id, won)
            envoys = sum(count for event, count in events.items() if event.endswith(f",{ENVOY_EVENT}"))
            row, = roguelike_theme(self.theme_id)["relics"][ENVOY_FEATURE]["buffs"].copy()
            current["module"]["disaster"]["disperseStep"] += envoys * int(row["blackboard"][0]["value"])
        if won and WINDOW in enemy_totals(report_stats(self.player_data, self.request_json, stage_id, won), *BEATEN):
            self.enter_disaster(current, PROSPERITY)

    def get_unkeep_buff(self):
        buffs = super().get_unkeep_buff()
        kind, level = active(self.player_data["rlv2"]["current"])
        rules = DISASTERS.get(kind) if kind is not None else None
        if rules is None or rules.battle_buffs is None:
            return buffs
        rows = rules.battle_buffs(level)
        return [*buffs, *(self.bearable_crowd(buffs, rows) if kind == CROWD else rows)]

    def bearable_crowd(self, buffs, rows):
        """拥挤年代 on a level with few places: it leaves enough to start with."""
        stage_id = self.node_stage(self.get_current_node())
        if stage_id not in SMALL_STAGES:
            return rows
        inventory = self.player_data["rlv2"]["current"]["inventory"]
        held = sum(fields["value"]["value"] for fields in held_fields(roguelike_theme(self.theme_id), inventory, PLACES))
        places = SMALL_STAGES[stage_id] + _places(buffs) + held
        taken = max(_places(rows), min(0, economy("disaster.least_places") - places))
        return [buff(PLACES, value=taken)]

    def more_chests(self, current):
        more = economy("disaster.more_chest_chance") if active(current)[0] == PROSPERITY else 0
        return super().more_chests(current) + more

    def add_shop_goods(self, current, theme, goods):
        super().add_shop_goods(current, theme, goods)
        kind, level = active(current)
        if kind == FINANCE:
            for good in goods:
                good["priceCount"] = good["origCost"] = int(good["origCost"] * economy("disaster.price_factor")[level])

    def locks_alchemy(self, current):
        """A 去伪存真 is entered: whether 哲学年代 closes it."""
        if active(current)[0] != PHILOSOPHY:
            return False
        place = f"{current['player']['cursor']['zone']}:{self.get_current_node()['index']}"
        rng = Random(f"{self.procedural_seed()}:disaster-lock:{place}")
        return rng.random() < economy("disaster.lock_chance")


ENTRY = ThemeModule(id="DISASTER")
