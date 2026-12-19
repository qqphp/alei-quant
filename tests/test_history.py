from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

from stockapp import scheduler
from stockapp.services import history, quality


DAY = date(2025, 9, 22)


def snapshot(offset=0, etfs=1, missing=(), indices=()):
    return dict(day=DAY + timedelta(days=offset), pool_version=10, unknown_codes=[],
                stock_total=1, stock_gaps=[], etf_total=etfs, etf_gaps=list(missing), index_gaps=list(indices))


def plan(rows, kind="5", *, verified=(), failed=None, rounds=None, paused=(), bulk=()):
    return history._plan(rows, [kind], ([], rounds or {}, failed or {}, set(verified)), set(bulk), set(paused))


class HistoryTests(TestCase):
    def test_zero_members_need_a_verified_pool_and_no_contradictory_bars(self):
        row = snapshot(etfs=0)
        report, ops, _ = plan([row])
        self.assertEqual(report["summary"]["5"]["pending"], 1)
        self.assertEqual([op["method"] for op in ops], [quality.BULK["5"], "query_all_stock"])
        report, ops, _ = plan([row], verified=[str(DAY)])
        self.assertEqual(report["summary"]["5"]["empty"], 1)
        self.assertFalse(ops)
        report, ops, _ = plan([row], verified=[str(DAY)], bulk=[(str(DAY), "5")])
        self.assertEqual(report["summary"]["5"]["pending"], 1)
        self.assertEqual([op["method"] for op in ops], ["query_all_stock"])

    def test_index_ranges_split_at_published_quote(self):
        code = "sh.000905"
        rows = [snapshot(n, indices=[code] if n != 2 else []) for n in (3, 2, 1, 0)]
        report, ops, _ = plan(rows, "2")
        self.assertEqual(report["summary"]["2"]["missing"], 3)
        self.assertEqual([(op["arguments"]["start_date"], op["arguments"]["end_date"]) for op in ops],
                         [("2025-09-22", "2025-09-23"), ("2025-09-25", "2025-09-25")])

    def test_compact_bulk_and_paused_exceptions(self):
        row = dict(snapshot(etfs=1293), etf_gaps=None, etf_missing=1292)
        report, ops, _ = plan([row])
        self.assertEqual(report["summary"]["5"]["present"], 1)
        self.assertEqual(ops, [{"method": quality.BULK["5"], "arguments": {"date": str(DAY)}}])
        report, ops, _ = plan([snapshot(missing=["x"])], paused=[(10, "x")])
        self.assertEqual(report["summary"]["5"]["missing"], 1)
        self.assertFalse(ops)

    def test_removed_members_never_trigger_automatic_override(self):
        report, ops, refresh = plan([snapshot()], failed={(str(DAY), "pool"): ["x"]})
        self.assertEqual(report["rows"][0]["removed"], ["x"])
        self.assertEqual(report["summary"]["5"]["failed"], 1)
        self.assertEqual((ops, refresh), ([], []))

    def test_limits_apply_by_day_and_asset(self):
        key = (str(DAY), "5")
        report, ops, _ = plan([snapshot(missing=["x"])], rounds={key: {1, 2, 3}}, failed={key: True})
        self.assertFalse(ops)
        self.assertEqual(report["summary"]["5"]["limited"], 1)
        self.assertEqual(report["rows"][0]["coverage"]["5"]["state"], "采集失败")
        report, ops, _ = plan([dict(snapshot(missing=["x"]), day=date(2022, 12, 30))])
        self.assertFalse(ops)
        self.assertEqual(report["summary"]["5"]["unsupported"], 1)

    def test_schedule_scope_and_deduplication(self):
        dates = [str(DAY + timedelta(days=n)) for n in range(40)]
        with patch.object(scheduler.db, "one", return_value=None) as existing, patch.object(history, "submit") as submit:
            for today, days in [(date(2026, 12, 17), 5), (date(2026, 12, 18), 30), (date(2026, 12, 1), 40)]:
                scheduler.schedule_quality(today, dates)
                submit.assert_called_with(date.fromisoformat(dates[-days]), date.fromisoformat(dates[-1]),
                                          "all", "monthly" if days == 40 else "repair", schedule_key=f"quality:{today}")
            existing.return_value = {"exists": 1}
            scheduler.schedule_quality(today, dates)
            self.assertEqual(submit.call_count, 3)
