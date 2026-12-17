from uuid import UUID

from fastapi import APIRouter, Query

from ..services import backtests as backtests_svc
from .models import BacktestRequest, ExperimentRequest, ResearchChoice

router = APIRouter(tags=["backtests"])


@router.post("/backtests")
def create_backtest(request: BacktestRequest):
    return backtests_svc.create_backtest(request.model_dump(mode="json"))


@router.get("/backtests")
def runs(page: int = Query(1, ge=1), size: int = Query(100, ge=1, le=100), paged: bool = False):
    return backtests_svc.list_runs(page, size, paged)


@router.post("/experiments")
def create_experiment(request: ExperimentRequest):
    return backtests_svc.create_experiment(request.model_dump(mode="json"))


@router.get("/experiments")
def list_experiments():
    return backtests_svc.list_experiments()


@router.get("/experiments/{experiment_id}")
def experiment_detail(experiment_id: UUID):
    return backtests_svc.experiment_detail(experiment_id)


@router.post("/experiments/{experiment_id}/lock")
def lock_experiment(experiment_id: UUID, request: ResearchChoice):
    return backtests_svc.lock_experiment(experiment_id, request.candidate)


@router.post("/backtests/{run_id}/replay")
def replay_backtest(run_id: UUID):
    return backtests_svc.replay_backtest(run_id)


@router.get("/backtests/compare")
def compare_runs(ids: list[UUID] = Query(min_length=2)):
    return backtests_svc.comparison_runs(ids)


@router.get("/backtests/{run_id}")
def run_detail(run_id: UUID):
    return backtests_svc.run_detail(run_id)


@router.get("/backtests/{run_id}/export")
def export_run(run_id: UUID):
    return backtests_svc.export_run(run_id)
