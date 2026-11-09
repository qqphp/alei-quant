"""证券池覆盖、导出与回填编排。"""
from datetime import date
from io import StringIO
import csv
from uuid import uuid4

from fastapi.responses import StreamingResponse

from .. import db, jobs, universe


def coverage(start: date, end: date, version: int | None):
    return universe.coverage(str(start), str(end), db.latest_version() if version is None else version)


def page(day: date, q: str, page: int, size: int, version: int | None):
    return universe.page(str(day), db.latest_version() if version is None else version, q, page, size)


def export(day: date, version: int | None):
    version = db.latest_version() if version is None else version
    source = universe.snapshot(str(day), version)

    def content():
        yield "\ufeffcode,tradeStatus,code_name\r\n"
        for page_no in range(1, (len(source["codes"]) + 999) // 1000 + 1):
            buffer = StringIO()
            writer = csv.writer(buffer)
            for row in universe.page(str(day), version, page=page_no, size=1000)["data"]:
                values = [str(row[field]) for field in ("code", "tradeStatus", "code_name")]
                values = ["'" + value if value.startswith(("=", "+", "-", "@")) else value for value in values]
                writer.writerow(values)
            yield buffer.getvalue()

    return StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="universe-{day}-v{version}.csv"'},
    )


def backfill_universe(start: date, end: date):
    status = universe.coverage(str(start), str(end), db.latest_version())
    operations = [{"method": "query_all_stock", "arguments": {"day": day}} for day in status["missing_days"]]
    identity = {"start": str(start), "end": str(end)}
    config = {
        "universe_range": identity,
        "operations": operations,
        "note": "按交易日采集历史成员和交易状态，名称保留回溯原值；不改用当前证券池",
    }
    with db.connect() as conn:
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("universe_backfill:" + db.dumps(identity),),
        )
        active = conn.execute(
            "SELECT id FROM jobs WHERE kind='collect' AND status IN ('queued','running','waiting') "
            "AND config->'universe_range'=%s ORDER BY created_at LIMIT 1",
            (db.jb(identity),),
        ).fetchone()
        if active:
            job_id = str(active["id"])
        elif operations:
            job_id = str(uuid4())
            conn.execute("INSERT INTO jobs(id,kind,config) VALUES(%s,'collect',%s)", (job_id, db.jb(config)))
        else:
            return {"job_id": None, "days": 0, "note": "区间交易日证券池均已有完整已发布快照"}
    return {"job_id": job_id, "days": len(operations), "note": config["note"]}


def backfill_history(start: date, end: date, asset: str, pool_mode: str):
    if start > end or end > date.today():
        raise ValueError("请检查回填日期，结束日期不得在未来")
    version = db.latest_version()
    days = universe.trading_days(str(start), str(end), version)
    day = days[-1]
    if pool_mode == "historical":
        pool = universe.members(str(start), day, version)
    else:
        pool = universe.snapshot(day, version)["codes"]
    types, classification_sources = universe.classify_pool(pool, version)
    asset_type = "1" if asset == "stock" else "5"
    codes = sorted({code for code in pool if types.get(code) == asset_type})
    if not codes:
        raise ValueError("当日证券池尚无对应类型的证券，未自动改用当前名单")
    if asset == "etf" and start < date(2026, 1, 5):
        raise ValueError("BaoStock ETF 历史覆盖从 2026-01-05 起")
    config = {
        "codes": codes,
        "start": str(start),
        "end": day,
        "frequency": "d",
        "pool_day": day,
        "pool_version": version,
        "asset": asset,
        "pool_mode": pool_mode,
        "classification_sources": classification_sources,
        "note": (
            "历史逐日证券池成员并集回填，包含区间内后来退出的证券；资产类型按固定版本档案映射"
            if pool_mode == "historical"
            else "结束日证券池回填，不等于区间内每一天的全市场历史股票池"
        ),
    }
    if classification_sources:
        config["note"] += "；缺档案成员仅采用明确核验的交易所分类：" + "、".join(classification_sources) + "（不补写来源档案/名称/状态）"
    active = db.one(
        "SELECT id FROM jobs WHERE kind='collect' AND status IN ('queued','running','waiting') AND config=%s",
        (db.jb(config),),
    )
    return {
        "job_id": str(active["id"]) if active else jobs.submit("collect", config),
        "codes": len(codes),
        "note": config["note"],
        "classification_sources": classification_sources,
    }
