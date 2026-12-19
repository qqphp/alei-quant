"""代码变更按生效日切换。旧版本原始数据与新版有效池分别核验。"""
from contextlib import ExitStack
from datetime import date, timedelta
from decimal import Decimal
import os
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from stockapp import code_changes, db, engine, market
from stockapp.universe_input import HistoricalUniverse

OLD, NEW = code_changes.CODES
DAYS = ["2025-02-12", "2025-02-13", "2025-02-14", "2025-02-17", "2025-02-18", "2025-02-19"]


class CodeChangeTests(TestCase):
    def test_exact_marker_and_document(self):
        marker = code_changes.MARKER
        self.assertEqual(code_changes.marker_reference("bars:d", marker)["reference"]["successor"], NEW)
        self.assertIsNone(code_changes.marker_reference("bars:d", dict(marker, date=DAYS[2])))
        self.assertIsNone(code_changes.marker_reference("bars:d", dict(marker, code="sz.300115")))
        with patch.object(Path, "read_bytes", return_value=b"wrong document"), self.assertRaises(ValueError):
            code_changes.verify_document()

    def test_overlap_removed_before_indicator_calculation_and_no_fallback(self):
        def rows(dataset, *, code, version, end):
            self.assertEqual(version, 123)
            return [dict(code=code, date=d, open="10", high="11", low="10",
                         close="10" if code == OLD else "11", preclose="10")
                    for d in DAYS if not (d == DAYS[4] and code == NEW)]

        with patch.object(db, "payloads", side_effect=rows):
            for alias in (OLD, NEW):
                actual = market.price_series(alias, version=123)
                self.assertEqual([(b["date"], b["code"]) for b in actual],
                                 [(d, OLD if d < DAYS[3] else NEW) for d in DAYS if d != DAYS[4]])
                self.assertEqual(actual[3]["signal_close"], 11)
                original = market.price_series(alias, version=123, continuous=False)
                self.assertEqual({b["code"] for b in original}, {alias})

    def test_universe_retains_source_batch_and_status_alignment(self):
        def query(sql, params):
            if "universe_snapshot_status" in sql:
                return [dict(batch_id=i, count=3, states="101", invalid=0) for i in (2, 3)]
            return [dict(day=DAYS[i], batch_id=i, codes=["sh.600000", OLD, NEW]) for i in (2, 3)]

        with patch.object(db, "rows", side_effect=query):
            raw = HistoricalUniverse(DAYS[2:4], 7)
            active = HistoricalUniverse(DAYS[2:4], 7, effective=True)
        for i, code, status in [(2, OLD, "10"), (3, NEW, "11")]:
            day = DAYS[i]
            self.assertEqual(raw.loaded[day][2]["members"], 3)
            codes, statuses, ref = active.loaded[day]
            self.assertEqual((codes, statuses, ref["source_batch"]), (("sh.600000", code), status, i))
            self.assertNotEqual(raw.loaded[day][2]["digest"], ref["digest"])

    def simulate(self, timing, sell_signal):
        account, saved = {}, []
        config = dict(codes=[OLD], start=DAYS[1], end=DAYS[-1], parameters={}, capital=100000,
                      benchmark="sh.000300", commission_rate=.0003, minimum_commission=5, slippage=0,
                      transfer_rate=.00001, dividend_tax=.2, participation=.1, risk_free=.02)
        run = dict(config=config, data_version=123, seed=0, as_of="2025-03-01T18:00:00+08:00",
                   dependencies={}, strategy={"manifest": dict(frequency="d", lookback=1, datasets=["bars:d"])},
                   code_changes=[code_changes.CHANGE], code_mapping_version=1, execution_timing=timing)

        class Hold:
            def __init__(self, params):
                pass

            def on_bar(self, context):
                day = context["date"]
                code, = context["codes"]
                account[day] = context["account"]
                return {code: .5 if day < sell_signal else 0}

        def read(dataset, *, code=None, **kwargs):
            if dataset == "calendar":
                dates = [str(date.fromisoformat(DAYS[0]) + timedelta(days=i)) for i in range(8)]
                return [dict(calendar_date=d, is_trading_day=str(int(d in DAYS))) for d in dates]
            if dataset == "instruments":
                return [dict(code=c, type="1", ipoDate="2010-08-27") for c in (OLD, NEW)]
            if dataset == "dividends":
                return []
            self.assertEqual(dataset, "bars:d")
            return [dict(code=code, date=d, open="10", high="10", low="10", close="10",
                         preclose="10", volume="1000000", tradestatus="1", isST="0") for d in DAYS]

        with ExitStack() as stack:
            stack.enter_context(patch.object(engine, "ipo_unlimited_days", return_value=set()))
            stack.enter_context(patch.object(engine.plugins, "load", return_value=Hold))
            stack.enter_context(patch.object(db, "one", return_value={"manifest": run}))
            stack.enter_context(patch.object(db, "payloads", side_effect=read))
            stack.enter_context(patch.object(db, "execute", side_effect=lambda sql, args: saved.append(args[0].obj)))
            stack.enter_context(patch.object(engine.jobs, "heartbeat"))
            stack.enter_context(patch.object(engine.jobs, "log"))
            engine.backtest({"id": "test"})
        return saved[0], account

    def test_one_ledger_cost_and_holding_period(self):
        for timing in ("same_close", "next_open"):
            with self.subTest(timing=timing):
                result, account = self.simulate(timing, DAYS[4])
                buy, sell = result["trades"]
                transfer, = result["code_transfers"]
                self.assertEqual((buy["code"], sell["code"]), (OLD, NEW))
                self.assertEqual(transfer["quantity"], buy["quantity"])
                self.assertEqual(transfer["lots"][0]["bought"], buy["date"])
                self.assertEqual(transfer["cost"], buy["notional"] + buy["fees"]["total"])
                self.assertEqual(transfer["fees"], 0)
                self.assertEqual(account[DAYS[3]]["sellable"], {NEW: buy["quantity"]})
                self.assertEqual(result["positions"], {NEW: 0})
                self.assertEqual(result["cashflows"], [])
                self.assertEqual(result["equity"][-1]["cash"],
                                 Decimal(100000) - buy["fees"]["total"] - sell["fees"]["total"])

    def test_friday_order_executes_under_monday_code(self):
        result, _ = self.simulate("next_open", DAYS[2])
        _, sell = result["trades"]
        self.assertEqual((sell["signal_date"], sell["signal_code"]), (DAYS[2], OLD))
        self.assertEqual((sell["date"], sell["code"]), (DAYS[3], NEW))
        self.assertEqual(result["orders"][-1]["code"], NEW)

    @skipUnless(os.environ.get("ALEI_TEST_DSN"), "需要独立 PostgreSQL 测试库")
    def test_effective_view_keeps_raw_snapshot(self):
        with psycopg.connect(os.environ["ALEI_TEST_DSN"], row_factory=dict_row) as conn:
            schema = "test_codes_" + uuid4().hex
            conn.execute(f"CREATE SCHEMA {schema}")
            conn.execute(f"SET LOCAL search_path TO {schema}")
            conn.execute("CREATE TABLE universe_snapshots(day date, batch_id bigint, codes text[])")
            code_changes.migrate(conn)
            for i, expected in [(2, OLD), (3, NEW)]:
                conn.execute("INSERT INTO universe_snapshots VALUES (%s,%s,%s)", (DAYS[i], i, [OLD, NEW]))
                row = conn.execute("SELECT * FROM effective_universe_snapshots WHERE batch_id=%s", (i,)).fetchone()
                self.assertEqual(row["codes"], [expected])
                self.assertEqual(conn.execute("SELECT codes FROM universe_snapshots WHERE batch_id=%s",
                                              (i,)).fetchone()["codes"], [OLD, NEW])
            conn.rollback()
