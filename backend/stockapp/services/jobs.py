"""任务列表与详情查询。"""
from uuid import UUID

from fastapi import HTTPException

from .. import db


def list_jobs(page: int, size: int, paged: bool):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        records = conn.execute(
            "SELECT id,kind,config->'quality' AS quality,config->'history' AS history,status,progress,total,error,created_at,started_at,finished_at,heartbeat_at,cancel_requested "
            "FROM jobs WHERE status IN ('queued','running','waiting') OR id IN "
            "(SELECT id FROM jobs WHERE status NOT IN ('queued','running','waiting') ORDER BY created_at DESC,id DESC LIMIT %s OFFSET %s) "
            "ORDER BY (status IN ('queued','running','waiting')) DESC,created_at DESC,id DESC",
            (size, (page - 1) * size),
        ).fetchall()
        if not paged:
            return records
        total = conn.execute(
            "SELECT count(*) AS total FROM jobs WHERE status NOT IN ('queued','running','waiting')"
        ).fetchone()["total"]
        return {
            "data": records,
            "total": total,
            "page": page,
            "size": size,
            "active_count": sum(row["status"] in ("queued", "running", "waiting") for row in records),
        }


def get_job(job_id: UUID, log_page: int, log_size: int):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        job = conn.execute("SELECT * FROM jobs WHERE id=%s", (job_id,)).fetchone()
        if not job:
            raise HTTPException(404, "任务不存在")
        job["logs"] = conn.execute(
            "SELECT level,message,created_at FROM job_logs WHERE job_id=%s ORDER BY id DESC LIMIT %s OFFSET %s",
            (job_id, log_size, (log_page - 1) * log_size),
        ).fetchall()
        job["logs_total"] = conn.execute(
            "SELECT count(*) AS total FROM job_logs WHERE job_id=%s", (job_id,)
        ).fetchone()["total"]
        job["log_page"], job["log_size"] = log_page, log_size
        return job


def cancel_job(job_id: UUID):
    db.execute(
        "UPDATE jobs SET cancel_requested=true,"
        "status=CASE WHEN status IN ('queued','waiting') THEN 'cancelled' ELSE status END,"
        "finished_at=CASE WHEN status IN ('queued','waiting') THEN now() ELSE finished_at END "
        "WHERE id=%s AND status IN ('queued','running','waiting')",
        (job_id,),
    )
    return {"ok": True}


def retry_job(job_id: UUID):
    updated = db.execute(
        "UPDATE jobs SET status='queued',cancel_requested=false,error=NULL,finished_at=NULL,retry_after=NULL,"
        "checkpoint=checkpoint-'retry_count' WHERE id=%s AND NOT(config ? 'quality') "
        "AND (NOT(config ? 'history') OR progress < total) AND status IN ('failed','cancelled','interrupted')",
        (job_id,),
    )
    if not updated:
        raise ValueError("仅失败、取消或中断任务可重跑。补采任务请从数据质量重新核验。")
    return {"job_id": str(job_id)}
