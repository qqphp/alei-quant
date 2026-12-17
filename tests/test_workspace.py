"""工作区查询与操作回归，只使用模拟存储。"""
from datetime import date
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

from stockapp import catalog, db, plugins
from stockapp.routes import market
from stockapp.services import backtests, jobs, strategies, system


class WorkspaceTests(unittest.TestCase):
    def test_instrument_detail_reads_one_snapshot(self):
        rows = [
            {"dataset": "instruments", "payload": {"code": "sh.600000"}},
            {"dataset": "profit", "payload": {"year": 2025}},
            {"dataset": "industry", "payload": {"industry": "银行"}},
        ]
        with patch.object(db, "rows", return_value=rows) as query:
            item = market.instrument_detail("sh.600000")
        query.assert_called_once()
        self.assertEqual(item["financial"]["profit"], [{"year": 2025}])
        self.assertEqual(item["financial"]["balance"], [])
        self.assertEqual(item["industry"], [{"industry": "银行"}])
        with patch.object(db, "rows", return_value=rows[1:]), self.assertRaises(HTTPException) as error:
            market.instrument_detail("sh.600000")
        self.assertEqual(error.exception.status_code, 404)

    def test_compact_bars_preserve_indicators_without_changing_default_response(self):
        bar = {"date": "2025-06-03", "close": 10, "peTTM": 7, "display_scale": 1.2, "al001": {"close": 9}}
        full = {"version": 8, "data": [{**bar, "rvc001": bar["al001"]}]}
        with patch("stockapp.api.chart", return_value=full) as query:
            self.assertEqual(market.bars("sh.600000", compact=True), {"version": 8, "data": [bar]})
            self.assertIn("rvc001", market.bars("sh.600000")["data"][0])
            with self.assertRaises(ValueError):
                market.bars("sh.600000", start=date(2025, 1, 2), end=date(2025, 1, 1))
            self.assertEqual(query.call_count, 2)

    def test_compare_only_complete_distinct_runs_in_requested_order(self):
        a, b = uuid4(), uuid4()
        with patch.object(db, "rows", return_value=[{"id": b}, {"id": a}]):
            self.assertEqual([r["id"] for r in backtests.comparison_runs([a, b])], [a, b])
        with patch.object(db, "rows", return_value=[{"id": a}]):
            for ids in ([a, a], [a, b]):
                with self.assertRaises(ValueError):
                    backtests.comparison_runs(ids)

    def test_unlisted_install_never_writes_archive_or_database(self):
        manifest = dict(id="other", version="1", api_version=1, parameters={}, entrypoint="test.py:T", lookback=1)
        with TemporaryDirectory() as directory, patch.object(plugins, "read_source_file", return_value=json.dumps(manifest)), \
                patch.object(plugins, "archive_directory") as archive, patch.object(db, "execute") as execute:
            with self.assertRaisesRegex(ValueError, "不支持此模型"):
                strategies.install(directory)
        archive.assert_not_called()
        execute.assert_not_called()

    def test_catalogue_exposes_universe_and_financial_fields(self):
        entries = {e["method"]: {p["name"]: p for p in e["parameters"]} for e in catalog.catalogue()}
        self.assertTrue(entries["query_all_stock"]["day"]["required"])
        self.assertTrue(entries["query_profit_data"]["code"]["required"])
        self.assertFalse(entries["query_profit_data"]["quarter"]["required"])

    def test_health_uses_configured_budget_and_handles_empty_database(self):
        row = dict(database="test", worker=False, postgres="PostgreSQL", version=None, requests=None, active_jobs=0)
        with patch.object(db, "one", return_value=row), patch.object(system, "settings") as settings:
            settings.return_value.request_budget = 99
            result = system.health_payload()
        self.assertEqual((result["request_budget"], result["requests_today"], result["version"]), (99, 0, 0))

    def test_retry_rejects_lost_status_transition(self):
        with patch.object(db, "execute", return_value=0), self.assertRaises(ValueError):
            jobs.retry_job(uuid4())
