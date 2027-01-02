"""act3autochess 卫戍协议:规程: what the server does for an effect or a trait, one entry per key of the tables.

An effect in force belongs to the strategy, an active bond, a worn item or a chosen extra. `run` is the running
game, its engine state `run["game"]`; how that state looks is written at `game.new_game`.
"""

from collections.abc import Callable
from dataclasses import dataclass

from ...registry import Entry, Registry
from ...resource.stock_base import log_unsupported
from ...util.run_random import Random
from . import pieces
from .state import rules, season_table


# What `Effect.equipped` may answer; without an answer the operator wears the item.
USED, REFUSED = "used", "refused"


@dataclass(frozen=True)
class Active:
    """One row of effectBuffInfoDataDict in force."""

    effect_id: str
    key: str
    params: dict
    # The operator that wears the item of this effect, and the item; None for other effects.
    char: dict | None = None
    item: dict | None = None
    # The row of game["extras"] of a chosen extra, where it may keep its own counts.
    extra: dict | None = None
    # The active bond of the effect.
    bond: str | None = None


@dataclass(frozen=True, kw_only=True)
class Effect(Entry):
    """The server's part of an effect key; the id is `key` of effectBuffInfoDataDict. `effect` is an `Active`.

    An entry without hooks is an effect the client applies by itself.
    """

    # An extra is chosen, or a strategy's command is loaded: (run, effect)
    taken: Callable | None = None
    # A rest phase begins, before the funds and the new goods: (run, effect)
    prep_start: Callable | None = None
    # The same moment for an item that lies unworn in the hand: (run, effect), the item is effect.item
    held: Callable | None = None
    # The funds of a round are paid: (run, effect, coins) -> coins
    income: Callable | None = None
    # The rest phase is over, after the traits of SERVER_PREP_FIN and before the fight: (run, effect)
    prep_fin: Callable | None = None
    # What is left of the funds at that moment: (run, effect, kept) -> coins kept for the next round, from 0
    carry: Callable | None = None
    # A fight is over, after the traits of SERVER_BATTLE_FIN: (run, effect, left), `left` enemies were not killed
    battle_fin: Callable | None = None
    # A piece in the shop is priced: (run, effect, identifier, price) -> price
    price: Callable | None = None
    # A piece is about to be bought: (run, effect, identifier) -> the identifier that is handed over
    bought_as: Callable | None = None
    # A piece was bought and paid: (run, effect, identifier)
    bought: Callable | None = None
    # Funds were spent, before the purchase, upgrade or refresh takes effect: (run, effect, count)
    spent: Callable | None = None
    # A piece came in on any way: (run, effect, piece), a row of game["chars"] or game["equips"]
    gained: Callable | None = None
    # Equal pieces became one: (run, effect, piece); the reward of an operator lies in the shop already
    merged: Callable | None = None
    # An operator is about to be sold: (run, effect, char) -> True when the effect did something else instead
    selling: Callable | None = None
    # The sale went through, for effects in force at the time of sale: (run, effect, char)
    sold: Callable | None = None
    # The shop was refreshed for the player's own click: (run, effect)
    refreshed: Callable | None = None
    # New goods lie in the shop, at the start of a round or after a refresh: (run, effect)
    drawn: Callable | None = None
    # The shop level went up: (run, effect)
    upgraded: Callable | None = None
    # Layers of a bond went up: (run, effect, bond, before, after), temporary ones apart
    layers: Callable | None = None
    # The operators of a bond are counted, for effects of active bonds only: (run, effect, bond, count) -> count
    bond_count: Callable | None = None
    # A trait of an operator is about to fire: (run, effect, char, event, times) -> times
    trait_times: Callable | None = None
    # An operator takes the item: (run, effect) -> USED, REFUSED or None
    equipped: Callable | None = None
    # The player uses a command or spell: (run, effect, target) -> False on refusal. A spell must return True
    # on success and targets its temporary position row including direction. A command targets a row
    # of game["chars"] or game["goods"], a board position or None, by skillInfoDataDict.targetType.
    use: Callable | None = None
    # The command was used and paid: (run, effect)
    used: Callable | None = None
    # The text of its item is shown: (run, effect) -> the number for {showtag_value_1}. `effect.item` is the item or
    # the good.
    shown: Callable | None = None


@dataclass(frozen=True, kw_only=True)
class TraitKind(Entry):
    """The server's part of a trait; the id is `effectType` of garrisonDataDict. `trait` is a `pieces.Trait`."""

    # The moment `trait.event` has come and its condition holds: (run, char, trait)
    fire: Callable | None = None
    # Its operator lies in the shop and is priced: (run, trait, price) -> price
    price: Callable | None = None
    # Its text is shown: (run, piece, trait) -> the number for {showtag_value_1}, or None
    shown: Callable | None = None


@dataclass(frozen=True, kw_only=True)
class Fight(Entry):
    """A fight between two rest phases; the id is its name in AutoChessGameStateType."""

    # The rest phase is over: (run, timestamp). Sets game["state"] and what `status` shows.
    start: Callable
    # Its fields of SceneStatus: (run) -> dict
    status: Callable
    # The same for the rest phase before it, None when there is nothing to show: (run) -> dict
    preview: Callable | None = None
    # wire.LAYERS_ADDED or wire.BATTLE_OVER came, maybe twice: (run, message_id, body, timestamp)
    receive: Callable
    # The fight starts, or its server came back: (run) -> an object kept in memory while it goes on. The
    # server calls its `step()` -> replies each bossStepSeconds and `receive(message_id, body)` -> replies for the
    # messages in `scene.STEP_MESSAGES`, until its `over` is true. `receive` above gets the other messages.
    # `KEPT` names the attributes saved with the fight. `broken` is set when its client was away.
    live: Callable
    # It is over before the client said so: (run, that object, timestamp). Ends the round by `rounds.end_fight`.
    finish: Callable


# The client reads these from the state it is sent.
ENTRIES = tuple(Effect(id=key) for key in (
    "acbattle_shop_char_cultivate_effect", "auto_chess_battle_chess_upgrade", "auto_chess_battle_give_all_equip",
    "auto_chess_change_map", "auto_chess_effect_replace", "char_attribute_mul", "char_dynamic_ability_new",
    "char_respawntime_mul", "enemy_attribute_add", "enemy_attribute_mul", "env_gbuff_new",
    "env_gbuff_new_with_verify",
))


def _effects():
    from . import bonds, choices, equips, skills, spells

    return (*ENTRIES, *bonds.ENTRIES, *equips.ENTRIES, *choices.ENTRIES, *skills.ENTRIES, *spells.ENTRIES)


def _traits():
    from . import traits

    return traits.ENTRIES


def _fights():
    from . import boss, rounds

    return (*rounds.ENTRIES, *boss.ENTRIES)


EFFECTS: Registry[Effect] = Registry("auto-chess-effects", _effects)
TRAITS: Registry[TraitKind] = Registry("auto-chess-traits", _traits)
FIGHTS: Registry[Fight] = Registry("auto-chess-fights", _fights)


def draws(run, purpose):
    """The generator of the next draw for `purpose`, fixed by the seed of the game."""
    counts = run["game"]["draws"]
    counts[purpose] = counts.get(purpose, 0) + 1
    return Random(f"{run['seed']}:{purpose}:{counts[purpose]}")


def supported(effect_id):
    return effect_id in season_table()["effectBuffInfoDataDict"] and all(
        EFFECTS.get(buff.key) is not None for buff in pieces.buffs(effect_id)
    )


def _commands(effect_id):
    """A strategy's command and those it grows into."""
    table = season_table()["skillInfoDataDict"]
    while effect_id:
        yield effect_id
        effect_id = table[effect_id]["unlockEffectId"]


def band_supported(band_id):
    """Whether a strategy may be offered: every effect of its commands has an entry."""
    bands = season_table()["bandDataListDict"]
    return band_id in bands and all(map(supported, _commands(bands[band_id]["effectId"])))


def report_unsupported():
    """An overview row for each effect key and trait type in use without an entry."""
    season = season_table()
    uses = [effect for _, band in season["bandDataListDict"] for effect in _commands(band["effectId"])]
    uses += [bond["effectId"] for _, bond in season["bondInfoDict"]]
    uses += [piece.effect_id for piece in pieces.catalog().values() if piece.effect_id]
    uses += [unit for pool in rules()["extraPools"].copy().values() for unit in pool.get("units", ())]
    for key in sorted({buff.key for effect_id in uses for buff in pieces.buffs(effect_id)}):
        if EFFECTS.get(key) is None:
            log_unsupported(f"auto-chess-effect:{key}", "卫戍协议的这种效果尚未实现，需要它的策略、装备和机变选项不出现")
    kinds = {
        trait.kind for piece in pieces.catalog().values() for trait in piece.traits if trait.event != "IN_BATTLE"
    }
    for kind in sorted(kinds):
        if TRAITS.get(kind) is None:
            log_unsupported(f"auto-chess-trait:{kind}", "卫戍协议的这种干员特质尚未实现，干员照常出现，特质不生效")
