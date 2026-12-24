from fastapi import APIRouter
from fastapi import Request

from ..util.player_data import player_data_decorator
from ..util.faketime import faketime
from ..gacha import professions
from ..gacha.schedule import pool_is_live as opening_pool_is_live
from ..admin.gacha import ADMIN_POOL_RULE, get_pool_override
from ..building.clock import sync_opening_base_clock
from ..gacha.advanced_gacha import get_advanced_gacha_manager, opening_advanced_draw, opening_override_pool_detail
from ..gacha.base import opening_gacha_error
from ..gacha.cost import refresh_opening_free_pulls
from ..gacha.limited import opening_limited_claim
from ..gacha.normal_gacha import get_normal_gacha_manager, sync_opening_recruit_slots
from ..gacha.pools import get_opening_pool, pool_id_gacha_type_dict

router = APIRouter()


@router.post("/gacha/syncNormalGacha")
@player_data_decorator
async def gacha_syncNormalGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        sync_opening_recruit_slots(player_data)
        sync_opening_base_clock(player_data, int(faketime()))
        refresh_opening_free_pulls(player_data, int(faketime()))
    response = {}
    return response


@router.post("/gacha/normalGacha")
@player_data_decorator
async def gacha_normalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_normalGacha() or response


@router.post("/gacha/boostNormalGacha")
@player_data_decorator
async def gacha_boostNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_boostNormalGacha() or response


@router.post("/gacha/finishNormalGacha")
@player_data_decorator
async def gacha_finishNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_finishNormalGacha() or response


@router.post("/gacha/cancelNormalGacha")
@player_data_decorator
async def gacha_cancelNormalGacha(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_cancelNormalGacha() or response


@router.post("/gacha/refreshTags")
@player_data_decorator
async def gacha_refreshTags(player_data, request: Request):
    request_json = await request.json()
    response = {}

    normal_gacha_manager = get_normal_gacha_manager(player_data, request_json, response)
    return normal_gacha_manager.gacha_refreshTags() or response


@router.post("/gacha/advancedGacha")
@player_data_decorator
async def gacha_advancedGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_advanced_draw(player_data, request_json, 1)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_advancedGacha()

    return response


@router.post("/gacha/tenAdvancedGacha")
@player_data_decorator
async def gacha_tenAdvancedGacha(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_advanced_draw(player_data, request_json, 10)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_tenAdvancedGacha()

    return response


@router.post("/gacha/getPoolDetail")
@player_data_decorator
async def gacha_getPoolDetail(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        pool_id = request_json.get("poolId")
        if pool_id not in pool_id_gacha_type_dict:
            return opening_gacha_error(400, "gacha_pool_unavailable")
        pool = get_opening_pool(pool_id)
        if pool_id in professions.LOCAL_POOLS and not opening_pool_is_live(pool):
            return opening_gacha_error(400, "gacha_pool_closed")
        if (
            pool is not None
            and pool["gachaRuleType"] == ADMIN_POOL_RULE
            and pool_id not in professions.LOCAL_POOLS
            and opening_pool_is_live(pool)
        ):
            override = get_pool_override(pool_id)
            if override is not None:
                return opening_override_pool_detail(override)
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_getPoolDetail()

    return response


@router.post("/gacha/choosePoolUp")
@player_data_decorator
async def gacha_choosePoolUp(player_data, request: Request):
    if player_data.is_opening:
        return opening_gacha_error(400, "gacha_pool_unavailable")
    request_json = await request.json()
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_choosePoolUp()

    return response


@router.post("/gacha/getFreeChar")
@player_data_decorator
async def gacha_getFreeChar(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_limited_claim(player_data, request_json.get("poolId"))
    response = {}

    advanced_gacha_manager = get_advanced_gacha_manager(
        player_data, request_json, response
    )
    advanced_gacha_manager.gacha_getFreeChar()

    return response
