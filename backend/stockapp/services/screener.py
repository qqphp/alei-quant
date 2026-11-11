# -*- coding: utf-8 -*-
"""股票筛选：按规则扫描本地日线库。"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Literal

from fastapi import HTTPException

from .. import db
from .. import screener_rules as rules

BATCH_CODES = 400
# 拉取日线根数余量
HISTORY_BUFFER = 10


def _trading_days(limit: int) -> list[str]:
    rows = db.rows(
        "SELECT DISTINCT day FROM daily_bar_index ORDER BY day DESC LIMIT %s",
        (limit,),
    )
    days = [str(r["day"])[:10] for r in rows]
    days.reverse()
    return days


def _stock_universe(exchange: str | None = None) -> list[dict[str, str]]:
    rows = db.rows(
        """
        WITH instruments AS (
          SELECT DISTINCT ON (r.code) r.code, r.payload
          FROM source_records r
          JOIN data_batches b ON b.id = r.batch_id
          WHERE r.dataset = 'instruments' AND b.status = 'published'
          ORDER BY r.code, r.batch_id DESC
        )
        SELECT code, COALESCE(payload->>'code_name', '') AS name
        FROM instruments
        WHERE payload->>'type' = '1'
        ORDER BY code
        """
    )
    if exchange in {"sh", "sz"}:
        prefix = exchange + "."
        rows = [r for r in rows if str(r["code"]).startswith(prefix)]
    return [{"code": r["code"], "name": r["name"] or ""} for r in rows]


def _fetch_bars_for_codes(codes: list[str], start_day: str) -> dict[str, list[dict[str, Any]]]:
    """从 daily_bar_index JOIN source_records 批量取 OHLC + volume（两规则共用）。"""
    if not codes:
        return {}
    rows = db.rows(
        """
        SELECT i.code, i.day::text AS day,
               r.payload->>'open' AS open,
               r.payload->>'high' AS high,
               r.payload->>'low' AS low,
               r.payload->>'close' AS close,
               r.payload->>'volume' AS volume
        FROM daily_bar_index i
        JOIN source_records r ON r.id = i.source_id
        WHERE i.day >= %s::date
          AND i.code = ANY(%s)
        ORDER BY i.code, i.day
        """,
        (start_day, codes),
    )
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["code"]].append(
            {
                "date": str(row["day"])[:10],
                "open": row["open"],
                "high": row["high"],
                "low": row["low"],
                "close": row["close"],
                "volume": row["volume"],
            }
        )
    return grouped


def _latest_quotes_map(codes: list[str]) -> dict[str, dict[str, Any]]:
    if not codes:
        return {}
    rows = db.rows(
        """
        SELECT code, period::text AS period, payload
        FROM latest_quotes
        WHERE code = ANY(%s)
        """,
        (codes,),
    )
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        payload = row["payload"] or {}
        close = payload.get("close")
        try:
            close_f = float(close) if close not in (None, "") else None
        except (TypeError, ValueError):
            close_f = None
        out[row["code"]] = {
            "period": str(row["period"])[:10],
            "close": close_f,
        }
    return out


def run_volume_bottom_price(
    *,
    signal_lookback: int = rules.SIGNAL_LOOKBACK_DEFAULT,
    exchange: str | None = None,
    require_mild: bool = True,
    limit: int | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    need_days = (
        rules.DOWN_BARS
        + rules.AVG_LOOKBACK
        + rules.CONFIRM_WINDOW
        + max(signal_lookback, 1)
        + HISTORY_BUFFER
    )
    days = _trading_days(need_days)
    if len(days) < rules.AVG_LOOKBACK + rules.DOWN_BARS + 1:
        raise HTTPException(400, "本地日线交易日不足，无法按规则扫描")

    as_of = days[-1]
    signal_dates = set(days[-signal_lookback:])
    start_day = days[0]

    universe = _stock_universe(exchange)
    if limit is not None and limit > 0:
        universe = universe[:limit]

    names = {u["code"]: u["name"] for u in universe}
    codes = [u["code"] for u in universe]
    items: list[dict[str, Any]] = []
    scanned = 0

    for i in range(0, len(codes), BATCH_CODES):
        batch = codes[i : i + BATCH_CODES]
        bars_map = _fetch_bars_for_codes(batch, start_day)
        quotes = _latest_quotes_map(batch)
        for code in batch:
            series = bars_map.get(code) or []
            if len(series) < rules.AVG_LOOKBACK + rules.DOWN_BARS + 1:
                continue
            scanned += 1
            hits = rules.scan_volume_bottom_price(series, require_mild=False)
            if require_mild:
                mild_hits = [h for h in hits if h.mild]
                hit = rules.latest_hit_in_lookback(mild_hits, signal_dates)
                if hit is None:
                    hit = rules.latest_hit_in_lookback(hits, signal_dates)
            else:
                hit = rules.latest_hit_in_lookback(hits, signal_dates)
            if hit is None:
                continue
            quote = quotes.get(code) or {}
            items.append(
                {
                    "code": code,
                    "name": names.get(code) or "",
                    "dry_date": hit.dry_date,
                    "buy_date": hit.buy_date,
                    "dry_volume": round(hit.dry_volume, 2),
                    "avg_volume": round(hit.avg_volume, 2),
                    "buy_volume": round(hit.buy_volume, 2),
                    "dry_close": round(hit.dry_close, 4),
                    "buy_close": round(hit.buy_close, 4),
                    "window_high": round(hit.window_high, 4),
                    "drawdown_from_high": round(hit.drawdown_from_high, 4),
                    "mild": hit.mild,
                    "latest_close": quote.get("close"),
                    "latest_period": quote.get("period"),
                }
            )

    items.sort(key=lambda x: (x["buy_date"], x["code"]), reverse=True)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "rule_id": rules.RULE_VOLUME_BOTTOM_PRICE,
        "as_of": as_of,
        "params": {
            "down_bars": rules.DOWN_BARS,
            "avg_lookback": rules.AVG_LOOKBACK,
            "confirm_window": rules.CONFIRM_WINDOW,
            "volume_floor_ratio": rules.VOLUME_FLOOR_RATIO,
            "volume_confirm_min": rules.VOLUME_CONFIRM_MIN,
            "volume_mild_max": rules.VOLUME_MILD_MAX,
            "drawdown_max_ratio": rules.DRAWDOWN_MAX_RATIO,
            "signal_lookback": signal_lookback,
            "require_mild_preferred": True,
            "exchange": exchange or "",
            "limit": limit,
            "history_days": len(days),
            "start_day": start_day,
        },
        "scanned": scanned,
        "matched": len(items),
        "elapsed_ms": elapsed_ms,
        "items": items,
    }


def run_rubbing_wash(
    *,
    signal_lookback: int = rules.SIGNAL_LOOKBACK_DEFAULT,
    exchange: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    need_days = (
        rules.UP_LOOKBACK
        + 2
        + rules.CONFIRM_WINDOW
        + max(signal_lookback, 1)
        + HISTORY_BUFFER
    )
    days = _trading_days(need_days)
    if len(days) < rules.UP_LOOKBACK + 3:
        raise HTTPException(400, "本地日线交易日不足，无法按揉搓线规则扫描")

    as_of = days[-1]
    signal_dates = set(days[-signal_lookback:])
    start_day = days[0]

    universe = _stock_universe(exchange)
    if limit is not None and limit > 0:
        universe = universe[:limit]

    names = {u["code"]: u["name"] for u in universe}
    codes = [u["code"] for u in universe]
    items: list[dict[str, Any]] = []
    scanned = 0

    for i in range(0, len(codes), BATCH_CODES):
        batch = codes[i : i + BATCH_CODES]
        bars_map = _fetch_bars_for_codes(batch, start_day)
        quotes = _latest_quotes_map(batch)
        for code in batch:
            series = bars_map.get(code) or []
            if len(series) < rules.UP_LOOKBACK + 3:
                continue
            scanned += 1
            hits = rules.scan_rubbing_wash(series)
            hit = rules.latest_hit_in_lookback(hits, signal_dates)
            if hit is None:
                continue
            quote = quotes.get(code) or {}
            items.append(
                {
                    "code": code,
                    "name": names.get(code) or "",
                    "upper_date": hit.upper_date,
                    "lower_date": hit.lower_date,
                    "buy_date": hit.buy_date,
                    "upper_high": round(hit.upper_high, 4),
                    "break_high": round(hit.break_high, 4),
                    "body1": round(hit.body1, 4),
                    "body2": round(hit.body2, 4),
                    "upper_shadow": round(hit.upper_shadow, 4),
                    "lower_shadow": round(hit.lower_shadow, 4),
                    "uptrend_gain": round(hit.uptrend_gain, 4),
                    "buy_close": round(hit.buy_close, 4),
                    "latest_close": quote.get("close"),
                    "latest_period": quote.get("period"),
                }
            )

    items.sort(key=lambda x: (x["buy_date"], x["code"]), reverse=True)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "rule_id": rules.RULE_RUBBING_WASH,
        "as_of": as_of,
        "params": {
            "up_lookback": rules.UP_LOOKBACK,
            "up_gain_min": rules.UP_GAIN_MIN,
            "confirm_window": rules.CONFIRM_WINDOW,
            "shadow_body_mult": rules.SHADOW_BODY_MULT,
            "shadow_range_ratio": rules.SHADOW_RANGE_RATIO,
            "body_close_ratio": rules.BODY_CLOSE_RATIO,
            "body_doji_range_ratio": rules.BODY_DOJI_RANGE_RATIO,
            "signal_lookback": signal_lookback,
            "exchange": exchange or "",
            "limit": limit,
            "history_days": len(days),
            "start_day": start_day,
        },
        "scanned": scanned,
        "matched": len(items),
        "elapsed_ms": elapsed_ms,
        "items": items,
    }


def run_macd_triple_cross(
    *,
    signal_lookback: int = rules.SIGNAL_LOOKBACK_DEFAULT,
    exchange: str | None = None,
    limit: int | None = None,
    align_mode: str | None = None,
) -> dict[str, Any]:
    """全市场扫描日/周/月 MACD 共振金叉；周月由日线重采样合成。"""
    t0 = time.perf_counter()
    mode = (align_mode or rules.ALIGN_MODE_DEFAULT).lower()
    if mode not in {"strict", "soft"}:
        mode = rules.ALIGN_MODE_DEFAULT

    need_days = rules.MACD_DAILY_HISTORY + max(signal_lookback, 1) + HISTORY_BUFFER
    days = _trading_days(need_days)
    if len(days) < rules.MACD_SLOW + 10:
        raise HTTPException(400, "本地日线交易日不足，无法按多周期 MACD 共振规则扫描")

    as_of = days[-1]
    signal_dates = set(days[-signal_lookback:])
    start_day = days[0]

    universe = _stock_universe(exchange)
    if limit is not None and limit > 0:
        universe = universe[:limit]

    names = {u["code"]: u["name"] for u in universe}
    codes = [u["code"] for u in universe]
    items: list[dict[str, Any]] = []
    scanned = 0

    for i in range(0, len(codes), BATCH_CODES):
        batch = codes[i : i + BATCH_CODES]
        bars_map = _fetch_bars_for_codes(batch, start_day)
        quotes = _latest_quotes_map(batch)
        for code in batch:
            series = bars_map.get(code) or []
            if len(series) < rules.MACD_SLOW + 10:
                continue
            scanned += 1
            hits = rules.scan_macd_triple_cross(series, align_mode=mode)
            hit = rules.latest_hit_in_lookback(hits, signal_dates)
            if hit is None:
                continue
            quote = quotes.get(code) or {}
            items.append(
                {
                    "code": code,
                    "name": names.get(code) or "",
                    "buy_date": hit.buy_date,
                    "daily_cross_date": hit.daily_cross_date,
                    "weekly_cross_date": hit.weekly_cross_date,
                    "monthly_cross_date": hit.monthly_cross_date,
                    "daily_dif": round(hit.daily_dif, 6),
                    "daily_dea": round(hit.daily_dea, 6),
                    "weekly_dif": round(hit.weekly_dif, 6),
                    "weekly_dea": round(hit.weekly_dea, 6),
                    "monthly_dif": round(hit.monthly_dif, 6),
                    "monthly_dea": round(hit.monthly_dea, 6),
                    "buy_close": round(hit.buy_close, 4),
                    "align_mode": hit.align_mode,
                    "latest_close": quote.get("close"),
                    "latest_period": quote.get("period"),
                }
            )

    items.sort(key=lambda x: (x["buy_date"], x["code"]), reverse=True)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "rule_id": rules.RULE_MACD_TRIPLE_CROSS,
        "as_of": as_of,
        "params": {
            "macd": [rules.MACD_FAST, rules.MACD_SLOW, rules.MACD_SIGNAL],
            "align_mode": mode,
            "daily_history": rules.MACD_DAILY_HISTORY,
            "resample": "daily_to_weekly_iso_and_monthly",
            "signal_lookback": signal_lookback,
            "exchange": exchange or "",
            "limit": limit,
            "history_days": len(days),
            "start_day": start_day,
        },
        "scanned": scanned,
        "matched": len(items),
        "elapsed_ms": elapsed_ms,
        "items": items,
    }


def run_screener(
    rule_id: str,
    *,
    signal_lookback: int = rules.SIGNAL_LOOKBACK_DEFAULT,
    exchange: str | None = None,
    require_mild: bool = True,
    limit: int | None = None,
    align_mode: str | None = None,
) -> dict[str, Any]:
    if rule_id not in rules.known_rule_ids():
        raise HTTPException(
            400,
            f"未知筛选规则: {rule_id}，当前支持: {', '.join(sorted(rules.known_rule_ids()))}",
        )
    if rule_id == rules.RULE_VOLUME_BOTTOM_PRICE:
        return run_volume_bottom_price(
            signal_lookback=signal_lookback,
            exchange=exchange,
            require_mild=require_mild,
            limit=limit,
        )
    if rule_id == rules.RULE_RUBBING_WASH:
        return run_rubbing_wash(
            signal_lookback=signal_lookback,
            exchange=exchange,
            limit=limit,
        )
    if rule_id == rules.RULE_MACD_TRIPLE_CROSS:
        return run_macd_triple_cross(
            signal_lookback=signal_lookback,
            exchange=exchange,
            limit=limit,
            align_mode=align_mode,
        )
    raise HTTPException(400, f"规则尚未实现: {rule_id}")
