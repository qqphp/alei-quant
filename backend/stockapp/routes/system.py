from datetime import date
from typing import Literal

from fastapi import APIRouter

from ..services.system import health_payload, overview_payload
from ..services import quality

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    return health_payload()


@router.get("/overview")
def overview(day: date | None = None):
    return overview_payload(day)


@router.get("/quality")
def quality_report(day: date | None = None):
    return quality.inspect_day(day)


@router.post("/quality/repair")
def repair_gaps(day: date, asset: Literal["1", "5", "2", "basic", "pool"]):
    return quality.repair(day, asset)
