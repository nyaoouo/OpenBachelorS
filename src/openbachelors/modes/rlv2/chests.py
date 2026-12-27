"""宝箱 and special guests (鸭爵 and his men) of a battle: the server says how many, the client places and reports them.

Table: stages[].boxProb, the chance of each place of a battle; gameConst.<kind>BoxTrapId, the unit of each kind;
gameConst.mimicEnemyIds, the guests.
"""
from random import Random

from ..run_economy import economy
from .battle_report import enemy_totals, report_stats, skill_uses, unit_deaths
from .effects import RelicEffect
from .game import RUN_PROGRESS, roguelike_theme
from .items import _battle_seed, available_run_relics
from .progress import ordinary_map
from .relic_draw import draw_relics
from .relics import relic_fields


# How the table names the kinds: a plain chest, one which strikes back, and one which turns into an enemy.
KINDS = ("norm", "rare", "bad")
MIMIC = "bad"
# 丰饶树冢: opened with its skill instead of broken, and it gives a part instead of ingots.
TOOL = "tool"
MORE_GOLD = "extra_gold_from_chest"
# The client shows a group from it as 无主的财富.
DROP_SOURCE = "TREASURE"
# How the report counts enemies beaten and enemies which reached the goal.
BEATEN = ("HP_ZERO", "FALLDOWN", 0, 1)
LEFT = ("REACH_EXIT", "DEADLIKE_REACH_EXIT", 2, 4)


def chest_unit(theme, kind):
    """The id of the unit of this kind, None in a theme without it."""
    return theme["gameConst"][f"{kind}BoxTrapId"]


def draw_chests(theme, stage, weights, rng, more=0):
    """{unit id: count} of the chests of one battle; `more` is added to the chance of each place."""
    placed = {}
    for _, chance in stage["boxProb"]:
        if rng.random() < chance + more:
            unit = chest_unit(theme, rng.choices(list(weights), weights.values())[0])
            placed[unit] = placed.get(unit, 0) + 1
    return placed


def logged_ends(stats, unit):
    """How often the client logged the end of a chest, as `SIMPLE,<unit>,killed` or `SIMPLE,<who paid>,<unit>`."""
    events = stats.get("extraBattleInfo")
    return sum(
        count for key, count in (events.items() if isinstance(events, dict) else ())
        if type(count) is int and count > 0 and (
            key == f"SIMPLE,{unit},killed" or key.startswith("SIMPLE,") and key.endswith(f",{unit}")
        )
    )


def reported_chests(theme, stats, mimic, placed):
    """({kind: chests opened}, mimics which left with ingots) of a report; `placed` is the boxInfo of its battle."""
    opened, escaped = {}, 0
    for kind in KINDS:
        if (unit := chest_unit(theme, kind)) is None:
            continue
        deaths = unit_deaths(stats, unit)
        if kind != MIMIC:
            opened[kind] = max(deaths, logged_ends(stats, unit))
            continue
        # Other units can call the same enemy; only those out of a chest count.
        most = max(deaths, placed[unit] if unit in placed else 0)
        fallen = enemy_totals(stats, *BEATEN).get(mimic, 0)
        opened[kind] = min(most, max(fallen, logged_ends(stats, unit)))
        escaped = min(most - opened[kind], enemy_totals(stats, *LEFT).get(mimic, 0))
    return opened, escaped


def beaten_guests(theme, stats):
    """How many guests a report counts as beaten; a level can hold a variant under the id of a guest and a suffix."""
    guests = tuple(theme["gameConst"]["mimicEnemyIds"].copy())
    return sum(count for enemy, count in enemy_totals(stats, *BEATEN).items() if enemy.startswith(guests))


def chest_groups(theme, golds, first_index):
    """One reward group of the client for the ingots of each chest."""
    return [
        {
            "index": index, "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [{"sub": 0, "id": theme["gameConst"]["goldItemId"], "count": gold}],
        }
        for index, gold in enumerate(golds, first_index)
    ]


class ChestRoute:
    """What a run does about the chests of its battles; a theme with a rule of its own overrides it."""

    def more_chests(self, current):
        """A battle starts: what the run adds to the chance of each place of a chest."""
        return 0

    def place_chests(self, current, stage_id):
        """A battle starts: the fields of it which tell the client what to place."""
        theme = roguelike_theme(self.theme_id)
        rng = Random(f"{_battle_seed(self.player_data, current, stage_id)}:chests")
        weights = economy("battle.chest_weights")
        return {"boxInfo": draw_chests(theme, theme["stages"][stage_id], weights, rng, self.more_chests(current))}

    def chest_gains(self, current, stage_id, battle):
        """A battle is won: the ingots of each chest, and those the mimics took away."""
        theme = roguelike_theme(self.theme_id)
        stats = report_stats(self.player_data, self.request_json, stage_id, True)
        opened, escaped = reported_chests(theme, stats, economy("battle.chest_mimic"), battle["boxInfo"])
        more = list(relic_fields(theme, current["inventory"], MORE_GOLD))
        golds = []
        for kind, count in opened.items():
            unit = chest_unit(theme, kind)
            gold = economy("battle.chest_pay")[kind] + sum(
                int(fields["count"]["value"]) for fields in more if fields["id"]["valueStr"] == unit
            )
            golds += [gold] * count
        stolen = escaped * economy("battle.chest_theft")
        for enemy, (paid, taken) in economy("battle.thief_gold").items():
            golds += [paid] * enemy_totals(stats, *BEATEN).get(enemy, 0)
            stolen += taken * enemy_totals(stats, *LEFT).get(enemy, 0)
        return golds, stolen

    def pay_chests(self, current, stage_id, battle, reward):
        """A battle is won: offer the ingots of its chests and take what was stolen."""
        golds, stolen = self.chest_gains(current, stage_id, battle)
        reward["rewards"].extend(chest_groups(roguelike_theme(self.theme_id), golds, len(reward["rewards"])))
        if stolen:
            prop = current["player"]["property"]
            prop["gold"] = max(0, prop["gold"] - stolen)

    def place_guests(self, current, stage_id):
        """A battle starts: how many of its groups of guests stay; the client picks the group and the guest."""
        chances = economy("battle.stage_guest_chance").get(stage_id, (economy("battle.guest_chance"),))
        rng = Random(f"{_battle_seed(self.player_data, current, stage_id)}:guests")
        return sum(rng.random() < chance for chance in chances)

    def guest_relics(self, stage_id, guests):
        """A battle is won: how many relics its beaten guests drop."""
        return guests * economy("battle.guest_relics")

    def tool_parts(self, current, stage_id, number):
        """A battle is won: the items to pick one from for its opened 丰饶树冢 of this number."""
        return ()

    def pay_guests(self, current, stage_id, reward):
        """A battle is won: offer the relics of its guests and what its 丰饶树冢 give."""
        theme = roguelike_theme(self.theme_id)
        stats = report_stats(self.player_data, self.request_json, stage_id, True)
        rows = []
        if count := self.guest_relics(stage_id, beaten_guests(theme, stats)):
            shown = {item["id"] for group in reward["rewards"] for item in group["items"]}
            progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            pool = available_run_relics(
                theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
                run_progress=progress if ordinary_map(current["game"]) else None,
            )
            rng = Random(f"{_battle_seed(self.player_data, current, stage_id)}:guest-relics")
            drawn = draw_relics(
                rng, [relic for relic in pool if relic[0] not in shown], count, economy("battle.guest_relic_rarity"),
            )
            rows += [[item_id] for item_id, _ in drawn]
        if (tool := chest_unit(theme, TOOL)) is not None:
            rows += [self.tool_parts(current, stage_id, number) for number in range(skill_uses(stats, tool))]
        for offered in filter(None, rows):
            reward["rewards"].append({
                "index": len(reward["rewards"]), "done": False,
                "items": [{"sub": sub, "id": item_id, "count": 1} for sub, item_id in enumerate(offered)],
            })


EFFECTS = (RelicEffect(id=MORE_GOLD),)
