from fastapi import APIRouter, Request, Response

from ..util.faketime import faketime
from ..util.opening_reclamation import opening_reclamation_available
from ..util.opening_reclamation_shop import (
    buy_opening_reclamation_good,
    opening_reclamation_shop_catalog,
    reclamation_shop_topic,
)
from ..util.opening_side_story import is_side_story_shop, live_side_stories, side_story_shop_id
from ..util.opening_side_story_shop import buy_side_story_good, side_story_market_listing
from ..util.player_data import player_data_decorator

router = APIRouter()


@router.post("/templateShop/getGoodList")
@player_data_decorator
async def templateShop_getGoodList(player_data, request: Request):
    request_json = await request.json()
    shop_id = request_json.get("shopId")
    if player_data.is_opening and shop_id is not None:
        timestamp = int(faketime())
        for activity_id in live_side_stories(timestamp):
            if shop_id == side_story_shop_id(activity_id):
                return side_story_market_listing(player_data, timestamp, activity_id)
        if is_side_story_shop(shop_id):
            return {"result": 1, "error": "Activity rewards are unavailable"}
    if player_data.is_opening and reclamation_shop_topic(shop_id):
        if not opening_reclamation_available(player_data):
            return {"result": 1, "error": "Reclamation Algorithm is locked"}
        return opening_reclamation_shop_catalog(player_data, shop_id, int(faketime()))
    return {
        "data": {
            "shopId": "fake_shop",
            "type": "SHOP_RARITY_GROUP",
        },
        "nextSyncTime": -1,
    }


@router.post("/templateShop/buyGood")
@player_data_decorator
async def templateShop_buyGood(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    request_json = await request.json()
    shop_id = request_json.get("shopId")
    timestamp = int(faketime())
    if shop_id is not None:
        for activity_id in live_side_stories(timestamp):
            if shop_id == side_story_shop_id(activity_id):
                return buy_side_story_good(
                    player_data, request_json.get("goodId"), request_json.get("count"), timestamp, activity_id
                )
    if is_side_story_shop(shop_id):
        return {"result": 1, "error": "Activity rewards are unavailable"}
    if not reclamation_shop_topic(shop_id):
        return Response(status_code=404)
    if not opening_reclamation_available(player_data):
        return {"result": 1, "error": "Reclamation Algorithm is locked"}
    return buy_opening_reclamation_good(
        player_data, shop_id, request_json["goodId"], request_json["count"], int(faketime())
    )
