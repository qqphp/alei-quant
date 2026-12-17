from uuid import uuid4

from . import db


class Cancelled(Exception):
    pass


class BudgetPaused(Exception):
    pass


class CollectionSlice(Exception):
    pass


class SourceRetry(RuntimeError):
    pass


def submit_collection(config):
    # 同配置的并发请求必须在同一事务内完成查重和入队。等待额度的任务仍占用该配置。
    with db.connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('stockapp.manual_collection',0))")
        active = conn.execute(
            "SELECT id FROM jobs WHERE kind='collect' AND status IN ('queued','running','waiting') "
            "AND config=%s ORDER BY created_at LIMIT 1", (db.jb(config),),
        ).fetchone()
        if active:
            return str(active["id"])
        job_id = uuid4()
        conn.execute("INSERT INTO jobs(id,kind,config) VALUES(%s,'collect',%s)", (job_id, db.jb(config)))
        return str(job_id)


def log(job_id, message, level="info"):
    db.execute("INSERT INTO job_logs(job_id,level,message) VALUES(%s,%s,%s)", (job_id, level, message[:3000]))


def heartbeat(job_id, progress=None, total=None, checkpoint=None):
    fields, args = ["heartbeat_at=now()"], []
    for field, value in (("progress", progress), ("total", total), ("checkpoint", checkpoint)):
        if value is not None:
            fields.append(field + "=%s")
            args.append(db.jb(value) if field == "checkpoint" else value)
    job = db.one("UPDATE jobs SET " + ",".join(fields) + " WHERE id=%s RETURNING cancel_requested", [*args, job_id])
    if not job or job["cancel_requested"]:
        raise Cancelled("任务已取消")


def finish(job_id, status, error=None):
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET status=%s,error=%s,finished_at=now(),heartbeat_at=now() WHERE id=%s", (status, error, job_id))
        if status != "completed":
            conn.execute("UPDATE data_batches SET status='failed' WHERE job_id=%s AND status='staging'", (job_id,))

