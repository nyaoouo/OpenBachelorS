"""Drop-in for the `random` functions in the rules of a run: every draw is fixed by the seed of that run.

A route binds the run it serves; without one the draws are ordinary. New rules draw from here or from
Random(f"{seed}:...") only, so that the same version, seed and requests always give the same replies.
"""
import os
import random as unseeded
from contextvars import ContextVar
from random import Random  # noqa: F401
from uuid import UUID


# Development only: every new run takes this seed.
RUN_SEED_ENV = "OBS_RUN_SEED"
MODE_DRAWS = "mode_draws"
# Every official seed is 18 of these.
SEED_CHARS = "0123456789AEIOUaeiou"
SEED_LENGTH = 18
_RUN = ContextVar("run_draws", default=None)


def new_run_seed():
    """A seed in the form of the official texts, so that a player can copy it and type it in again."""
    return os.environ.get(RUN_SEED_ENV) or "".join(unseeded.choices(SEED_CHARS, k=SEED_LENGTH))


def draws_outside_run(purpose):
    """The generator for a draw of the account: ordinary, but fixed together with the run seed in development."""
    seed = os.environ.get(RUN_SEED_ENV)
    return Random(f"{seed}:{purpose}") if seed else unseeded


def bind_run(find):
    """Serve the draws of this request; find() gives (progress with its map_seed, place) or None outside a run."""
    _RUN.set({"find": find})


def bind_mode(player_data, mode, place):
    """Serve the draws of this request from the seed of a mode without a run seed of its own."""
    def find():
        if player_data.is_opening:
            modes = player_data.extra_save.save_obj.setdefault(MODE_DRAWS, {})
            return modes.setdefault(mode, {"map_seed": new_run_seed()}), place

    bind_run(find)


def restart_mode(player_data, mode):
    """A new run of the mode takes a new seed."""
    player_data.extra_save.save_obj.get(MODE_DRAWS, {}).pop(mode, None)


def _draws():
    run = _RUN.get()
    if run is None:
        return unseeded
    if "stream" not in run:
        found = run["find"]()
        if found is None:
            return unseeded
        progress, place = found
        # Counting by place keeps the other places unchanged when a test script gains or loses a step.
        counts = progress.setdefault("draws", {})
        counts[place] = counts.get(place, 0) + 1
        run["stream"] = Random(f"{progress['map_seed']}:draw:{place}:{counts[place]}")
    return run["stream"]


def random():
    return _draws().random()


def randint(low, high):
    return _draws().randint(low, high)


def randrange(*limits):
    return _draws().randrange(*limits)


def choice(options):
    return _draws().choice(options)


def choices(options, weights=None, **kwargs):
    return _draws().choices(options, weights, **kwargs)


def sample(options, count):
    return _draws().sample(options, count)


def shuffle(rows):
    _draws().shuffle(rows)


def weighted_sample(rng, weights, count=1):
    """Up to `count` different keys of {key: whole weight}, each drawn in proportion to its weight."""
    pool = {key: weight for key, weight in weights.items() if weight > 0}
    picked = []
    while pool and len(picked) < count:
        roll = rng.randrange(sum(pool.values()))
        for key, weight in pool.items():
            if roll < weight:
                break
            roll -= weight
        picked.append(key)
        del pool[key]
    return picked


def uuid4():
    return UUID(int=_draws().getrandbits(128), version=4)
