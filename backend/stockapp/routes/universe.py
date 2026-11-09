from datetime import date

from fastapi import APIRouter, Query

from ..services import universe as universe_svc
from .models import UniverseRange, HistoryRequest

router = APIRouter(tags=["universe"])


@router.get("/universe/coverage")
def universe_coverage(start: date, end: date, version: int | None = Query(None, ge=0)):
    return universe_svc.coverage(start, end, version)


@router.get("/universe")
def universe_rows(
    day: date,
    q: str = "",
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=1000),
    version: int | None = Query(None, ge=0),
):
    return universe_svc.page(day, q, page, size, version)


@router.get("/universe/export")
def universe_export(day: date, version: int | None = Query(None, ge=0)):
    return universe_svc.export(day, version)


@router.post("/universe/backfill")
def backfill_universe(request: UniverseRange):
    return universe_svc.backfill_universe(request.start, request.end)


@router.post("/backfill")
def backfill(request: HistoryRequest):
    return universe_svc.backfill_history(request.start, request.end, request.asset, request.pool_mode)
