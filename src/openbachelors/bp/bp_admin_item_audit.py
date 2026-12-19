from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..util import admin_item_audit
from ..util.item_audit_labels import ItemAuditCategory


router = APIRouter(include_in_schema=False)


class RollbackDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shortfall: dict[str, Annotated[StrictInt, Field(ge=1)]] = Field(default_factory=dict, max_length=200)


class RetentionDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    retention: Annotated[StrictInt, Field(ge=1, le=2000)]


async def respond(call, *args):
    try:
        return await call(*args)
    except admin_item_audit.ItemAuditError as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from None


@router.get("/api/players/{player_id}/item-audit")
async def item_audit_list(
    player_id: str, category: ItemAuditCategory | None = None, item: str | None = Query(None, max_length=200),
    before: int | None = Query(None, ge=1), limit: int = Query(50, ge=1, le=200),
):
    return await respond(admin_item_audit.list_records, player_id, category, item, before, limit)


@router.get("/api/players/{player_id}/item-audit/{record_id}")
async def item_audit_record(player_id: str, record_id: int):
    return await respond(admin_item_audit.get_record, player_id, record_id)


@router.get("/api/players/{player_id}/item-audit/{record_id}/rollback")
async def item_audit_preview(player_id: str, record_id: int):
    return await respond(admin_item_audit.preview_rollback, player_id, record_id)


@router.post("/api/players/{player_id}/item-audit/{record_id}/rollback")
async def item_audit_rollback(player_id: str, record_id: int, draft: RollbackDraft):
    return await respond(admin_item_audit.rollback_record, player_id, record_id, draft.shortfall)


@router.get("/api/item-audit/settings")
async def item_audit_settings():
    return await admin_item_audit.get_settings()


@router.put("/api/item-audit/settings")
async def update_item_audit_settings(draft: RetentionDraft):
    return await respond(admin_item_audit.save_settings, draft.retention)
