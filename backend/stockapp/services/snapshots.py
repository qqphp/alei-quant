"""本地数据库快照。只传输 COPY 数据，恢复时不执行压缩包提供的 SQL。"""
from datetime import datetime, timezone
import hashlib
import json
import logging
import re
from threading import Lock
import zipfile

from psycopg.generators import send

from .. import db
from ..config import ROOT, settings


DIRECTORY = ROOT / "runtime" / "snapshots"
MARKET = ("security_codes", "data_batches", "source_records", "universe_states", "universe_snapshots",
          "daily_bar_index", "daily_coverage", "latest_quotes", "etf_classification", "dataset_stats")
HISTORY = ("jobs", "job_logs", "backtest_runs", "experiments", "experiment_runs")
PERSONAL = ("schema_migrations", "request_usage", "strategies", "watchlist", "saved_filters", "sync_settings")
FULL = PERSONAL + HISTORY + MARKET
SERIAL = ("job_logs", "data_batches", "source_records", "universe_states")
FORMAT = "alei-copy-v1"
_lock = Lock()
_task = {"state": "idle", "message": ""}


def columns(conn):
    rows = conn.execute("""
        SELECT table_name, array_agg(column_name::text ORDER BY ordinal_position) AS names
        FROM information_schema.columns
        WHERE table_schema=current_schema() AND is_generated='NEVER'
        GROUP BY table_name
    """).fetchall()
    return {r["table_name"]: r["names"] for r in rows}


def versions(conn):
    return [r["version"] for r in conn.execute("SELECT version FROM schema_migrations ORDER BY version")]


def export(conn, kind, report):
    tables = MARKET if kind == "market" else FULL
    names = columns(conn)
    now = datetime.now(timezone.utc)
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    path = DIRECTORY / f"{kind}-{now.astimezone():%Y%m%d-%H%M%S-%f}.zip"
    temp = path.with_suffix(".partial")
    meta = dict(format=FORMAT, kind=kind, created=now.isoformat(), versions=versions(conn),
                version=conn.execute("SELECT coalesce(max(id),0) AS v FROM data_batches WHERE status='published'").fetchone()["v"],
                tables={}, sequences={})
    try:
        with zipfile.ZipFile(temp, "x", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
            for table in tables:
                report(f"正在导出 {table}")
                fields = names[table]
                select = ",".join(fields)
                where = ""
                if kind == "market" and table == "data_batches":
                    select = ",".join("NULL::uuid" if col == "job_id" else col for col in fields)
                    where = " WHERE status='published'"
                if kind == "market" and table == "source_records":
                    where = " WHERE batch_id IN (SELECT id FROM data_batches WHERE status='published')"
                digest = hashlib.sha256()
                query = f"COPY (SELECT {select} FROM {table}{where}) TO STDOUT WITH (ENCODING 'UTF8')"
                with archive.open(table + ".copy", "w", force_zip64=True) as out, conn.cursor() as cur:
                    with cur.copy(query) as stream:
                        buffer = bytearray()
                        written = 0
                        for row in stream:
                            buffer.extend(row)
                            if len(buffer) >= 1024 * 1024:
                                digest.update(buffer)
                                out.write(buffer)
                                written += len(buffer)
                                report(f"正在导出 {table} · 已读取 {written // 1048576:,} MiB")
                                buffer.clear()
                        digest.update(buffer)
                        out.write(buffer)
                    meta["tables"][table] = dict(columns=fields, rows=cur.rowcount, sha256=digest.hexdigest())
                if table in SERIAL:
                    # 证券池沿用原始记录编号，不能只按目前表内的 max(id) 重建序列。
                    meta["sequences"][table] = conn.execute(
                        f"SELECT last_value + is_called::int AS n FROM {table}_id_seq").fetchone()["n"]
            archive.writestr("manifest.json", json.dumps(meta, ensure_ascii=False))
        temp.rename(path)
        return path.name
    finally:
        temp.unlink(missing_ok=True)


def create(kind, report):
    if kind not in ("market", "full"):
        raise ValueError("快照类型无效")
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if kind == "full":
            require_idle(conn)
        return export(conn, kind, report)


def require_idle(conn):
    if conn.execute("SELECT 1 FROM jobs WHERE status IN ('running','queued','waiting') LIMIT 1").fetchone():
        raise ValueError("请先等待采集和回测任务结束，或取消排队及等待中的任务。")


def metadata(archive):
    if archive.getinfo("manifest.json").file_size > 128 * 1024:
        raise ValueError("快照清单过大")
    meta = json.loads(archive.read("manifest.json"))
    if meta["format"] != FORMAT or meta["kind"] not in ("market", "full"):
        raise ValueError("不支持的快照格式")
    tables = MARKET if meta["kind"] == "market" else FULL
    expected = {"manifest.json", *(t + ".copy" for t in tables)}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected) or set(meta["tables"]) != set(tables):
        raise ValueError("快照文件清单不匹配")
    return meta


def local_file(name):
    path = DIRECTORY / name
    if not re.fullmatch(r"[\w.-]+\.zip", name) or not path.is_file() or path.resolve().parent != DIRECTORY.resolve():
        raise ValueError("请在本地快照目录内选择 ZIP 文件")
    return path


def restore(name, report):
    with zipfile.ZipFile(local_file(name)) as archive, db.connect() as conn:
        meta = metadata(archive)
        tables = MARKET if meta["kind"] == "market" else FULL
        names = columns(conn)
        if meta["versions"] != versions(conn):
            raise ValueError("快照数据库版本与当前项目不一致")
        for table in tables:
            if sorted(meta["tables"][table]["columns"]) != sorted(names[table]):
                raise ValueError(f"{table} 字段与当前数据库不一致")
        # 防止备份和替换之间写入新任务。锁随事务释放，任何错误都回滚所有表和序列。
        conn.execute("SET LOCAL lock_timeout='10s'")
        conn.execute("LOCK TABLE " + ",".join(FULL) + " IN ACCESS EXCLUSIVE MODE")
        require_idle(conn)
        safety = export(conn, "full", lambda msg: report("恢复前备份 · " + msg))
        # 历史任务引用原来的数据版本，不能与另一套行情混用。
        replace = FULL if tables == FULL else HISTORY + MARKET
        conn.execute("TRUNCATE " + ",".join(replace) + " RESTART IDENTITY")
        for table in tables:
            report(f"正在恢复 {table}")
            info = meta["tables"][table]
            digest = hashlib.sha256()
            fields = ",".join(info["columns"])
            with archive.open(table + ".copy") as src, conn.cursor() as cur:
                with cur.copy(f"COPY {table} ({fields}) FROM STDIN WITH (ENCODING 'UTF8')") as stream:
                    while block := src.read(1024 * 1024):
                        digest.update(block)
                        stream.write(block)
                        # 索引写入慢于解压时，及时排空 libpq 的发送缓冲，避免积压数百 MB。
                        conn.wait(send(conn.pgconn))
                        report(f"正在恢复 {table} · 已读取 {src.tell() // 1048576:,} MiB")
                if digest.hexdigest() != info["sha256"] or cur.rowcount != info["rows"]:
                    raise ValueError(f"{table} 摘要或行数校验失败")
            if table in SERIAL:
                next_id = int(meta["sequences"][table])
                if next_id <= conn.execute(f"SELECT coalesce(max(id),0) AS n FROM {table}").fetchone()["n"]:
                    raise ValueError(f"{table} 序列异常")
                conn.execute(f"ALTER SEQUENCE {table}_id_seq RESTART WITH {next_id}")
        report("正在核对数据版本和证券池")
        require_idle(conn)
        if tables == MARKET and conn.execute("SELECT 1 FROM data_batches WHERE job_id IS NOT NULL OR status!='published' LIMIT 1").fetchone():
            raise ValueError("行情快照包含未发布批次或个人任务")
        version = conn.execute("SELECT coalesce(max(id),0) AS v FROM data_batches WHERE status='published'").fetchone()["v"]
        if versions(conn) != meta["versions"] or version != meta["version"] or conn.execute(
            "SELECT 1 FROM universe_snapshot_status WHERE invalid>0 LIMIT 1"
        ).fetchone():
            raise ValueError("行情版本或证券池关联校验失败")
    return safety


def listing():
    files = []
    for path in DIRECTORY.glob("*.zip"):
        try:
            with zipfile.ZipFile(local_file(path.name)) as archive:
                meta = metadata(archive)
                files.append(dict(name=path.name, size=path.stat().st_size, created=meta["created"],
                                  kind=meta["kind"], version=meta["version"], rows=meta["tables"]["source_records"]["rows"]))
        except (ValueError, OSError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile):
            files.append(dict(name=path.name, kind="invalid", created=""))
    return dict(directory=str(DIRECTORY), database=settings().db_name, task=_task.copy(),
                files=sorted(files, key=lambda f: str(f["created"]), reverse=True))


def run(action, name):
    def report(message):
        _task.update(message=message)

    try:
        if action == "restore":
            safety = restore(name, report)
            message = f"已恢复 {name}。恢复前的完整备份为 {safety}。请刷新页面读取新数据。"
        else:
            message = "已生成 " + create(action, report)
        _task.update(state="done", message=message)
    except Exception as exc:
        logging.exception("数据库快照操作失败")
        message = str(exc) if isinstance(exc, ValueError) else "操作失败，请检查快照完整性、数据库占用及可用磁盘空间。"
        _task.update(state="failed", message=message)
    finally:
        _lock.release()


def start(background, action, name="", confirm=""):
    if action == "restore":
        if not settings().db_name or confirm != settings().db_name:
            raise ValueError("请输入当前数据库名确认恢复")
        local_file(name)
    if not _lock.acquire(blocking=False):
        raise ValueError("已有快照任务进行中")
    _task.update(state="running", action=action, message="正在检查数据库和快照")
    background.add_task(run, action, name)
    return _task.copy()
