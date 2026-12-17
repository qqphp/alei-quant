"""选股规则纯函数单测：手工 OHLC(V) 序列验证命中/不命中。"""
import unittest

from stockapp.screener_rules import (
    scan_volume_bottom_price,
    scan_rubbing_wash,
    latest_hit_in_lookback,
    DOWN_BARS,
    AVG_LOOKBACK,
    UP_LOOKBACK,
)


def _series(n, *, closes=None, volumes=None, opens=None, highs=None, lows=None, start="2025-01-02"):
    from datetime import date, timedelta

    day = date.fromisoformat(start)
    bars = []
    for i in range(n):
        close = float(closes[i] if closes is not None else 100.0)
        open_ = float(opens[i] if opens is not None else close)
        high = float(highs[i] if highs is not None else max(open_, close))
        low = float(lows[i] if lows is not None else min(open_, close))
        bars.append(
            {
                "date": (day + timedelta(days=i)).isoformat(),
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": float(volumes[i] if volumes is not None else 10000.0),
            }
        )
    return bars


class VolumeBottomPriceTests(unittest.TestCase):
    def _downtrend_closes(self, n, d):
        closes = [100.0] * n
        window_start = d - DOWN_BARS
        for i in range(window_start, d + 1):
            closes[i] = 100.0 - 20.0 * (i - window_start) / DOWN_BARS
        return closes

    def test_hit_mild_confirm(self):
        n = AVG_LOOKBACK + DOWN_BARS + 5
        d = n - 4
        closes = self._downtrend_closes(n, d)
        volumes = [10000.0] * n
        volumes[d] = 1500.0
        volumes[d + 1] = 2000.0
        volumes[d + 2] = 3500.0
        volumes[d + 3] = 2000.0

        bars = _series(n, closes=closes, volumes=volumes)
        hits = scan_volume_bottom_price(bars, require_mild=True)
        self.assertTrue(hits, "应命中温和放量买点")
        matching = [h for h in hits if h.dry_date == bars[d]["date"]]
        self.assertTrue(matching)
        hit = matching[-1]
        self.assertEqual(hit.buy_date, bars[d + 2]["date"])
        self.assertTrue(hit.mild)
        self.assertGreaterEqual(hit.drawdown_from_high, 0.15)

        chosen = latest_hit_in_lookback(hits, {bars[d + 2]["date"], bars[d + 3]["date"]})
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.buy_date, bars[d + 2]["date"])

    def test_no_hit_without_dry_volume(self):
        n = AVG_LOOKBACK + DOWN_BARS + 5
        d = n - 4
        closes = self._downtrend_closes(n, d)
        volumes = [10000.0] * n
        bars = _series(n, closes=closes, volumes=volumes)
        hits = scan_volume_bottom_price(bars)
        self.assertEqual(hits, [])

    def test_non_mild_only_when_allowed(self):
        n = AVG_LOOKBACK + DOWN_BARS + 5
        d = n - 4
        closes = self._downtrend_closes(n, d)
        volumes = [10000.0] * n
        volumes[d] = 1500.0
        volumes[d + 1] = 20000.0
        volumes[d + 2] = 1000.0
        volumes[d + 3] = 1000.0
        bars = _series(n, closes=closes, volumes=volumes)
        mild = scan_volume_bottom_price(bars, require_mild=True)
        self.assertEqual(mild, [])
        all_hits = scan_volume_bottom_price(bars, require_mild=False)
        self.assertTrue(all_hits)
        self.assertFalse(all_hits[-1].mild)


class RubbingWashTests(unittest.TestCase):
    def _build_uptrend_base(self, n, d1):
        """构造上升中途序列，并在 d1/d1+1 预留揉搓线位置。"""
        opens = [10.0] * n
        highs = [10.2] * n
        lows = [9.8] * n
        closes = [10.0] * n
        # 近窗低点放在 d1-UP_LOOKBACK，随后抬升，保证 close[d1] / min >= 1.08
        base_low = 10.0
        for i in range(d1 - UP_LOOKBACK, d1 + 1):
            # 从 10 线性涨到约 11.0
            progress = (i - (d1 - UP_LOOKBACK)) / UP_LOOKBACK
            px = base_low + 1.2 * progress  # 终点约 11.2
            opens[i] = px
            closes[i] = px
            highs[i] = px + 0.1
            lows[i] = px - 0.1
        return opens, highs, lows, closes

    def test_hit_with_breakout(self):
        n = UP_LOOKBACK + 6
        d1 = UP_LOOKBACK
        d2 = d1 + 1
        opens, highs, lows, closes = self._build_uptrend_base(n, d1)

        # D1 长上影冲高回落：open=close=11.0，high=12.0，low=10.9
        # body=0, upper=1.0, lower=0.1, range=1.1 → upper >= max(0, 0.44) 且 upper>lower
        opens[d1] = 11.0
        closes[d1] = 11.0
        highs[d1] = 12.0
        lows[d1] = 10.9

        # D2 长下影探底回升：open=close=11.0，high=11.1，low=10.0
        # body=0, upper=0.1, lower=1.0, range=1.1 → 对称
        opens[d2] = 11.0
        closes[d2] = 11.0
        highs[d2] = 11.1
        lows[d2] = 10.0

        # K = d2+1 突破 D1 high=12.0
        k = d2 + 1
        opens[k] = 11.5
        closes[k] = 12.2
        highs[k] = 12.3
        lows[k] = 11.4

        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_rubbing_wash(bars)
        self.assertTrue(hits, "应命中揉搓线加仓点")
        hit = hits[-1]
        self.assertEqual(hit.upper_date, bars[d1]["date"])
        self.assertEqual(hit.lower_date, bars[d2]["date"])
        self.assertEqual(hit.buy_date, bars[k]["date"])
        self.assertGreater(hit.break_high, hit.upper_high)
        self.assertGreaterEqual(hit.uptrend_gain, 1.08)

        chosen = latest_hit_in_lookback(hits, {bars[k]["date"]})
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.buy_date, bars[k]["date"])

    def test_no_hit_without_breakout(self):
        n = UP_LOOKBACK + 6
        d1 = UP_LOOKBACK
        d2 = d1 + 1
        opens, highs, lows, closes = self._build_uptrend_base(n, d1)

        opens[d1] = 11.0
        closes[d1] = 11.0
        highs[d1] = 12.0
        lows[d1] = 10.9

        opens[d2] = 11.0
        closes[d2] = 11.0
        highs[d2] = 11.1
        lows[d2] = 10.0

        # 后续三日均未突破 12.0
        for k in range(d2 + 1, d2 + 4):
            opens[k] = 11.0
            closes[k] = 11.2
            highs[k] = 11.5
            lows[k] = 10.9

        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_rubbing_wash(bars)
        self.assertEqual(hits, [])

    def test_no_hit_without_uptrend(self):
        n = UP_LOOKBACK + 6
        d1 = UP_LOOKBACK
        d2 = d1 + 1
        # 整体横盘/下跌，不满足上升中途
        opens = [11.0] * n
        highs = [11.2] * n
        lows = [10.8] * n
        closes = [11.0] * n
        for i in range(d1 - UP_LOOKBACK, d1 + 1):
            closes[i] = 11.0 - 0.02 * (i - (d1 - UP_LOOKBACK))
            opens[i] = closes[i]
            highs[i] = closes[i] + 0.05
            lows[i] = closes[i] - 0.05

        opens[d1] = closes[d1]
        highs[d1] = closes[d1] + 1.0
        lows[d1] = closes[d1] - 0.1

        opens[d2] = closes[d1]
        closes[d2] = closes[d1]
        highs[d2] = closes[d1] + 0.1
        lows[d2] = closes[d1] - 1.0

        k = d2 + 1
        highs[k] = closes[d1] + 1.5
        opens[k] = closes[d1]
        closes[k] = closes[d1] + 0.5
        lows[k] = closes[d1] - 0.1

        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_rubbing_wash(bars)
        self.assertEqual(hits, [])


from datetime import date, timedelta

from stockapp.screener_rules import (
    scan_macd_triple_cross,
    resample_weekly,
    resample_monthly,
    compute_macd_series,
    macd_golden_cross_indices,
    _as_bars,
)


def _weekday_dates(n, start=date(2022, 1, 3)):
    days = []
    d = start
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    return days


def _macd_resonance_bars(n=400, surge_days=5, surge_mult=3.0):
    """构造：长期下跌后末端急涨，使日/周/月 MACD 在同月同周对齐金叉。"""
    decline_end = n - surge_days - 5
    dates = _weekday_dates(n)
    closes = []
    for i in range(n):
        if i < decline_end:
            closes.append(120.0 - 70.0 * (i / max(decline_end, 1)))
        elif i < n - surge_days:
            closes.append(50.0)
        else:
            k = i - (n - surge_days)
            closes.append(50.0 * (1.0 + (surge_mult - 1.0) * (k + 1) / surge_days))
    bars = []
    for i, dt in enumerate(dates):
        c = closes[i]
        bars.append(
            {
                "date": dt,
                "open": c * 0.995,
                "high": c * 1.01,
                "low": c * 0.99,
                "close": c,
                "volume": 10000.0,
            }
        )
    return bars


class MacdTripleCrossTests(unittest.TestCase):
    def test_resample_weekly_monthly_ohlc(self):
        bars = _as_bars(
            [
                {"date": "2024-01-02", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 100},
                {"date": "2024-01-03", "open": 11, "high": 13, "low": 10, "close": 12, "volume": 200},
                {"date": "2024-01-08", "open": 12, "high": 14, "low": 11, "close": 13, "volume": 150},
            ]
        )
        weekly = resample_weekly(bars)
        self.assertEqual(len(weekly), 2)
        self.assertEqual(weekly[0].open, 10)
        self.assertEqual(weekly[0].high, 13)
        self.assertEqual(weekly[0].low, 9)
        self.assertEqual(weekly[0].close, 12)
        self.assertEqual(weekly[0].date, "2024-01-03")

        monthly = resample_monthly(bars)
        self.assertEqual(len(monthly), 1)
        self.assertEqual(monthly[0].open, 10)
        self.assertEqual(monthly[0].close, 13)
        self.assertEqual(monthly[0].date, "2024-01-08")

    def test_macd_golden_cross_detection(self):
        closes = [100 - i for i in range(40)] + [60 + i * 3 for i in range(20)]
        rows = compute_macd_series(closes)
        crosses = macd_golden_cross_indices(rows)
        self.assertTrue(crosses)
        i = crosses[-1]
        prev_dif, prev_dea, _ = rows[i - 1]
        dif, dea, _ = rows[i]
        self.assertLessEqual(prev_dif, prev_dea)
        self.assertGreater(dif, dea)

    def test_hit_when_daily_weekly_monthly_align(self):
        bars = _macd_resonance_bars()
        # 同一天在三个周期上向上穿越，信号不依赖后续收盘。
        for bar in bars:
            bar.update(open=50, high=50, low=50, close=50)
        bars[-3].update(high=80, close=80)
        hits = scan_macd_triple_cross(bars, align_mode="strict")
        self.assertTrue(hits, "同月同周日线+周+月金叉应命中")
        hit = hits[-1]
        self.assertEqual(hit.buy_date, hit.daily_cross_date)
        self.assertEqual(hit.align_mode, "strict")
        self.assertGreater(hit.daily_dif, hit.daily_dea)
        from stockapp.screener_rules import _iso_week_key, _month_key

        self.assertEqual(_iso_week_key(hit.buy_date), _iso_week_key(hit.weekly_cross_date))
        self.assertEqual(_month_key(hit.buy_date), _month_key(hit.monthly_cross_date))

        chosen = latest_hit_in_lookback(hits, {hit.buy_date})
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.buy_date, hit.buy_date)
        self.assertEqual(hit.buy_date, bars[-3]["date"])
        self.assertEqual(hits, scan_macd_triple_cross(bars[:-2]))

    def test_later_week_or_month_close_cannot_create_earlier_hit(self):
        bars = _macd_resonance_bars()
        cutoff = "2023-07-04"
        prefix = [bar for bar in bars if bar["date"] <= cutoff]
        self.assertEqual(prefix[-1]["date"], cutoff)
        for mode in ("strict", "soft"):
            hits = scan_macd_triple_cross(bars, align_mode=mode)
            self.assertEqual([hit for hit in hits if hit.buy_date <= cutoff],
                             scan_macd_triple_cross(prefix, align_mode=mode))
            for hit in hits:
                self.assertLessEqual(max(hit.weekly_cross_date, hit.monthly_cross_date), hit.buy_date)

    def test_no_hit_without_monthly_cross(self):
        bars = _macd_resonance_bars()
        for i in range(len(bars) - 22, len(bars)):
            bars[i]["close"] = 50.0
            bars[i]["open"] = 49.5
            bars[i]["high"] = 50.5
            bars[i]["low"] = 49.0
        hits = scan_macd_triple_cross(bars, align_mode="strict")
        self.assertEqual(hits, [])
        hits_soft = scan_macd_triple_cross(bars, align_mode="soft")
        self.assertEqual(hits_soft, [])




from stockapp.screener_rules import (
    scan_hammer_lift_bottom,
    is_hammer,
    Bar,
    HAMMER_LOOKBACK,
)


def _flat(n, price=10.0):
    """普通小实体阳线，明确不是锤线。"""
    opens = [price] * n
    closes = [price + 0.05] * n
    highs = [price + 0.08] * n
    lows = [price - 0.02] * n
    return opens, highs, lows, closes


def _put_hammer(opens, highs, lows, closes, i, *, low, close):
    opens[i] = close
    closes[i] = close
    highs[i] = close + 0.05
    lows[i] = low


class HammerLiftBottomTests(unittest.TestCase):
    def test_is_hammer_classic_and_rejects_shooting_star(self):
        hammer = Bar(date="2026-01-01", open=10.0, high=10.35, low=9.2, close=10.3)
        self.assertTrue(is_hammer(hammer))

        doji = Bar(date="2026-01-02", open=10.0, high=10.05, low=9.0, close=10.0)
        self.assertTrue(is_hammer(doji))

        star = Bar(date="2026-01-03", open=10.0, high=11.0, low=9.95, close=10.1)
        self.assertFalse(is_hammer(star))

        ordinary = Bar(date="2026-01-04", open=10.0, high=10.08, low=9.98, close=10.05)
        self.assertFalse(is_hammer(ordinary))

    def test_hit_two_hammers_with_lifted_close(self):
        n = HAMMER_LOOKBACK + 2
        opens, highs, lows, closes = _flat(n)
        first = n - 15
        second = n - 1
        _put_hammer(opens, highs, lows, closes, first, low=9.0, close=10.0)
        _put_hammer(opens, highs, lows, closes, second, low=9.2, close=9.6)

        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        self.assertTrue(is_hammer(Bar(date=bars[first]["date"], open=opens[first], high=highs[first], low=lows[first], close=closes[first])))
        self.assertTrue(is_hammer(Bar(date=bars[second]["date"], open=opens[second], high=highs[second], low=lows[second], close=closes[second])))

        hits = scan_hammer_lift_bottom(bars)
        self.assertTrue(hits, "两根锤线且后一根收盘高于首根最低价，应命中")
        hit = hits[-1]
        self.assertEqual(hit.first_date, bars[first]["date"])
        self.assertEqual(hit.buy_date, bars[second]["date"])
        self.assertEqual(hit.hammer_count, 2)
        self.assertGreater(hit.buy_close, hit.first_low)
        self.assertAlmostEqual(hit.first_low, 9.0)
        chosen = latest_hit_in_lookback(hits, {bars[second]["date"]})
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.buy_date, bars[second]["date"])

    def test_no_hit_when_second_close_not_above_first_low(self):
        n = HAMMER_LOOKBACK + 2
        opens, highs, lows, closes = _flat(n)
        first = n - 15
        second = n - 1
        _put_hammer(opens, highs, lows, closes, first, low=9.0, close=10.0)
        _put_hammer(opens, highs, lows, closes, second, low=8.0, close=8.8)
        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_hammer_lift_bottom(bars)
        self.assertEqual(hits, [])

    def test_no_hit_with_only_one_hammer(self):
        n = HAMMER_LOOKBACK + 2
        opens, highs, lows, closes = _flat(n)
        _put_hammer(opens, highs, lows, closes, n - 1, low=9.0, close=10.0)
        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_hammer_lift_bottom(bars)
        self.assertEqual(hits, [])

    def test_third_hammer_below_first_low_keeps_earlier_hit_only(self):
        n = HAMMER_LOOKBACK + 6
        opens, highs, lows, closes = _flat(n)
        first = n - 12
        second = n - 6
        third = n - 1
        _put_hammer(opens, highs, lows, closes, first, low=9.0, close=10.0)
        _put_hammer(opens, highs, lows, closes, second, low=9.2, close=9.6)
        _put_hammer(opens, highs, lows, closes, third, low=8.0, close=8.8)
        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_hammer_lift_bottom(bars)
        self.assertTrue(hits)
        self.assertTrue(all(h.buy_date != bars[third]["date"] for h in hits))
        self.assertTrue(any(h.buy_date == bars[second]["date"] and h.hammer_count == 2 for h in hits))

    def test_three_hammers_all_above_first_low(self):
        n = HAMMER_LOOKBACK + 2
        opens, highs, lows, closes = _flat(n)
        a, b, c = n - 16, n - 8, n - 1
        _put_hammer(opens, highs, lows, closes, a, low=9.0, close=10.0)
        _put_hammer(opens, highs, lows, closes, b, low=9.3, close=9.7)
        _put_hammer(opens, highs, lows, closes, c, low=9.4, close=9.9)
        bars = _series(n, opens=opens, highs=highs, lows=lows, closes=closes)
        hits = scan_hammer_lift_bottom(bars)
        last = [h for h in hits if h.buy_date == bars[c]["date"]]
        self.assertTrue(last)
        self.assertEqual(last[-1].hammer_count, 3)
        self.assertEqual(list(last[-1].hammer_dates), [bars[a]["date"], bars[b]["date"], bars[c]["date"]])


if __name__ == "__main__":
    unittest.main()
