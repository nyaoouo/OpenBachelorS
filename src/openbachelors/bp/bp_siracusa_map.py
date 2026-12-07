from fastapi import APIRouter, Depends

from .bp_social import require_opening_mode


router = APIRouter(dependencies=[Depends(require_opening_mode)])
