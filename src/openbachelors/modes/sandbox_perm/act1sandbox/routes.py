"""act1sandbox 沙中之火: its answers on the routes of its template."""
from fastapi import APIRouter, Request

from ....util.faketime import faketime
from ....util.player_data import player_data_decorator
from ....util.run_random import bind_mode
from ...run_economy import bind_economy
from ..topics import reclamation_topics, refresh_opening_reclamation
from . import battle, preparation, raids
from .map import close_blocks
from .parts import PARTS
from .table import TOPIC
from .world import World, error


router = APIRouter()


def _serve(name, act):
    @router.post(f"/sandboxPerm/sandboxV2/{name}")
    @player_data_decorator
    async def endpoint(player_data, request: Request):
        timestamp = int(faketime())
        refresh_opening_reclamation(player_data, timestamp)
        if TOPIC not in reclamation_topics() or player_data["sandboxPerm"]["isClose"]:
            return error("This Reclamation topic is closed")
        world = World(player_data, timestamp)
        bind_mode(player_data, TOPIC, str(world.summary["day"]))
        bind_economy("sandbox_perm", TOPIC)
        payload = await request.json()
        preparation.before_action(world, name, payload)
        reply = act(world, payload)
        raids.answer_calls(world)
        if world.run:
            close_blocks(world)
        return reply


ACTIONS = {
    "createGame": World.create, "discardAp": World.discard_ap, "nextDay": World.next_day,
    "settleDay": World.settle_day, "settleGame": World.settle_game,
    "setSquad": battle.set_squad, "battleStart": battle.start, "battleFinish": battle.finish,
}
for _actions in (ACTIONS, *(part.actions for part in PARTS)):
    for _name, _act in _actions.items():
        _serve(_name, _act)
