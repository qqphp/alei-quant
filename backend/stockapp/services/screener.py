"""按同一已发布快照扫描本地 A 股。规则计算只依赖单只证券的有序日线。"""
import time
from dataclasses import asdict
from itertools import groupby

from fastapi import HTTPException

from .. import db
from .. import screener_rules as rules


def _trading_days(conn, limit):
    # 按 (day, code) 主键逐日向前定位，避免为去重扫描数百万行。
    rows = conn.execute(
        """WITH RECURSIVE days(day, n) AS (
             SELECT max(day), 1 FROM daily_bar_index
             UNION ALL
             SELECT (SELECT max(day) FROM daily_bar_index WHERE day < days.day), n+1
             FROM days WHERE day IS NOT NULL AND n < %s
           ) SELECT day::text AS day FROM days WHERE day IS NOT NULL ORDER BY day""",
        (limit,),
    ).fetchall()
    return [row["day"] for row in rows]


def _universe(conn, exchange, limit):
    rows = conn.execute(
        """WITH instruments AS (
             SELECT DISTINCT ON (r.code) r.code, r.payload
             FROM source_records r JOIN data_batches b ON b.id=r.batch_id
             WHERE r.dataset='instruments' AND b.status='published'
             ORDER BY r.code,r.batch_id DESC
           )
           SELECT i.code, COALESCE(i.payload->>'code_name','') AS name,
                  q.period::text AS latest_period, q.close::float8 AS latest_close
           FROM instruments i LEFT JOIN latest_quotes q ON q.code=i.code
           WHERE i.payload->>'type'='1' AND i.code LIKE %s
           ORDER BY i.code LIMIT %s""",
        (exchange + ".%" if exchange else "%", limit),
    ).fetchall()
    return {row["code"]: row for row in rows}


def _series(conn, codes, start):
    # Stream one security at a time instead of materializing the market in Python.
    with conn.cursor(name="screener_bars") as cursor:
        cursor.execute(
            """SELECT i.code, i.day::text AS date,
                      r.payload->>'open' AS open, r.payload->>'high' AS high,
                      r.payload->>'low' AS low, r.payload->>'close' AS close,
                      r.payload->>'volume' AS volume
               FROM daily_bar_index i JOIN source_records r ON r.id=i.source_id
               WHERE i.day >= %s AND i.code=ANY(%s)
               ORDER BY i.code,i.day""",
            (start, codes),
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
        days = _trading_days(conn, history + signal_lookback + 10)
        if len(days) < minimum:
            raise HTTPException(400, "本地日线交易日不足，无法按规则扫描")
        dates = set(days[-signal_lookback:])
        universe = _universe(conn, exchange, limit)
        for code, series in _series(conn, list(universe), days[0]):
            if len(series) < minimum:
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
                items.append({**universe[code], **_hit_fields(hit)})
    items.sort(key=lambda x: (x["buy_date"], x["code"]), reverse=True)
    return {
        "rule_id": rule_id,
        "as_of": days[-1],
        "params": {**params, "signal_lookback": signal_lookback, "exchange": exchange or "",
                   "limit": limit, "history_days": len(days), "start_day": days[0]},
        "scanned": scanned,
        "matched": len(items),
        "elapsed_ms": int((time.perf_counter() - started) * 1000),
        "items": items,
    }
