from fastapi import APIRouter

from ..services import strategies as strategies_svc
from .models import InstallRequest

router = APIRouter(tags=["strategies"])


@router.get("/strategies")
def strategies():
    return strategies_svc.list_strategies()


@router.post("/strategies/install")
def strategy_install(request: InstallRequest):
    return strategies_svc.install(request.path)


@router.patch("/strategies/{strategy_id}/{version}/{digest}")
def strategy_enable(strategy_id: str, version: str, digest: str, enabled: bool):
    return strategies_svc.set_enabled(strategy_id, version, digest, enabled)
