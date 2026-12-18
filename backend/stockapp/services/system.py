"""系统概览与健康相关查询。"""
from .. import db
from ..config import settings
from ..asset_rules import ETF_CODES, ETF_START, ETF_END, GROWTH_END
from ..market_summary import summarize
from ..coverage import CALENDAR_SQL, cutoff


def health_payload():
    result = db.one(
        "SELECT current_database() AS database, version() AS postgres, "
        f"({CALENDAR_SQL}) AS market_day, "
        "(SELECT max(id) FROM data_batches WHERE status='published') AS version, "
        "(SELECT requests FROM request_usage WHERE day=(now() AT TIME ZONE 'Asia/Shanghai')::date) AS requests, "
        "(SELECT count(*) FROM jobs WHERE status IN ('queued','running','waiting')) AS active_jobs, "
        "EXISTS(SELECT 1 FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=81432002 AND objsubid=1 "
        "AND database=(SELECT oid FROM pg_database WHERE datname=current_database()) AND granted) AS worker",
        (str(cutoff()), 1),
    )
    return {
        "status": "ok",
        "database": result["database"],
        "worker": result["worker"],
        "market_day": result.get("market_day"),
        "postgres": result["postgres"].split(",")[0],
        "version": result["version"] or 0,
        "requests_today": result["requests"] or 0,
        "request_budget": settings().request_budget,
        "active_jobs": result["active_jobs"],
        "backtest_assets": {
            "etf_codes": ETF_CODES,
            "etf_start": ETF_START,
            "etf_end": ETF_END,
            "growth_start": "2023-01-01",
            "growth_end": GROWTH_END,
        },
    }


def overview_payload(day=None):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        stats = conn.execute("SELECT * FROM dataset_stats ORDER BY dataset").fetchall()
        version = conn.execute(
            "SELECT COALESCE(max(id),0) AS version FROM data_batches WHERE status='published'"
        ).fetchone()["version"]
        market_summary = summarize(conn, version, day)
        counts = conn.execute("SELECT status,count(*) AS count FROM jobs GROUP BY status").fetchall()
        usage = conn.execute("SELECT * FROM request_usage ORDER BY day DESC LIMIT 7").fetchall()
    return {
        "datasets": stats,
        "indices": market_summary["indices"],
        "market_summary": market_summary,
        "version": version,
        "market_coverage": [{"date": market_summary["date"], **item} for item in market_summary["coverage"].values()],
        "jobs": counts,
        "usage": usage,
        "coverage_note": market_summary.get("note"),
    }
