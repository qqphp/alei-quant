"""目录、数据集浏览/导出与采集提交。"""
from io import StringIO
import csv
import re

from fastapi.responses import StreamingResponse

from .. import db, jobs
from ..catalog import catalogue, BY_METHOD, REFERENCE_DATASETS, validate_operation
from ..macro import MACRO_POLICIES, describe as describe_macro, policy as macro_policy
from ..interface_support import capabilities

KNOWN_DATASETS = {e.dataset for e in BY_METHOD.values()} | REFERENCE_DATASETS | {
    "bars:d", "bars:w", "bars:m", "bars:5", "bars:15", "bars:30", "bars:60", "official_actions",
}


def _require_dataset(dataset: str):
    if dataset not in KNOWN_DATASETS:
        raise ValueError("未知数据集")


def catalog():
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        evidence = conn.execute(
            "SELECT DISTINCT ON(method) method,status,fields,row_count,published_at "
            "FROM data_batches WHERE status='published' ORDER BY method,id DESC"
        ).fetchall()
        counts = conn.execute(
            "SELECT method,count(*) AS published_batches,"
            "count(*) FILTER(WHERE row_count>0) AS nonempty_batches,sum(row_count) AS received_rows "
            "FROM data_batches WHERE status='published' GROUP BY method"
        ).fetchall()
        source_stats = conn.execute("SELECT * FROM dataset_stats ORDER BY dataset").fetchall()
        version = conn.execute(
            "SELECT COALESCE(max(id),0) AS version FROM data_batches WHERE status='published'"
        ).fetchone()["version"]
    lookup = {r["method"]: r for r in evidence}
    collection = {r["method"]: r for r in counts}
    stats = {r["dataset"]: r for r in source_stats}
    return [
        {
            **e,
            "verification": lookup.get(e["method"]),
            "snapshot_version": version,
            "support": "采集发布、来源覆盖与历史用途分别核对",
            "historical_support": macro_policy(e["dataset"]),
            "capabilities": capabilities(e, collection.get(e["method"]), stats),
        }
        for e in catalogue()
    ]


def dataset_rows(dataset: str, code: str | None, page: int, size: int, version: int | None):
    _require_dataset(dataset)
    version = db.latest_version() if version is None else version
    return {
        **db.payload_page(dataset, code=code or None, version=version, page=page, size=size),
        "version": version,
        "page": page,
        "dataset": dataset,
        "historical_support": describe_macro(dataset, db.payloads(dataset, code=code or None, version=version))
        if dataset in MACRO_POLICIES
        else None,
    }


def dataset_export(dataset: str, code: str | None, version: int | None):
    _require_dataset(dataset)
    version = db.latest_version() if version is None else version
    methods = [
        e.method
        for e in BY_METHOD.values()
        if e.dataset == dataset or ((dataset.startswith("bars:") or dataset in REFERENCE_DATASETS) and e.dataset == "bars")
    ]
    if dataset == "official_actions":
        methods.append("verified_official_announcement")
    evidence = db.rows(
        "SELECT fields FROM data_batches WHERE method=ANY(%s) AND status='published' AND id<=%s ORDER BY id",
        (methods, version),
    )
    fields = list(dict.fromkeys(field for row in evidence for field in row["fields"]))

    def content():
        yield "\ufeff"
        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(fields)
        yield buffer.getvalue()
        for row in db.stream_payloads(dataset, code=code or None, version=version):
            buffer.seek(0)
            buffer.truncate(0)
            cells = []
            for field in fields:
                value = "" if row.get(field) is None else str(row[field])
                if value.startswith(("=", "+", "-", "@")) and not re.fullmatch(r"[+-]?[0-9]+([.][0-9]+)?", value):
                    value = "'" + value
                cells.append(value)
            writer.writerow(cells)
            yield buffer.getvalue()

    return StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{dataset.replace(":", "-")}-v{version}.csv"'},
    )


def collect(config: dict, *, start, end, codes, operations: list):
    if start > end or not codes and not operations:
        raise ValueError("请提供股票池或接口操作，并检查日期范围")
    config = dict(config)
    config["operations"] = [validate_operation(o) for o in operations]
    active = db.one(
        "SELECT id FROM jobs WHERE kind='collect' AND status IN ('queued','running') AND config=%s LIMIT 1",
        (db.jb(config),),
    )
    return {"job_id": str(active["id"]) if active else jobs.submit("collect", config)}
