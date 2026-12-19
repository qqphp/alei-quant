from datetime import date, datetime, timedelta
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from stockapp import coverage, market_summary
from stockapp.services import quality, screener


DAY = date(2026, 12, 17)


class MarketDateTests(TestCase):
    def test_daily_cutoff(self):
        ready = datetime(2026, 12, 18, 17, 30, tzinfo=ZoneInfo("Asia/Shanghai"))
        self.assertEqual(coverage.cutoff(ready - timedelta(seconds=1)), DAY)
        self.assertEqual(coverage.cutoff(ready), ready.date())

    def test_absent_pool_does_not_hide_indices_or_assume_zero_stocks(self):
        row = {"stock_total": None, "etf_total": None, "index_gaps": ["sh.000905"]}
        counts = coverage.counts(row)
        self.assertIsNone(counts["1"]["expected"])
        self.assertIsNone(counts["5"]["present"])
        self.assertEqual(counts["2"]["present"], 3)

    def test_gaps_do_not_move_market_day_or_create_flat_prices(self):
        conn = MagicMock()
        row = {"pool_version": 10, "stock_total": 2, "stock_gaps": ["sh.600002"], "unknown_codes": [],
               "etf_total": 1, "etf_gaps": ["sh.581000"], "index_gaps": coverage.INDICES}
        member = {"basic": {"type": "1", "code": "sh.600001", "code_name": "A"},
                  "quote": {"date": str(DAY), "close": "11", "tradestatus": "1", "pctChg": "1", "amount": "50"}}
        conn.execute.return_value.fetchall.return_value = [member]
        with patch.object(market_summary, "trading_days", return_value=[DAY, DAY - timedelta(days=1)]), \
                patch.object(market_summary, "read_days", return_value=[row]):
            result = market_summary.summarize(conn, 12)
        self.assertEqual(result["date"], DAY)
        self.assertEqual(result["status"], "incomplete")
        self.assertNotIn("5", result["groups"])
        self.assertEqual(result["coverage"]["5"]["present"], 0)
        stock = result["groups"]["1"]
        self.assertEqual((stock["members"], stock["flat"], stock["amount"]), (1, 0, "50"))
        self.assertEqual([r["code"] for r in stock["gainers"]], ["sh.600001"])

    def test_screen_skips_stale_and_broken_histories(self):
        days = [DAY - timedelta(days=i) for i in range(30)]
        rows = [{"date": str(d)} for d in reversed(days)]
        series = [("current", rows), ("stale", rows[:-1]), ("gap", rows[:-2] + rows[-1:])]
        pool = dict.fromkeys(["current", "stale", "gap", "absent"])
        with patch.object(screener.db, "connect"), patch.object(coverage, "trading_days", return_value=days), \
                patch.object(screener, "_universe", return_value=(pool, 0)), \
                patch.object(screener, "_series", return_value=series), \
                patch.object(screener.rules, "scan_hammer_lift_bottom", return_value=[]) as scan:
            result = screener.run_screener(screener.rules.RULE_HAMMER_LIFT_BOTTOM, signal_lookback=5)
        scan.assert_called_once_with(rows)
        self.assertEqual(result["as_of"], str(DAY))
        self.assertEqual((result["eligible"], result["scanned"], result["skipped"]), (4, 1, 3))
        self.assertEqual((result["missing_today"], result["short_history"]), (2, 1))


class QualityTests(TestCase):
    def test_reason_uses_latest_request_and_listing_status(self):
        profile = {"code": "sh.581000"}
        evidence = {quality.BULK["5"]: {"id": 1, "status": "published"}}
        self.assertEqual(quality._reason("5", DAY, profile, evidence), "接口未返回当日行情")
        record = {"id": 2, "status": "failed", "complete": "false", "row_count": 0}
        evidence[profile["code"]] = record
        self.assertEqual(quality._reason("5", DAY, profile, evidence), "采集失败")
        record["complete"] = "true"
        self.assertEqual(quality._reason("5", DAY, profile, evidence), "接口未返回当日行情")
        self.assertEqual(quality._reason("pre", DAY, profile, evidence), "尚未上市")
        profile["trade_status"] = "0"
        self.assertEqual(quality._reason("5", DAY, profile, evidence), "证券池标记停牌")

    def test_repair_targets_available_codes_or_one_bulk_request(self):
        issues = [{"asset": "5", "code": f"sh.{581000+i}", "paused": i == 0} for i in range(22)]
        self.assertEqual(quality._operations({"day": date(2022, 12, 30)}, "5", issues), [])
        self.assertEqual(len(quality._operations({"day": date(2025, 9, 22)}, "5", issues)), 1)
        ops = quality._operations({"day": DAY}, "5", issues[:2])
        self.assertEqual(len(ops), 1)
        args = ops[0]["arguments"]
        self.assertEqual((args["code"], args["start_date"], args["end_date"]), ("sh.581001", str(DAY), str(DAY)))
        self.assertEqual(quality._operations({"day": DAY}, "5", issues),
                         [{"method": quality.BULK["5"], "arguments": {"date": str(DAY)}}])

    def test_duplicate_click_reuses_job_and_attempt_limit_is_enforced(self):
        state = {"active": "running-job", "attempts": 3}
        with patch.object(quality.db, "connect"), patch.object(quality, "trading_days", return_value=[DAY]), \
                patch.object(quality, "_attempts", return_value={"5": state}):
            self.assertEqual(quality.repair(DAY, "5"), {"job_id": "running-job", "reused": True})
            state["active"] = None
            with self.assertRaisesRegex(ValueError, "上限"):
                quality.repair(DAY, "5")
