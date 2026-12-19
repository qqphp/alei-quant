"""只统计目标交易日实际收到的行情，不以旧报价填补缺失。"""
from decimal import Decimal, InvalidOperation

from .coverage import BASIC, INDICES, counts, read_days, trading_days


def numeric(value):
    try:
        number = Decimal(value)
        return number if number.is_finite() else None
    except (InvalidOperation, TypeError, ValueError):
        return None


def summarize(conn, version, day=None):
    latest = trading_days(conn)
    if not latest:
        return {"status": "incomplete", "date": None, "latest": None, "version": version,
                "indices": [], "groups": {}, "coverage": {},
                "reason": "尚无已就绪的交易日，请先采集交易日历。"}
    days = trading_days(conn, day or latest[0], 2)
    if not days or day and days[0] != day:
        raise ValueError("请选择已到日线就绪时间的交易日")
    day = days[0]
    snapshot = read_days(conn, [day])[0]
    coverage = counts(snapshot)
    indices = [r["payload"] for r in conn.execute(
        """SELECT r.payload FROM daily_bar_index d JOIN source_records r ON r.id=d.source_id
           WHERE d.day=%s AND d.code=ANY(%s) AND r.batch_id=d.batch_id
             AND r.dataset='bars:d' AND r.code=d.code AND r.period=%s ORDER BY d.code""",
        (day, INDICES, str(day)),
    )]
    rows = []
    if snapshot["pool_version"]:
        rows = conn.execute(BASIC + """
            SELECT basic.payload AS basic,r.payload AS quote
            FROM effective_universe_snapshots s CROSS JOIN LATERAL unnest(s.codes) m(code)
            JOIN basic ON basic.code=m.code
            JOIN daily_bar_index d ON d.day=s.day AND d.code=m.code
            JOIN source_records r ON r.id=d.source_id AND r.batch_id=d.batch_id
            WHERE s.batch_id=%s AND basic.payload->>'type' IN ('1','5')
              AND coalesce(basic.payload->>'ipoDate','')<=s.day::text
              AND r.dataset='bars:d' AND r.code=d.code AND r.period=s.day::text ORDER BY m.code""",
            (snapshot["pool_version"],),
        ).fetchall()
    groups = {}
    for kind, label in (("1", "A 股"), ("5", "ETF")):
        group = {"asset": label, "members": 0, "trading": 0, "paused": 0, "unknown_status": 0,
                 "up": 0, "down": 0, "flat": 0, "unknown_change": 0, "amount": Decimal(0), "missing_amount": 0}
        moves, amounts = [], []
        for row in rows:
            if row["basic"]["type"] != kind:
                continue
            group["members"] += 1
            basic, quote = row["basic"], row["quote"]
            if quote.get("tradestatus") == "0":
                group["paused"] += 1
                continue
            if quote.get("tradestatus") != "1":
                group["unknown_status"] += 1
                continue
            group["trading"] += 1
            item = {"code": basic["code"], "code_name": basic.get("code_name") or "", "type": kind,
                    "date": quote["date"], "close": quote["close"], "pctChg": quote.get("pctChg"), "amount": quote.get("amount")}
            change, amount = numeric(quote.get("pctChg")), numeric(quote.get("amount"))
            if change is None:
                group["unknown_change"] += 1
            else:
                group["up" if change > 0 else "down" if change < 0 else "flat"] += 1
                moves.append((change, item))
            if amount is None or amount < 0:
                group["missing_amount"] += 1
            else:
                group["amount"] += amount
                amounts.append((amount, item))
        group["gainers"] = [item for value, item in sorted(moves, key=lambda pair: (-pair[0], pair[1]["code"])) if value > 0][:10]
        group["losers"] = [item for value, item in sorted(moves, key=lambda pair: (pair[0], pair[1]["code"])) if value < 0][:10]
        group["turnover"] = [item for _, item in sorted(amounts, key=lambda pair: (-pair[0], pair[1]["code"]))][:10]
        group["amount"] = str(group["amount"])
        if group["members"] != (coverage[kind]["present"] or 0):
            raise ValueError(f"{label} 日线索引与已发布行情不一致，请检查数据质量")
        if group["members"]:
            groups[kind] = group
    if len(indices) != coverage["2"]["present"]:
        raise ValueError("指数日线索引与已发布行情不一致")
    complete = not snapshot["unknown_codes"] and all(item["expected"] and item["missing"] == 0 for item in coverage.values())
    return {
        "status": "complete" if complete else "incomplete",
        "date": day, "latest": latest[0], "previous": days[1] if len(days) > 1 else None,
        "version": version, "pool_version": snapshot["pool_version"],
        "indices": indices, "groups": groups, "coverage": coverage,
        "unknown": len(snapshot["unknown_codes"] or []),
        "reason": None if snapshot["pool_version"] else "当日证券池未入库，股票与 ETF 暂无法统计。",
        "note": "按当日证券池和当前档案分类，缺档案的 ETF 按已发布的 ETF 日线接口识别。仅统计当日已入库日线。停牌不参与涨跌及排行。",
    }
