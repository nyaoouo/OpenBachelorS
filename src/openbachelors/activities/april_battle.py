"""Battle services for editions selected from the April collection."""

from dataclasses import dataclass
from typing import Callable
from uuid import uuid4

from fastapi import Request

from ..const.filepath import ACTIVITY_TABLE, TMPL_JSON
from ..content.requests import json_payload, refused
from ..quest.drops import grant_battle_item
from ..registry import Entry
from ..shop.home_bundles import grant_emoticon_theme
from ..user.skin_reward import grant_opening_skin
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.const_json_loader import const_json_loader
from ..util.helper import decode_battle_log
from ..util.player_data import player_data_decorator


@dataclass(frozen=True, kw_only=True)
class AprilBattle(Entry):
    # Opening the collection on a save which has not played this edition.
    initial: Callable[[], dict]
    # Whether the stage can start with this edition's progress.
    playable: Callable[[object, str], bool]
    # Settle one fresh report for a stage, returning its native response.
    settle: Callable[[object, str, dict], dict]
    # Reply on a save with no local April run.
    legacy: Callable[[], dict]
    # An edition with an AP refund field in its start reply.
    ap_fail_return: int | None = None
    # Claim one tracked reward by ID, returning the items actually granted.
    claim: Callable[[object, str], list] | None = None


def refresh_edition(player_data, run, edition):
    saves = run.setdefault("editions", {})
    if edition.id in saves:
        return
    april = player_data["aprilFool"]
    if edition.id not in april or april[edition.id].copy() == const_json_loader[TMPL_JSON]["aprilFool"][edition.id].copy():
        if edition.id in april:
            del april[edition.id]
        april[edition.id] = edition.initial()
    saves[edition.id] = {}


def stage_rewards(player_data, stage_id):
    rows = const_json_loader[ACTIVITY_TABLE]["actFunData"]["stages"][stage_id]["stageDropInfo"]
    actual = []
    for _, row in rows:
        if row["type"] == "CHAR_SKIN":
            if not grant_opening_skin(player_data, row["id"]):
                continue
        elif row["type"] == "EMOTICON_SET":
            if row["id"] in player_data["emoticon"]["unlockTheme"].copy():
                continue
            grant_emoticon_theme(player_data, row["id"])
        elif not grant_battle_item(player_data, row):
            continue
        actual.append(row.copy())
    return actual


def register(router, edition, get_run, legacy_id):
    prefix = f"/{edition.id}"
    start_fields = {} if edition.ap_fail_return is None else {"apFailReturn": edition.ap_fail_return}

    def session(player_data):
        run = get_run(player_data)
        return run.get("editions", {}).get(edition.id) if run is not None else None

    @router.post(prefix + "/battleStart", name=f"{edition.id}_battleStart")
    @player_data_decorator
    async def start(player_data, request: Request):
        payload = await json_payload(request)
        save = session(player_data)
        if save is None:
            return {"result": 0, "battleId": legacy_id, **start_fields}
        stage_id = payload.get("stageId")
        if not edition.playable(player_data["aprilFool"][edition.id], stage_id):
            raise refused("关卡尚未解锁")
        attempt = save.get("attempt")
        if not attempt or "response" in attempt or attempt["stageId"] != stage_id:
            save["attempt"] = {"battleId": str(uuid4()), "stageId": stage_id}
        return {"result": 0, "battleId": save["attempt"]["battleId"], **start_fields}

    @router.post(prefix + "/battleFinish", name=f"{edition.id}_battleFinish")
    @player_data_decorator
    async def finish(player_data, request: Request):
        payload = await json_payload(request)
        save = session(player_data)
        if save is None:
            log_battle_log_if_necessary(player_data, payload["data"])
            return edition.legacy()
        try:
            summary = decode_battle_log(player_data, payload["data"])
        except ValueError:
            raise refused("无效的战斗结果") from None
        attempt = save.get("attempt")
        if not attempt or (summary.get("battleId") or payload.get("battleId")) != attempt["battleId"]:
            raise refused("战斗已失效")
        if "response" not in attempt:
            if "battleData" not in summary and "battleData" in payload:
                summary["battleData"] = payload["battleData"]
            attempt["response"] = edition.settle(player_data, attempt["stageId"], summary)
        return attempt["response"].copy()

    if edition.claim is not None:
        @router.post(prefix + "/recvReward", name=f"{edition.id}_recvReward")
        @player_data_decorator
        async def receive_reward(player_data, request: Request):
            if session(player_data) is None:
                raise refused("活动未开放")
            payload = await json_payload(request)
            return {"items": edition.claim(player_data, payload.get("rewardId"))}
