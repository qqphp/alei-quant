# -*- coding: utf-8 -*-
"""选股规则纯函数扫描（给定单股日线序列 → 命中列表）。

=======================================================================
量见地价抄底法 — 可复现形式化定义（默认参数见下方常量）
=======================================================================
用户原意：个股连续 3 个月以上下跌后，单日成交量跌到前期均量的 20% 以下（地量）；
后续 3 个交易日内成交量温和放大到地量的 2 倍以上 → 左侧买点。

计算定义：
1. 下跌 3 个月+：在地量日 D 上，向前 DOWN_BARS=63 个交易日（约 3 个月）。要求
   close[D] < close[D-DOWN_BARS]，且 close[D] / max(close[D-DOWN_BARS : D]) <= 0.85
   （相对窗口高点回撤至少 15%，且相对 3 个月前收盘下跌）。
2. 前期均量：地量日之前（不含 D）AVG_LOOKBACK=20 日成交量均值 avg_vol。
3. 地量：volume[D] > 0 且 volume[D] <= avg_vol * 0.20。
4. 确认窗口：交易日 D+1..D+3 中存在 K，使 volume[K] >= volume[D] * 2.0；
   默认启用温和上限 volume[K] <= avg_vol * 1.5（避免天量暴冲）。
5. 扫描结果由调用方按「确认买点日 K 落在最近 SIGNAL_LOOKBACK 个交易日」过滤。

=======================================================================
揉搓线洗盘识别法 — 可复现形式化定义
=======================================================================
用户原意：上升中途先收带长上影的冲高回落 K 线，次日立刻收带长下影的探底回升 K 线，
两根实体接近 → 主力洗盘；后续 3 个交易日内股价突破上影线高点 → 加仓点。

对日线 OHLC，索引 D1（上影日）、D2=D1+1（下影日）、买点日 K ∈ {D2+1..D2+3}。

定义：
  body  = abs(close - open)
  upper = high - max(open, close)
  lower = min(open, close) - low
  range = high - low（range<=0 跳过）

1. 上升中途（在 D1 判定）：
   - UP_LOOKBACK=20：close[D1] > close[D1-UP_LOOKBACK]
   - 且相对近窗低点有涨幅：close[D1] / min(close[D1-UP_LOOKBACK:D1]) >= UP_GAIN_MIN(1.08)
2. D1 长上影冲高回落：
   - upper >= max(body * SHADOW_BODY_MULT(1.5), range * SHADOW_RANGE_RATIO(0.40))
   - upper > lower
3. D2 长下影探底回升（必须是 D1 的下一根交易日）：
   - lower >= max(body * 1.5, range * 0.40)
   - lower > upper
4. 两根实体接近：
   - max(body1,body2) > 0 时 abs(body1-body2)/max(body1,body2) <= BODY_CLOSE_RATIO(0.50)；
   - 若两实体都极小（都 < 各自行程的 BODY_DOJI_RANGE_RATIO(0.15)），也视为接近
5. 加仓点：D2 之后 3 个交易日内存在 K 使 high[K] > high[D1]；取窗口内最早突破日。
6. 扫描输出：买点日 K 落在最近 signal_lookback 交易日内的最新命中。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

# ---- 量见地价默认参数 ----
DOWN_BARS = 63
AVG_LOOKBACK = 20
CONFIRM_WINDOW = 3
VOLUME_FLOOR_RATIO = 0.20
VOLUME_CONFIRM_MIN = 2.0
VOLUME_MILD_MAX = 1.5
DRAWDOWN_MAX_RATIO = 0.85  # close[D] / window_high <= 此值 ⇒ 回撤 >= 15%
SIGNAL_LOOKBACK_DEFAULT = 5

# ---- 揉搓线默认参数 ----
UP_LOOKBACK = 20
UP_GAIN_MIN = 1.08
SHADOW_BODY_MULT = 1.5
SHADOW_RANGE_RATIO = 0.40
BODY_CLOSE_RATIO = 0.50
BODY_DOJI_RANGE_RATIO = 0.15

RULE_VOLUME_BOTTOM_PRICE = "volume_bottom_price"
RULE_RUBBING_WASH = "rubbing_wash"
RULE_MACD_TRIPLE_CROSS = "macd_triple_cross"

# ---- 多周期 MACD 共振默认参数 ----
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
MACD_DAILY_HISTORY = 320  # 约覆盖月线 MACD 预热（由日线合成周/月）
ALIGN_MODE_DEFAULT = "strict"  # 试跑若 matched=0 再改为 soft


@dataclass(frozen=True)
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass(frozen=True)
class VolumeBottomHit:
    dry_date: str
    buy_date: str
    dry_volume: float
    avg_volume: float
    buy_volume: float
    dry_close: float
    buy_close: float
    window_high: float
    drawdown_from_high: float  # 1 - close[D]/window_high，相对窗口高点回撤
    mild: bool  # 买点量是否满足温和上限


@dataclass(frozen=True)
class RubbingWashHit:
    upper_date: str  # D1
    lower_date: str  # D2
    buy_date: str  # K
    upper_high: float
    break_high: float
    body1: float
    body2: float
    upper_shadow: float
    lower_shadow: float
    uptrend_gain: float
    buy_close: float


@dataclass(frozen=True)
class MacdTripleHit:
    buy_date: str  # 日线金叉日 D
    daily_cross_date: str
    weekly_cross_date: str
    monthly_cross_date: str
    daily_dif: float
    daily_dea: float
    weekly_dif: float
    weekly_dea: float
    monthly_dif: float
    monthly_dea: float
    buy_close: float
    align_mode: str


def _as_bars(bars: Sequence[dict[str, Any] | Bar]) -> list[Bar]:
    out: list[Bar] = []
    for row in bars:
        if isinstance(row, Bar):
            out.append(row)
            continue
        date = str(row.get("date") or row.get("day") or "")
        try:
            close = float(row["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if not date or close <= 0:
            continue
        try:
            open_ = float(row["open"]) if row.get("open") not in (None, "") else close
            high = float(row["high"]) if row.get("high") not in (None, "") else close
            low = float(row["low"]) if row.get("low") not in (None, "") else close
        except (TypeError, ValueError):
            open_ = high = low = close
        try:
            volume = float(row["volume"]) if row.get("volume") not in (None, "") else 0.0
        except (TypeError, ValueError):
            volume = 0.0
        if volume < 0:
            continue
        # 纠正异常 OHLC
        high = max(high, open_, close, low)
        low = min(low, open_, close, high)
        out.append(
            Bar(
                date=date[:10],
                open=open_,
                high=high,
                low=low,
                close=close,
                volume=volume,
            )
        )
    out.sort(key=lambda b: b.date)
    return out


def _candle_parts(bar: Bar) -> tuple[float, float, float, float]:
    body = abs(bar.close - bar.open)
    upper = bar.high - max(bar.open, bar.close)
    lower = min(bar.open, bar.close) - bar.low
    rng = bar.high - bar.low
    return body, upper, lower, rng


def scan_volume_bottom_price(
    bars: Sequence[dict[str, Any] | Bar],
    *,
    down_bars: int = DOWN_BARS,
    avg_lookback: int = AVG_LOOKBACK,
    confirm_window: int = CONFIRM_WINDOW,
    volume_floor_ratio: float = VOLUME_FLOOR_RATIO,
    volume_confirm_min: float = VOLUME_CONFIRM_MIN,
    volume_mild_max: float = VOLUME_MILD_MAX,
    require_mild: bool = True,
) -> list[VolumeBottomHit]:
    """对单股日线序列扫描全部「地量 + 确认放量」命中（不按信号回看过滤）。"""
    series = _as_bars(bars)
    n = len(series)
    min_len = avg_lookback + down_bars + 1
    if n < min_len:
        return []

    hits: list[VolumeBottomHit] = []
    for d in range(avg_lookback, n):
        window_start = d - down_bars
        if window_start < 0:
            continue
        dry = series[d]
        if dry.volume <= 0:
            continue

        window = series[window_start : d + 1]
        closes = [b.close for b in window]
        window_high = max(closes)
        if window_high <= 0:
            continue
        if dry.close >= series[window_start].close:
            continue
        if dry.close / window_high > DRAWDOWN_MAX_RATIO:
            continue

        prior = series[d - avg_lookback : d]
        if any(b.volume < 0 for b in prior):
            continue
        avg_vol = sum(b.volume for b in prior) / avg_lookback
        if avg_vol <= 0:
            continue
        if dry.volume > avg_vol * volume_floor_ratio:
            continue

        confirm_end = min(d + confirm_window, n - 1)
        for k in range(d + 1, confirm_end + 1):
            buy = series[k]
            if buy.volume <= 0:
                continue
            if buy.volume < dry.volume * volume_confirm_min:
                continue
            mild = buy.volume <= avg_vol * volume_mild_max
            if require_mild and not mild:
                continue
            hits.append(
                VolumeBottomHit(
                    dry_date=dry.date,
                    buy_date=buy.date,
                    dry_volume=dry.volume,
                    avg_volume=avg_vol,
                    buy_volume=buy.volume,
                    dry_close=dry.close,
                    buy_close=buy.close,
                    window_high=window_high,
                    drawdown_from_high=1.0 - dry.close / window_high,
                    mild=mild,
                )
            )
    return hits


def scan_rubbing_wash(
    bars: Sequence[dict[str, Any] | Bar],
    *,
    up_lookback: int = UP_LOOKBACK,
    up_gain_min: float = UP_GAIN_MIN,
    confirm_window: int = CONFIRM_WINDOW,
    shadow_body_mult: float = SHADOW_BODY_MULT,
    shadow_range_ratio: float = SHADOW_RANGE_RATIO,
    body_close_ratio: float = BODY_CLOSE_RATIO,
    body_doji_range_ratio: float = BODY_DOJI_RANGE_RATIO,
) -> list[RubbingWashHit]:
    """对单股日线扫描全部「揉搓线洗盘 + 突破加仓」命中（不按信号回看过滤）。"""
    series = _as_bars(bars)
    n = len(series)
    # 至少：上升回看 + D1 + D2 + 1 根确认日
    if n < up_lookback + 3:
        return []

    hits: list[RubbingWashHit] = []
    # D1 最晚需留出 D2 与至少 0 根确认；无确认则无法成命中，故到 n-2 即可再向后看
    for d1 in range(up_lookback, n - 1):
        d2 = d1 + 1
        bar1 = series[d1]
        bar2 = series[d2]

        # 1) 上升中途
        if bar1.close <= series[d1 - up_lookback].close:
            continue
        prior_closes = [b.close for b in series[d1 - up_lookback : d1]]
        if not prior_closes:
            continue
        window_low = min(prior_closes)
        if window_low <= 0:
            continue
        uptrend_gain = bar1.close / window_low
        if uptrend_gain < up_gain_min:
            continue

        body1, upper1, lower1, range1 = _candle_parts(bar1)
        if range1 <= 0:
            continue
        # 2) D1 长上影
        if upper1 < max(body1 * shadow_body_mult, range1 * shadow_range_ratio):
            continue
        if upper1 <= lower1:
            continue

        body2, upper2, lower2, range2 = _candle_parts(bar2)
        if range2 <= 0:
            continue
        # 3) D2 长下影
        if lower2 < max(body2 * shadow_body_mult, range2 * shadow_range_ratio):
            continue
        if lower2 <= upper2:
            continue

        # 4) 实体接近（含双十字星例外）
        max_body = max(body1, body2)
        doji_pair = body1 < range1 * body_doji_range_ratio and body2 < range2 * body_doji_range_ratio
        if max_body > 0:
            bodies_close = abs(body1 - body2) / max_body <= body_close_ratio or doji_pair
        else:
            bodies_close = True
        if not bodies_close:
            continue

        # 5) 突破 D1 最高价
        upper_high = bar1.high
        confirm_end = min(d2 + confirm_window, n - 1)
        for k in range(d2 + 1, confirm_end + 1):
            buy = series[k]
            if buy.high > upper_high:
                hits.append(
                    RubbingWashHit(
                        upper_date=bar1.date,
                        lower_date=bar2.date,
                        buy_date=buy.date,
                        upper_high=upper_high,
                        break_high=buy.high,
                        body1=body1,
                        body2=body2,
                        upper_shadow=upper1,
                        lower_shadow=lower2,
                        uptrend_gain=uptrend_gain,
                        buy_close=buy.close,
                    )
                )
                break
    return hits


def latest_hit_in_lookback[T](
    hits: Iterable[T],
    signal_dates: set[str],
) -> T | None:
    """在信号日集合内取买点日最新的一次命中（按 buy_date；并列时按 dry_date/upper_date）。"""
    chosen: T | None = None
    chosen_buy = ""
    chosen_tie = ""
    for hit in hits:
        buy_date = getattr(hit, "buy_date", None)
        if not buy_date or buy_date not in signal_dates:
            continue
        tie = (
            getattr(hit, "dry_date", None)
            or getattr(hit, "upper_date", None)
            or ""
        )
        if chosen is None or buy_date > chosen_buy or (
            buy_date == chosen_buy and str(tie) > chosen_tie
        ):
            chosen = hit
            chosen_buy = buy_date
            chosen_tie = str(tie)
    return chosen




# =======================================================================
# 多周期共振买入法 — 可复现形式化定义
# =======================================================================
# 用户原意：同时看日线、周线、月线；三周期 MACD 同时金叉时进场。
# 数据约束：全市场周/月官方库不足，必须用已入库日线 OHLC 重采样合成周/月。
#
# 1. 日线序列：足够长（建议 >= MACD_DAILY_HISTORY≈320 根）以覆盖月线 MACD 预热。
# 2. 周线合成：按 ISO 年-周聚合；open=该周首根开盘，high=max，low=min，
#    close=该周最后交易日收盘；周 bar 日期=该周最后交易日。
# 3. 月线合成：按年-月聚合；OHLC 同上；月 bar 日期=该月最后交易日。
# 4. MACD(12,26,9)：与 market.py 相同递推——
#      ema12 = close if None else ema12*11/13 + close*2/13
#      ema26 = close if None else ema26*25/27 + close*2/27
#      dif = ema12 - ema26
#      dea = dif if None else dea*8/10 + dif*2/10
#      macd = 2*(dif-dea)
#    金叉：dif[i-1] <= dea[i-1] and dif[i] > dea[i]
# 5. 三周期共振买点日 D（日线金叉日）：
#    - 日线在 D 出现金叉；
#    - 覆盖 D 的那根周线在该周 bar 上出现金叉（strict）；
#    - 覆盖 D 的那根月线在该月 bar 上出现金叉（strict）。
#    soft：允许周线金叉在 D 之前最多 1 根周 bar，且当周仍 DIF>DEA；
#          月线金叉在 D 之前最多 1 根月 bar，且当月仍 DIF>DEA。
# 6. 扫描只保留 D 落在最近 signal_lookback 个交易日内的最新命中。
# =======================================================================


def compute_macd_series(
    closes: Sequence[float],
    *,
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
) -> list[tuple[float, float, float]]:
    """与 market.py 相同的 MACD 递推，返回 [(dif, dea, macd), ...]。"""
    ema_fast = None
    ema_slow = None
    dea = None
    # market.py 固定 12/26/9；fast/slow 仅用于文档对称，实际系数与官方一致
    _ = (fast, slow)
    out: list[tuple[float, float, float]] = []
    for close in closes:
        c = float(close)
        ema_fast = c if ema_fast is None else ema_fast * 11 / 13 + c * 2 / 13
        ema_slow = c if ema_slow is None else ema_slow * 25 / 27 + c * 2 / 27
        dif = ema_fast - ema_slow
        dea = dif if dea is None else dea * 8 / 10 + dif * 2 / 10
        out.append((dif, dea, 2 * (dif - dea)))
    return out


def macd_golden_cross_indices(macd_rows: Sequence[tuple[float, float, float]]) -> list[int]:
    """返回发生金叉的 bar 下标列表。"""
    crosses: list[int] = []
    for i in range(1, len(macd_rows)):
        prev_dif, prev_dea, _ = macd_rows[i - 1]
        dif, dea, _ = macd_rows[i]
        if prev_dif <= prev_dea and dif > dea:
            crosses.append(i)
    return crosses


def _iso_week_key(date_str: str) -> tuple[int, int]:
    from datetime import date

    d = date.fromisoformat(date_str[:10])
    iso = d.isocalendar()
    return int(iso[0]), int(iso[1])


def _month_key(date_str: str) -> str:
    return date_str[:7]


def resample_ohlc(bars: Sequence[Bar], key_fn) -> list[Bar]:
    """按 key 聚合 OHLC：open=首开，high=max，low=min，close=末收；日期=组内末日。"""
    if not bars:
        return []
    groups: list[list[Bar]] = []
    current_key = None
    bucket: list[Bar] = []
    for bar in bars:
        k = key_fn(bar.date)
        if current_key is None:
            current_key = k
            bucket = [bar]
            continue
        if k == current_key:
            bucket.append(bar)
        else:
            groups.append(bucket)
            current_key = k
            bucket = [bar]
    if bucket:
        groups.append(bucket)

    out: list[Bar] = []
    for bucket in groups:
        first, last = bucket[0], bucket[-1]
        out.append(
            Bar(
                date=last.date,
                open=first.open,
                high=max(b.high for b in bucket),
                low=min(b.low for b in bucket),
                close=last.close,
                volume=sum(b.volume for b in bucket),
            )
        )
    return out


def resample_weekly(bars: Sequence[Bar]) -> list[Bar]:
    return resample_ohlc(bars, _iso_week_key)


def resample_monthly(bars: Sequence[Bar]) -> list[Bar]:
    return resample_ohlc(bars, _month_key)


def _period_index_map(period_bars: Sequence[Bar], key_fn) -> dict:
    """period key -> 在 period_bars 中的下标。"""
    return {key_fn(b.date): i for i, b in enumerate(period_bars)}


def _cross_ok(
    period_idx: int,
    cross_indices: set[int],
    macd_rows: Sequence[tuple[float, float, float]],
    *,
    align_mode: str,
) -> tuple[bool, int]:
    """判断覆盖 D 的周期 bar 是否满足金叉对齐；返回 (ok, 实际金叉 bar 下标)。"""
    if period_idx < 0 or period_idx >= len(macd_rows):
        return False, -1
    if period_idx in cross_indices:
        return True, period_idx
    if align_mode != "soft":
        return False, -1
    # soft：允许前一根周期 bar 金叉，且当前周期仍 DIF > DEA
    prev = period_idx - 1
    if prev < 0 or prev not in cross_indices:
        return False, -1
    dif, dea, _ = macd_rows[period_idx]
    if dif > dea:
        return True, prev
    return False, -1


def scan_macd_triple_cross(
    bars: Sequence[dict[str, Any] | Bar],
    *,
    align_mode: str = ALIGN_MODE_DEFAULT,
) -> list[MacdTripleHit]:
    """对单股日线扫描「日/周/月 MACD 共振金叉」命中（不按信号回看过滤）。

    周线、月线均由日线 OHLC 重采样合成，不依赖官方 bars:w / bars:m。
    """
    mode = (align_mode or "strict").lower()
    if mode not in {"strict", "soft"}:
        mode = "strict"

    series = _as_bars(bars)
    # 日线至少需要慢线预热 + 若干周/月
    if len(series) < MACD_SLOW + 5:
        return []

    daily_macd = compute_macd_series([b.close for b in series])
    daily_crosses = macd_golden_cross_indices(daily_macd)
    if not daily_crosses:
        return []

    weekly = resample_weekly(series)
    monthly = resample_monthly(series)
    if len(weekly) < 3 or len(monthly) < 3:
        return []

    weekly_macd = compute_macd_series([b.close for b in weekly])
    monthly_macd = compute_macd_series([b.close for b in monthly])
    weekly_cross_set = set(macd_golden_cross_indices(weekly_macd))
    monthly_cross_set = set(macd_golden_cross_indices(monthly_macd))
    week_map = _period_index_map(weekly, _iso_week_key)
    month_map = _period_index_map(monthly, _month_key)

    hits: list[MacdTripleHit] = []
    for di in daily_crosses:
        d_bar = series[di]
        w_idx = week_map.get(_iso_week_key(d_bar.date))
        m_idx = month_map.get(_month_key(d_bar.date))
        if w_idx is None or m_idx is None:
            continue
        w_ok, w_cross_i = _cross_ok(w_idx, weekly_cross_set, weekly_macd, align_mode=mode)
        if not w_ok:
            continue
        m_ok, m_cross_i = _cross_ok(m_idx, monthly_cross_set, monthly_macd, align_mode=mode)
        if not m_ok:
            continue
        d_dif, d_dea, _ = daily_macd[di]
        # 输出各金叉 bar 上的 DIF/DEA（soft 时周/月可能取前一根金叉 bar）
        w_dif, w_dea, _ = weekly_macd[w_cross_i]
        m_dif, m_dea, _ = monthly_macd[m_cross_i]
        hits.append(
            MacdTripleHit(
                buy_date=d_bar.date,
                daily_cross_date=d_bar.date,
                weekly_cross_date=weekly[w_cross_i].date,
                monthly_cross_date=monthly[m_cross_i].date,
                daily_dif=d_dif,
                daily_dea=d_dea,
                weekly_dif=w_dif,
                weekly_dea=w_dea,
                monthly_dif=m_dif,
                monthly_dea=m_dea,
                buy_close=d_bar.close,
                align_mode=mode,
            )
        )
    return hits


def known_rule_ids() -> frozenset[str]:
    return frozenset({RULE_VOLUME_BOTTOM_PRICE, RULE_RUBBING_WASH, RULE_MACD_TRIPLE_CROSS})
