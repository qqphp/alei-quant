from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query
from pydantic import BaseModel

from ..services import data as data_svc, snapshots
from .models import CollectRequest

router = APIRouter(tags=["data"])


class SnapshotRequest(BaseModel):
    action: Literal["market", "full", "restore"]
    name: str = ""
    confirm: str = ""


@router.get("/snapshots")
def snapshot_list():
    return snapshots.listing()


@router.post("/snapshots", status_code=202)
def snapshot_start(request: SnapshotRequest, background: BackgroundTasks):
    return snapshots.start(background, request.action, request.name, request.confirm)


@router.get("/catalog")
def api_catalog():
    return data_svc.catalog()


@router.get("/datasets/{dataset}")
def dataset_rows(
    dataset: str,
    code: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=1000),
    version: int | None = Query(None, ge=0),
):
    return data_svc.dataset_rows(dataset, code, page, size, version)


@router.get("/datasets/{dataset}/export")
def dataset_export(dataset: str, code: str | None = None, version: int | None = Query(None, ge=0)):
    return data_svc.dataset_export(dataset, code, version)


@router.post("/collect")
def collect(request: CollectRequest):
    return data_svc.collect(request.model_dump(mode="json"), start=request.start, end=request.end, codes=request.codes, operations=request.operations)
