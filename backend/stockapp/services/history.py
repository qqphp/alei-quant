"""按交易日核验日线覆盖。队列只接收服务端根据已发布数据生成的操作。"""
from datetime import date
from uuid import uuid4

from .. import db, jobs, universe
from ..coverage import ASSETS, ETF_DAILY_START, counts, read_days
from .quality import BULK, GAPS, MAX_ATTEMPTS, _operations, repair_activity


def _paused(conn, rows):
    batches = [r["pool_version"] for r in rows if r["stock_gaps"] or r["etf_gaps"]]
    if not batches:
        return set()
    return {(r["batch_id"], r["code"]) for r in conn.execute(
        """SELECT batch_id,code FROM universe_members WHERE batch_id=ANY(%s)
           AND payload->>'tradeStatus'='0'""", (batches,))}


def _state(row, kind, value, verified, bulk, failed):
    day = str(row["day"])
    if kind == "5" and row["day"] < ETF_DAILY_START:
        return "不支持"
    if kind != "2":
        if (day, "pool") in failed:
            return "采集失败"
        if not row["pool_version"] or row["unknown_codes"]:
            return "待核验"
        if not value["expected"]:
            if day not in verified or (day, kind) in bulk:
                return "待核验"
            return "无成员"
    if value["missing"]:
        return "采集失败" if (day, kind) in failed else "缺失"
    return "齐全"


def _plan(rows, kinds, activity, bulk, paused):
    active, rounds, failed, verified = activity
    operations, refresh, summary, records = [], [], {}, []
    previous = {}
    basic = False
    for kind in kinds:
        summary[kind] = dict(expected=0, present=0, missing=0, complete=0, pending=0, failed=0,
                             unsupported=0, empty=0, limited=0, exceptions=0)
    for row in reversed(rows):
        day = str(row["day"])
        values = counts(row)
        removed = failed.get((day, "pool"))
        allow_pool = len(rounds.get((day, "pool"), ())) < MAX_ATTEMPTS and not isinstance(removed, list)
        pool = {"method": "query_all_stock", "arguments": {"day": day}}
        if allow_pool:
            refresh.append(pool)
        need_pool, current = False, {}
        for kind in kinds:
            value, total = values[kind], summary[kind]
            if kind == "1" and row.get("exception"):
                total["exceptions"] += 1
            state = value["state"] = _state(row, kind, value, verified, bulk, failed)
            if state == "不支持":
                total["unsupported"] += 1
                continue
            for key in ("expected", "present", "missing"):
                total[key] += value[key] or 0
            if state == "齐全":
                total["complete"] += 1
                continue
            if state == "无成员":
                total["empty"] += 1
                continue
            if state in ("采集失败", "待核验"):
                total["failed" if state == "采集失败" else "pending"] += 1
            if kind != "2":
                need_pool |= not row["pool_version"] or not value["expected"] or bool(removed)
                if row["unknown_codes"] and len(rounds.get((day, "basic"), ())) < MAX_ATTEMPTS:
                    basic = True
            if len(rounds.get((day, kind), ())) >= MAX_ATTEMPTS:
                total["limited"] += 1
                continue
            if kind in BULK and ((value["missing"] or 0) > 20 or
                                 (not value["expected"] and (day, kind) not in bulk)):
                operations.append({"method": BULK[kind], "arguments": {"date": day}})
                continue
            issues = [{"code": c, "asset": kind, "paused": (row["pool_version"], c) in paused}
                      for c in row[GAPS[kind]] or []]
            for op in _operations(row, kind, issues):
                # 只合并连续缺口。交易日中间已存在的报价不再请求。
                code = op["arguments"]["code"]
                if code in previous:
                    op = previous[code]
                    op["arguments"]["end_date"] = day
                else:
                    operations.append(op)
                current[code] = op
        previous = current
        if need_pool and allow_pool:
            operations.append(pool)
        records.append({"day": day, "exception": bool(row.get("exception") and "1" in kinds), "coverage": {k: values[k] for k in kinds},
                        "removed": removed if isinstance(removed, list) else []})
    if basic:
        operations.insert(0, {"method": "query_stock_basic", "arguments": {}})
    return {"rows": records[::-1], "summary": summary, "active": active, "requests": len(operations),
            "refresh": len(refresh)}, operations, refresh


def _scan(conn, start, end, asset):
    version = conn.execute("SELECT coalesce(max(id),0) AS v FROM data_batches WHERE status='published'").fetchone()["v"]
    days = [date.fromisoformat(d) for d in universe.trading_days(str(start), str(end), version)]
    rows = read_days(conn, days, compact=True)
    bulk = {(r["day"], k) for r in conn.execute(
        """SELECT DISTINCT arguments->>'date' AS day,method FROM data_batches
           WHERE status='published' AND method=ANY(%s) AND arguments->>'date' BETWEEN %s AND %s""",
        (list(BULK.values()), str(start), str(end))) for k, method in BULK.items() if method == r["method"]}
    kinds = list(ASSETS) if asset == "all" else [asset]
    report, ops, pools = _plan(rows, kinds, repair_activity(conn, days), bulk, _paused(conn, rows))
    report.update(start=start, end=end, asset=asset, version=version)
    return report, ops, pools


def audit(start, end, asset="all"):
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return _scan(conn, start, end, asset)[0]


def submit(start, end, asset, action, schedule_key=None):
    with db.connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(81432003)")
        if schedule_key and conn.execute("SELECT 1 FROM jobs WHERE schedule_key=%s", (schedule_key,)).fetchone():
            return
        report, ops, pools = _scan(conn, start, end, asset)
        if report["active"]:
            if schedule_key:
                return
            raise ValueError("该区间仍有核验任务，请等待结束后重新核验")
        if action == "refresh":
            ops, asset = pools, "pool"
        elif action == "monthly" and pools and pools[0] not in ops:
            # 月检用区间首日抽查历史证券池是否回溯修订。
            ops.append(pools[0])
        if not ops and not schedule_key:
            raise ValueError("当前区间没有可执行的补采操作，请检查例外和补采次数")
        target = dict(start=str(start), end=str(end), asset=asset, action=action, version=report["version"])
        config = {"history": target, "operations": ops}
        job_id = uuid4()
        conn.execute("INSERT INTO jobs(id,kind,config,schedule_key,total) VALUES(%s,'collect',%s,%s,%s)",
                     (job_id, db.jb(config), schedule_key, len(ops)))
        return {"job_id": job_id, "requests": len(ops)}


def recheck(job_id, target):
    asset = target["asset"]
    report = audit(date.fromisoformat(target["start"]), date.fromisoformat(target["end"]),
                   "all" if asset == "pool" else asset)
    failed = db.one("""SELECT count(*) AS n FROM (
        SELECT DISTINCT ON(method,arguments) status FROM data_batches WHERE job_id=%s
        ORDER BY method,arguments,id DESC) t WHERE status='failed'""", (job_id,))["n"]
    notes = [f"{ASSETS[k]} 缺 {v['missing']}，待核验 {v['pending']} 天，采集失败 {v['failed']} 天"
             for k, v in report["summary"].items()]
    jobs.log(job_id, f"复核 {len(report['rows'])} 个交易日，版本 {report['version']}。" + "。".join(notes))
    if failed:
        raise ValueError(f"仍有 {failed} 项采集失败，成功批次已保留，请到数据质量查看并按剩余缺口补采")
