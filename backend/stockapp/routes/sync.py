from fastapi import APIRouter

from ..services import sync as sync_svc
from .models import SyncRequest

router = APIRouter(tags=["sync"])


@router.get("/sync")
def sync_settings():
    return sync_svc.get_settings()


@router.post("/sync")
def save_sync(request: SyncRequest):
    return sync_svc.save_settings(request.model_dump())
