"""按同一已发布快照扫描本地 A 股。规则计算只依赖单只证券的有序日线。"""
import time
from dataclasses import asdict
from itertools import groupby

from fastapi import HTTPException

from .. import db, coverage, code_changes
from .. import screener_rules as rules


def _universe(conn, day, exchange, limit):
    pool = conn.execute("SELECT pool_version,cardinality(unknown_codes) AS unknown FROM daily_coverage WHERE day=%s",
                        (day,)).fetchone()
    if not pool:
        raise HTTPException(400, f"{day} 证券池未入库，请在数据中心的数据质量中补采")
    rows = conn.execute(
        coverage.BASIC + """
           SELECT i.code, COALESCE(i.payload->>'code_name','') AS name
           FROM effective_universe_snapshots s CROSS JOIN LATERAL unnest(s.codes) m(code)
           JOIN basic i ON i.code=m.code
           WHERE s.batch_id=%s AND i.payload->>'type'='1' AND i.code LIKE %s
             AND coalesce(i.payload->>'ipoDate','')<=s.day::text
           ORDER BY i.code LIMIT %s""",
        (pool["pool_version"], exchange + ".%" if exchange else "%", limit),
    ).fetchall()
    return {row["code"]: row for row in rows}, pool["unknown"]


def _series(conn, codes, days):
    # 跨变更日使用有效代码，禁止用来源回溯生成的同日别名替代缺失价格。
    if str(days[0]) < code_changes.CHANGE["effective_date"] <= str(days[-1]) and code_changes.CODES[1] in codes:
        old, new = code_changes.CODES
        series = conn.execute(
            """SELECT i.day::text AS date, r.payload->>'open' AS open, r.payload->>'high' AS high,
                      r.payload->>'low' AS low, r.payload->>'close' AS close, r.payload->>'volume' AS volume
               FROM daily_bar_index i JOIN source_records r ON r.id=i.source_id
               JOIN security_codes c ON c.code=i.code AND i.day>=c.valid_from
                 AND (c.valid_until IS NULL OR i.day<c.valid_until)
               WHERE i.code=ANY(%s) AND i.day=ANY(%s::date[]) ORDER BY i.day""", ([old, new], days)
        ).fetchall()
        if series:
            yield new, series
        codes = [code for code in codes if code not in (old, new)]
    # Stream one security at a time instead of materializing the market in Python.
    with conn.cursor(name="screener_bars") as cursor:
        cursor.execute(
            """SELECT i.code, i.day::text AS date,
                      r.payload->>'open' AS open, r.payload->>'high' AS high,
                      r.payload->>'low' AS low, r.payload->>'close' AS close,
                      r.payload->>'volume' AS volume
               FROM daily_bar_index i
               JOIN LATERAL (SELECT payload FROM source_records WHERE id=i.source_id LIMIT 1) r ON true
               WHERE i.day BETWEEN %s AND %s AND i.day=ANY(%s::date[])
                 AND i.code IN (SELECT unnest(%s::text[]))
               ORDER BY i.code,i.day""",
            (days[0], days[-1], days, codes),
        )
        for code, rows in groupby(cursor, key=lambda row: row["code"]):
            yield code, list(rows)


def _rule(rule_id, mode, require_mild):
    if rule_id == rules.RULE_VOLUME_BOTTOM_PRICE:
        minimum = rules.AVG_LOOKBACK + rules.DOWN_BARS + 1
        return minimum, minimum + rules.CONFIRM_WINDOW - 1, lambda rows: rules.scan_volume_bottom_price(rows, require_mild=False), {
            "down_bars": rules.DOWN_BARS,
            "avg_lookback": rules.AVG_LOOKBACK,
            "confirm_window": rules.CONFIRM_WINDOW,
            "volume_floor_ratio": rules.VOLUME_FLOOR_RATIO,
            "volume_confirm_min": rules.VOLUME_CONFIRM_MIN,
            "volume_mild_max": rules.VOLUME_MILD_MAX,
            "drawdown_max_ratio": rules.DRAWDOWN_MAX_RATIO,
            "require_mild_preferred": require_mild,
        }
    if rule_id == rules.RULE_RUBBING_WASH:
        minimum = rules.UP_LOOKBACK + 3
        return minimum, minimum + rules.CONFIRM_WINDOW - 1, rules.scan_rubbing_wash, {
            "up_lookback": rules.UP_LOOKBACK,
            "up_gain_min": rules.UP_GAIN_MIN,
            "confirm_window": rules.CONFIRM_WINDOW,
            "shadow_body_mult": rules.SHADOW_BODY_MULT,
            "shadow_range_ratio": rules.SHADOW_RANGE_RATIO,
            "body_close_ratio": rules.BODY_CLOSE_RATIO,
            "body_doji_range_ratio": rules.BODY_DOJI_RANGE_RATIO,
        }
    if rule_id == rules.RULE_MACD_TRIPLE_CROSS:
        minimum = rules.MACD_SLOW + 10
        return minimum, rules.MACD_DAILY_HISTORY, rules.scan_macd_triple_cross, {
            "macd": [rules.MACD_FAST, rules.MACD_SLOW, rules.MACD_SIGNAL],
            "align_mode": mode,
            "daily_history": rules.MACD_DAILY_HISTORY,
            "resample": "daily_to_weekly_iso_and_monthly",
        }
    if rule_id == rules.RULE_HAMMER_LIFT_BOTTOM:
        minimum = rules.HAMMER_LOOKBACK
        return minimum, minimum, rules.scan_hammer_lift_bottom, {
            "lookback": rules.HAMMER_LOOKBACK,
            "shadow_body_mult": rules.HAMMER_SHADOW_BODY_MULT,
            "upper_body_max": rules.HAMMER_UPPER_BODY_MAX,
            "upper_range_ratio": rules.HAMMER_UPPER_RANGE_RATIO,
            "lower_range_ratio": rules.HAMMER_LOWER_RANGE_RATIO,
        }
    raise HTTPException(400, f"未知筛选规则: {rule_id}")


def _hit_fields(hit):
    result = asdict(hit)
    for key, value in result.items():
        if isinstance(value, float):
            digits = 2 if key.endswith("_volume") else 6 if key.endswith(("_dif", "_dea")) else 4
            result[key] = round(value, digits)
    return result


def run_screener(rule_id: str, *, signal_lookback: int = rules.SIGNAL_LOOKBACK_DEFAULT,
                 exchange: str | None = None, require_mild: bool = True,
                 limit: int | None = None, align_mode: str | None = None):
    started = time.perf_counter()
    minimum, history, scan, params = _rule(rule_id, align_mode or rules.ALIGN_MODE_DEFAULT, require_mild)
    items = []
    scanned = 0
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        days = list(reversed(coverage.trading_days(conn, limit=history + signal_lookback + 10)))
        if not days:
            raise HTTPException(400, "请先采集已就绪的交易日历")
        as_of = str(days[-1])
        dates = set(map(str, days[-signal_lookback:]))
        universe, unclassified = _universe(conn, days[-1], exchange, limit)
        required = max(minimum, history) + signal_lookback - 1
        date_order = {str(day): i for i, day in enumerate(days)}
        current = 0
        for code, series in _series(conn, list(universe), days):
            if series[-1]["date"] != as_of:
                continue
            current += 1
            # 只使用连续交易日的尾段，不把缺失日两侧的行情视为相邻 K 线。
            start = 0
            for index in range(len(series) - 2, -1, -1):
                if date_order[series[index]["date"]] != len(days) - len(series) + index:
                    start = index + 1
                    break
            series = series[start:]
            if len(series) < required:
                continue
            scanned += 1
            if rule_id == rules.RULE_MACD_TRIPLE_CROSS:
                hits = scan(series, align_mode=params["align_mode"], signal_dates=dates)
            else:
                hits = scan(series)
            hit = rules.latest_hit_in_lookback(hits, dates)
            if hit and rule_id == rules.RULE_VOLUME_BOTTOM_PRICE and require_mild:
                hit = rules.latest_hit_in_lookback([h for h in hits if h.mild], dates) or hit
            if hit:
                items.append({**universe[code], **_hit_fields(hit), "latest_period": as_of,
                              "latest_close": float(series[-1]["close"])})
    items.sort(key=lambda x: (x["buy_date"], x["code"]), reverse=True)
    return {
        "rule_id": rule_id,
        "as_of": as_of,
        "eligible": len(universe),
        "skipped": len(universe) - scanned,
        "missing_today": len(universe) - current,
        "short_history": current - scanned,
        "required_days": required,
        "unclassified": unclassified,
        "params": {**params, "signal_lookback": signal_lookback, "exchange": exchange or "",
                   "limit": limit, "history_days": len(days), "start_day": str(days[0])},
        "scanned": scanned,
        "matched": len(items),
        "elapsed_ms": int((time.perf_counter() - started) * 1000),
        "items": items,
    }
