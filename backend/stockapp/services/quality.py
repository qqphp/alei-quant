"""以交易日和资产为单位诊断缺口，复用串行采集队列。"""
from bisect import bisect_left, bisect_right
from datetime import date
from uuid import uuid4

from .. import db
from ..catalog import bar_fields
from ..coverage import BASIC, ETF_DAILY_START, INDICES, counts, read_days, trading_days

BULK = {"1": "query_daily_history_k_AStock", "5": "query_daily_history_k_ETF"}
GAPS = {"1": "stock_gaps", "5": "etf_gaps", "2": "index_gaps", "basic": "unknown_codes"}
MAX_ATTEMPTS = 3


def repair_activity(conn, days):
    """按实际到达的日期计轮数。一次任务内的分页、同日多代码和断点重试只算一轮。"""
    ordered = sorted(map(str, days))
    jobs = conn.execute(
        """SELECT id,status,started_at,progress,total,config->'quality' AS quality,config->'history' AS history
           FROM jobs WHERE kind='collect' AND (config ? 'quality' OR config ? 'history')
           ORDER BY created_at DESC"""
    ).fetchall()
    active, rounds, failed, verified = [], {}, {}, set()
    history_ids = []
    for job in jobs:
        target = job["history"] or job["quality"]
        start = target.get("start") or target["day"]
        end = target.get("end") or target["day"]
        if start > ordered[-1] or end < ordered[0]:
            continue
        if job["status"] in ("queued", "running", "waiting"):
            active.append({"id": job["id"], "status": job["status"], "progress": job["progress"],
                           "total": job["total"], "start": start, "end": end, "asset": target["asset"],
                           "action": target.get("action", "repair")})
        if job["history"]:
            history_ids.append(job["id"])
        elif job["started_at"]:
            key = start, target["asset"]
            if key not in rounds and job["status"] == "failed":
                failed[key] = True
            rounds.setdefault(key, set()).add(job["id"])

    batches = conn.execute(
        """SELECT DISTINCT ON(job_id,method,arguments) job_id,method,arguments,id,status,
                  CASE WHEN status='failed' THEN coverage->'conflict'->'removed' END AS removed
           FROM data_batches WHERE job_id=ANY(%s::uuid[]) AND status IN ('published','failed')
           ORDER BY job_id,method,arguments,id DESC""", (history_ids,),
    ).fetchall()
    methods = {v: k for k, v in BULK.items()}
    etfs = {r["code"] for r in conn.execute(BASIC + "SELECT code FROM basic WHERE payload->>'type'='5'").fetchall()} if batches else set()
    methods.update(query_all_stock="pool", query_stock_basic="basic")
    for batch in sorted(batches, key=lambda r: r["id"]):
        args = batch["arguments"]
        first = args.get("date") or args.get("day") or args.get("start_date") or ordered[0]
        last = args.get("end_date", first if args else ordered[-1])
        kind = methods.get(batch["method"])
        if not kind:
            kind = "2" if args.get("code") in INDICES else "5" if args.get("code") in etfs else "1"
        for day in ordered[bisect_left(ordered, first):bisect_right(ordered, last)]:
            key = day, kind
            rounds.setdefault(key, set()).add(batch["job_id"])
            if batch["status"] == "failed":
                failed[key] = batch["removed"] or True
            elif kind == "pool":
                verified.add(day)
                failed.pop(key, None)
    return active, rounds, failed, verified


def _attempts(conn, day):
    active, rounds, _, _ = repair_activity(conn, [day])
    attempts = {}
    for kind in (*GAPS, "pool"):
        job = next((j for j in active if j["asset"] in (kind, "all")), None)
        attempts[kind] = {"attempts": len(rounds.get((str(day), kind), ())), "active": job and job["id"]}
    return attempts


def _evidence(conn, day):
    # 区分完整响应中没有该代码、请求失败和从未请求。不推断供应商永久不覆盖。
    rows = conn.execute(
        """SELECT DISTINCT ON (target) target,id,status,row_count,
                 CASE WHEN status='failed' THEN coverage->>'protocol_complete' END AS complete
           FROM (
             SELECT id,method AS target,status,row_count,coverage FROM data_batches
             WHERE method=ANY(%s) AND arguments->>'date'=%s
             UNION ALL
             SELECT id,arguments->>'code',status,row_count,coverage FROM data_batches
             WHERE method='query_history_k_data_plus' AND arguments->>'start_date'<=%s
               AND arguments->>'end_date'>=%s AND coalesce(arguments->>'frequency','d')='d'
               AND coalesce(arguments->>'adjustflag','3')='3'
           ) attempts WHERE target IS NOT NULL AND status IN ('published','failed') ORDER BY target,id DESC""",
        (list(BULK.values()), str(day), str(day), str(day)),
    ).fetchall()
    return {r["target"]: r for r in rows}


def _reason(kind, day, profile, evidence):
    if kind == "pre":
        return "尚未上市"
    if kind == "basic":
        return "缺少可识别的证券档案"
    if profile.get("trade_status") == "0":
        return "证券池标记停牌"
    if kind == "5" and day < ETF_DAILY_START:
        return "早于项目 ETF 日线核验起点"
    record = max((evidence[k] for k in (profile["code"], BULK.get(kind)) if k in evidence),
                 key=lambda r: r["id"], default=None)
    if not record:
        return "未找到当日采集记录"
    if record["status"] == "published" or record["complete"] == "true" and not record["row_count"]:
        return "接口未返回当日行情"
    return "采集失败"


def _issues(conn, row):
    day = row["day"]
    missing = [(kind, code) for kind, key in {**GAPS, "pre": "pre_listing"}.items()
               for code in row[key] or []]
    if not missing:
        return []
    profiles = conn.execute(BASIC + """
        SELECT m.code,coalesce(b.payload->>'code_name',u.payload->>'code_name','') AS name,
               u.payload->>'tradeStatus' AS trade_status
        FROM unnest(%s::text[]) m(code) LEFT JOIN basic b ON b.code=m.code
        LEFT JOIN universe_members u ON u.batch_id=%s AND u.code=m.code""",
        ([code for _, code in missing], row["pool_version"]),
    ).fetchall()
    profiles = {r["code"]: r for r in profiles}
    evidence = _evidence(conn, day)
    return [{"asset": kind, "code": code, "name": profiles[code]["name"],
             "paused": profiles[code]["trade_status"] == "0",
             "reason": _reason(kind, day, profiles[code], evidence)}
            for kind, code in sorted(missing)]


def _operations(row, asset, issues):
    day = str(row["day"])
    if asset == "pool":
        return [] if row["pool_version"] else [{"method": "query_all_stock", "arguments": {"day": day}}]
    if asset == "basic":
        return [{"method": "query_stock_basic", "arguments": {}}] if row["unknown_codes"] else []
    if asset == "5" and row["day"] < ETF_DAILY_START:
        return []
    codes = [r["code"] for r in issues if r["asset"] == asset and not r["paused"]]
    # 大面积缺失用当日批量接口，避免为全市场逐只发起数千次请求。
    if asset in BULK and len(codes) > 20:
        return [{"method": BULK[asset], "arguments": {"date": day}}]
    fields = bar_fields(asset, "d")
    return [{"method": "query_history_k_data_plus",
             "arguments": {"code": code, "fields": fields,
                           "start_date": day, "end_date": day, "frequency": "d", "adjustflag": "3"}}
            for code in codes]


def inspect_day(day=None):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        days = trading_days(conn, day, 21)
        if not days:
            return {"day": None, "history": [], "issues": []}
        rows = read_days(conn, days)
        selected = rows[0]
        history = [{"day": row["day"], "pool_version": row["pool_version"], "coverage": counts(row),
                    "unknown": len(row["unknown_codes"] or []), "pre_listing": len(row["pre_listing"] or [])}
                   for row in rows]
        issues = _issues(conn, selected)
        if event := selected.get("exception"):
            issues.append({"asset": "change", "code": event["code"], "name": event["name"],
                           "reason": f"已核验 · 代码变更为 {event['successor']}，无需补采",
                           "source_url": event["source_url"], "announcement": event["announcement"]})
        attempts = _attempts(conn, selected["day"])
        plans = {}
        for kind in (*GAPS, "pool"):
            ops = _operations(selected, kind, issues)
            state = attempts.get(kind, {"attempts": 0, "active": None})
            if ops:
                plans[kind] = {**state, "requests": len(ops)}
        return {"day": selected["day"], "latest": trading_days(conn)[0], "history": history[:20],
                "older": days[20] if len(days) > 20 else None, "issues": issues, "plans": plans,
                "max_attempts": MAX_ATTEMPTS}


def repair(day, asset):
    with db.connect() as conn:
        # 读取实时缺口，不接收前端指定的代码或方法。并发点击共用一条任务。
        conn.execute("SELECT pg_advisory_xact_lock(81432003)")
        if trading_days(conn, day) != [day]:
            raise ValueError("只能补采已经就绪的交易日")
        state = _attempts(conn, day).get(asset, {})
        if state.get("active"):
            return {"job_id": state["active"], "reused": True}
        if state.get("attempts", 0) >= MAX_ATTEMPTS:
            raise ValueError("当日该资产已达补采上限，请检查来源与任务日志")
        row = read_days(conn, [day])[0]
        operations = _operations(row, asset, _issues(conn, row))
        if not operations:
            raise ValueError("没有可补采的缺口，请刷新数据质量")
        config = {"quality": {"day": str(day), "asset": asset}, "operations": operations}
        job_id = uuid4()
        conn.execute("INSERT INTO jobs(id,kind,config) VALUES(%s,'collect',%s)", (job_id, db.jb(config)))
        return {"job_id": job_id, "reused": False}


def pending(target):
    """排队期间已被正常同步补齐的任务不再请求；完成后按同一口径复核。"""
    day, asset = date.fromisoformat(target["day"]), target["asset"]
    with db.connect() as conn:
        row = read_days(conn, [day])[0]
        return _operations(row, asset, _issues(conn, row))
