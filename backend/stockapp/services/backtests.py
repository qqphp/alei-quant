"""回测运行与分段实验查询/提交编排。"""
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import Response

from .. import db, experiments
from ..engine import submit_backtest, replay


def create_backtest(config: dict):
    return {"job_id": submit_backtest(config)}


def list_runs(page: int, size: int, paged: bool):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        records = conn.execute(
            "SELECT r.id,r.manifest->'config' AS config,r.manifest->>'data_version' AS data_version,"
            "r.result->'metrics' AS metrics,j.status,j.created_at "
            "FROM backtest_runs r JOIN jobs j ON j.id=r.id "
            "ORDER BY j.created_at DESC,r.id DESC LIMIT %s OFFSET %s",
            (size, (page - 1) * size),
        ).fetchall()
        if not paged:
            return records
        total = conn.execute("SELECT count(*) AS total FROM backtest_runs").fetchone()["total"]
        return {"data": records, "total": total, "page": page, "size": size}


def create_experiment(payload: dict):
    return {"experiment_id": experiments.create(**payload)}


def list_experiments():
    return db.rows("SELECT id,name,selected,created_at FROM experiments ORDER BY created_at DESC LIMIT 100")


def experiment_detail(experiment_id: UUID):
    return experiments.detail(experiment_id)


def lock_experiment(experiment_id: UUID, candidate: int):
    return {"job_id": experiments.lock_choice(experiment_id, candidate)}


def replay_backtest(run_id: UUID):
    return {"job_id": replay(run_id)}


def run_detail(run_id: UUID):
    result = db.one(
        "SELECT r.*,j.status,j.error,j.peak_rss FROM backtest_runs r JOIN jobs j ON j.id=r.id WHERE r.id=%s",
        (run_id,),
    )
    if not result:
        raise HTTPException(404, "回测不存在")
    result["manifest"]["strategy"].pop("source_path", None)
    return result


def export_run(run_id: UUID):
    return Response(
        db.dumps(run_detail(run_id)),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="backtest-{run_id}.json"'},
    )
