from uuid import UUID

from fastapi import APIRouter, Query

from ..services.jobs import list_jobs, get_job, cancel_job, retry_job

router = APIRouter(tags=["jobs"])


@router.get("/jobs")
def job_list(page: int = Query(1, ge=1), size: int = Query(100, ge=1, le=100), paged: bool = False):
    return list_jobs(page, size, paged)


@router.get("/jobs/{job_id}")
def job_detail(job_id: UUID, log_page: int = Query(1, ge=1), log_size: int = Query(200, ge=1, le=200)):
    return get_job(job_id, log_page, log_size)


@router.post("/jobs/{job_id}/cancel")
def cancel_job_route(job_id: UUID):
    return cancel_job(job_id)


@router.post("/jobs/{job_id}/retry")
def retry_job_route(job_id: UUID):
    return retry_job(job_id)
