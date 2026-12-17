"""系统概览与健康相关查询。"""
from .. import db
from ..config import settings
from ..asset_rules import ETF_CODES, ETF_START, ETF_END, GROWTH_END
from ..market_summary import summarize


def health_payload():
    result = db.one(
        "SELECT current_database() AS database, version() AS postgres, "
        "(SELECT max(id) FROM data_batches WHERE status='published') AS version, "
        "(SELECT requests FROM request_usage WHERE day=(now() AT TIME ZONE 'Asia/Shanghai')::date) AS requests, "
        "(SELECT count(*) FROM jobs WHERE status IN ('queued','running','waiting')) AS active_jobs, "
        "EXISTS(SELECT 1 FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=81432002 AND objsubid=1 "
        "AND database=(SELECT oid FROM pg_database WHERE datname=current_database()) AND granted) AS worker"
    )
    return {
        "status": "ok",
        "database": result["database"],
        "worker": result["worker"],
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


def overview_payload():
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        stats = conn.execute("SELECT * FROM dataset_stats ORDER BY dataset").fetchall()
        version = conn.execute(
            "SELECT COALESCE(max(id),0) AS version FROM data_batches WHERE status='published'"
        ).fetchone()["version"]
        market_summary = summarize(conn, version)
        counts = conn.execute("SELECT status,count(*) AS count FROM jobs GROUP BY status").fetchall()
        usage = conn.execute("SELECT * FROM request_usage ORDER BY day DESC LIMIT 7").fetchall()
        coverage = conn.execute(
            """WITH day AS (
          SELECT s.day::text AS day,s.codes FROM universe_snapshots s JOIN data_batches b ON b.id=s.batch_id
          WHERE b.status='published' ORDER BY s.day DESC,s.batch_id DESC LIMIT 1
        ), pool AS (
          SELECT unnest(d.codes) AS code,d.day FROM day d
        ), basic AS (
          SELECT DISTINCT ON(r.code) r.code,r.payload->>'type' AS type FROM source_records r JOIN data_batches b ON b.id=r.batch_id
          WHERE r.dataset='instruments' AND b.status='published' ORDER BY r.code,r.batch_id DESC
        ) SELECT CASE basic.type WHEN '1' THEN 'A 股' ELSE 'ETF' END AS asset,pool.day AS date,count(*) AS expected,
          count(*) FILTER(WHERE q.period::text=pool.day) AS present,
          count(*) FILTER(WHERE q.period::text IS DISTINCT FROM pool.day) AS missing,
          COALESCE((array_agg(pool.code ORDER BY pool.code) FILTER(WHERE q.period::text IS DISTINCT FROM pool.day))[1:10],'{}') AS examples
        FROM pool JOIN basic ON basic.code=pool.code LEFT JOIN latest_quotes q ON q.code=pool.code
        WHERE basic.type IN ('1','5') GROUP BY basic.type,pool.day ORDER BY basic.type"""
        ).fetchall()
    return {
        "datasets": stats,
        "indices": market_summary["indices"],
        "market_summary": market_summary,
        "version": version,
        "market_coverage": coverage,
        "jobs": counts,
        "usage": usage,
        "coverage_note": "按当日证券池及当前档案类型核对最新日线，不代表全历史完整",
    }
