"""同日收盘账本：使用真实成交约束，模拟固定行情和策略目标。"""
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from stockapp import db, engine, experiments, plugins


class SameCloseTests(unittest.TestCase):
    def simulate(self, weights, changes=None, events=None, capital=10000, timing="same_close", codes=None,
                 missing_calendar=None):
        codes = codes or ["sh.600000"]
        days = ["2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07"]
        series = [{"date": day, "open": 9.8, "high": 10.1, "low": 9.7, "close": 10.,
                   "preclose": 10., "volume": 100000, "tradestatus": "1", "isST": "0"} for day in days]
        for index, values in (changes or {}).items():
            series[index].update(values)
        config = dict(codes=codes, start=days[1], end=days[-1], capital=capital, benchmark="sh.000300",
                      parameters={}, slippage=.1, participation=.1, commission_rate=.0003,
                      minimum_commission=5, transfer_rate=.00001, dividend_tax=.2, risk_free=.02)
        manifest = dict(frequency="d", lookback=1, datasets=["bars:d"], parameters={})
        run = dict(config=config, data_version=1, strategy={"manifest": manifest}, seed=0,
                   dependencies={}, as_of="2026-01-10T18:00:00+08:00")
        if timing is not None:
            run["execution_timing"] = timing
        contexts, saved = [], []

        class Strategy:
            def __init__(self, params):
                pass

            def on_bar(self, context):
                contexts.append(context)
                value = weights[days.index(context["date"])-1]
                return value if isinstance(value, dict) else {code: value for code in codes}

        def payloads(dataset, **kwargs):
            if dataset == "calendar":
                return [{"calendar_date": d, "is_trading_day": "1" if d in days else "0"}
                        for d in sorted(days + ["2026-01-03", "2026-01-04"]) if d != missing_calendar]
            if dataset == "instruments":
                return [{"code": c, "type": "1", "ipoDate": "2000-01-01"} for c in codes]
            if dataset == "dividends":
                return deepcopy(events or [])
            raise AssertionError(dataset)

        with ExitStack() as stack:
            for target, value in {
                "db.one": lambda *a: {"manifest": run}, "db.payloads": payloads,
                "db.execute": lambda sql, args: saved.append(args[0].obj),
                "plugins.load": lambda *a: Strategy, "price_series": lambda *a, **kw: deepcopy(series),
                "load_financial": lambda *a: {}, "jobs.heartbeat": lambda *a: None,
                "jobs.log": lambda *a: None,
            }.items():
                stack.enter_context(patch("stockapp.engine." + target, value))
            engine.backtest({"id": "offline"})
        return saved[0], contexts

    def test_missing_calendar_date_stops_frozen_run(self):
        with self.assertRaisesRegex(ValueError, "冻结交易日历"):
            self.simulate([.95, .95, 0], missing_calendar="2026-01-06")

    def test_missing_required_bar_stops_frozen_run(self):
        with self.assertRaisesRegex(ValueError, "缺少 1 个交易日行情"):
            self.simulate([.95, .95, 0], changes={2: {"date": "2026-01-05"}})

    def test_first_and_last_close_fees_t1_and_no_rebalance(self):
        result, contexts = self.simulate([.95, .95, 0])
        self.assertEqual(len(result["orders"]), 2)
        self.assertEqual([t["date"] for t in result["trades"]], ["2026-01-05", "2026-01-07"])
        for order, trade in zip(result["orders"], result["trades"]):
            self.assertEqual(order["signal_date"], order["execution_date"])
            self.assertEqual(trade["date"], trade["signal_date"])
            self.assertEqual(trade["price"], Decimal("10"))
        first = result["trades"][0]
        self.assertEqual(result["equity"][0]["nav"], Decimal(10000)-first["fees"]["total"])
        self.assertEqual(result["equity"][0]["sellable"]["sh.600000"], 0)
        self.assertEqual(contexts[1]["account"]["sellable"]["sh.600000"], first["quantity"])
        self.assertGreater(result["trades"][1]["fees"]["stamp"], 0)
        self.assertEqual(result["positions"]["sh.600000"], 0)

    def test_previous_volume_partial_expires_without_retry(self):
        result, _ = self.simulate([.95, .95, .95], {0: {"volume": 1000}, 1: {"volume": 9999999}})
        self.assertEqual(len(result["orders"]), 1)
        self.assertEqual(result["orders"][0]["status"], "partial")
        self.assertEqual(result["orders"][0]["filled"], 100)
        self.assertIn("到期", result["orders"][0]["reason"])

    def test_close_limits_and_suspension_expire(self):
        for changes, reason in [({1: {"close": 11}}, "涨停收盘"),
                                ({1: {"tradestatus": "0"}}, "停牌")]:
            with self.subTest(reason=reason):
                result, _ = self.simulate([.95, .95, .95], changes)
                self.assertEqual(len(result["orders"]), 1)
                self.assertIn(reason, result["orders"][0]["reason"])
                self.assertEqual(result["trades"], [])
        result, _ = self.simulate([.95, 0, 0], {2: {"close": 9}, 3: {"preclose": 9}})
        self.assertIn("跌停收盘", result["orders"][1]["reason"])
        self.assertEqual(len(result["trades"]), 1)

    def test_cash_and_fee_affordability(self):
        result, _ = self.simulate([1, 1, 1], capital=1000)
        self.assertEqual(result["trades"], [])
        self.assertEqual(result["orders"][0]["status"], "rejected")
        result, _ = self.simulate([1, 1, 1])
        self.assertEqual(result["trades"][0]["quantity"], 900)
        self.assertGreaterEqual(result["equity"][0]["cash"], 0)

    def test_registration_after_close_buy_and_sell_and_ex_date(self):
        event = {"code": "sh.600000", "dividRegistDate": "2026-01-05", "dividOperateDate": "2026-01-06",
                 "dividPayDate": "2026-01-07", "dividCashPsBeforeTax": "1",
                 "dividStocksPs": "0", "dividReserveToStockPs": "0"}
        result, _ = self.simulate([.95, .95, .95], {2: {"preclose": 9, "close": 9.5},
                                                   3: {"preclose": 9.5, "close": 9.5}}, [event])
        q = result["trades"][0]["quantity"]
        self.assertEqual(result["equity"][1]["receivable"], Decimal(q)*Decimal('.8'))
        self.assertEqual(result["cashflows"][-1]["cash"], Decimal(q)*Decimal('.8'))
        self.assertEqual(result["equity"][2]["receivable"], 0)
        event.update(dividRegistDate="2026-01-06", dividOperateDate="2026-01-07")
        sold, _ = self.simulate([.95, 0, 0], {3: {"preclose": 9, "close": 9.5}}, [event])
        self.assertEqual(sold["cashflows"], [])

    def test_ex_day_bonus_is_processed_before_close_and_remains_locked(self):
        event = {"code": "sh.600000", "dividRegistDate": "2026-01-05", "dividOperateDate": "2026-01-06",
                 "dividPayDate": "2026-01-06", "dividCashPsBeforeTax": "0",
                 "dividStocksPs": ".1", "dividReserveToStockPs": "0", "dividStockMarketDate": "2026-01-08"}
        result, contexts = self.simulate([.95, 0, 0], {2: {"preclose": 9.09, "close": 9.1},
                                                     3: {"preclose": 9.1, "close": 9.1}}, [event])
        original = result['trades'][0]['quantity']
        self.assertEqual(contexts[1]['account']['positions']['sh.600000'], original+original//10)
        self.assertEqual(contexts[1]['account']['sellable']['sh.600000'], original)
        self.assertEqual(result['orders'][1]['status'], 'partial')
        self.assertEqual(result['positions']['sh.600000'], original//10)
        self.assertEqual(len(result['orders']), 2)

    def test_sell_before_buy_and_no_current_day_volume(self):
        a, b = "sh.600000", "sh.600001"
        result, _ = self.simulate([{a: .95}, {b: .95}, {b: .95}], codes=[a, b])
        self.assertEqual([(t["code"], t["side"]) for t in result["trades"]], [(a, "buy"), (a, "sell"), (b, "buy")])

    def test_missing_timing_retains_next_open_and_last_order_expires(self):
        result, _ = self.simulate([.95, .95, 0], timing=None)
        self.assertEqual(result["trades"][0]["date"], "2026-01-06")
        self.assertEqual(result["trades"][0]["signal_date"], "2026-01-05")
        self.assertEqual(result["trades"][0]["price"], Decimal('10.78'))
        self.assertEqual(result["orders"][-1]["status"], "expired")

    def test_manifest_policy_and_defaults(self):
        manifest = json.loads(Path('strategies/alei_red_change/manifest.json').read_text('utf-8'))
        plugins.validate_manifest(manifest)
        self.assertEqual(manifest["execution_timing"], "same_close")
        for timing, frequency in [("bad", "d"), ("same_close", "w")]:
            with self.assertRaises(ValueError):
                plugins.validate_manifest({**manifest, "execution_timing": timing, "frequency": frequency})

    def test_server_freezes_zero_slippage_and_default_open(self):
        model = json.loads(Path('strategies/alei_red_change/manifest.json').read_text('utf-8'))
        config = dict(start="2026-01-05", end="2026-01-07", codes=["sh.600000"],
                      strategy_id="alei_red_change", strategy_version="3.0.0", strategy_digest="test",
                      slippage=.08, parameters={})
        with patch.object(db, 'one', return_value={"manifest": model}), \
             patch.object(db, 'latest_version', return_value=1), \
             patch.object(db, 'payloads', return_value=[{"code": "sh.600000", "type": "1"}]), \
             patch.object(engine, 'verify_reference_documents'), \
             patch.object(engine, 'supplemental_actions', return_value=[]), \
             patch.object(engine.importlib.metadata, 'distributions', return_value=[]):
            frozen = engine.manifest(config)
            self.assertEqual(frozen['al001_formula'], 'reconstructed')
            self.assertNotIn('rvc001_formula', frozen)
            self.assertEqual(frozen['config']['slippage'], 0)
            self.assertEqual(frozen['execution_timing'], 'same_close')
            self.assertTrue(any('使用当日完整K线' in text for text in frozen['assumptions']))
            del model['execution_timing']
            frozen = engine.manifest(config)
            self.assertEqual(frozen['execution_timing'], 'next_open')
            self.assertEqual(frozen['config']['slippage'], .08)

    def test_segmented_research_uses_server_effective_cost_for_every_stage(self):
        model = json.loads(Path('strategies/alei_red_change/manifest.json').read_text('utf-8'))
        config = dict(codes=['sh.600000'], strategy_id='alei_red_change', strategy_version='3.0.0',
                      strategy_digest='test', slippage=.08, parameters={})
        intervals = dict(train=dict(start='2026-01-05', end='2026-01-09'),
                         validation=dict(start='2026-01-12', end='2026-01-16'),
                         out_of_sample=dict(start='2026-01-19', end='2026-01-23'))
        connection = MagicMock()
        with patch.object(db, 'one', return_value={'manifest': model}), \
             patch.object(db, 'latest_version', return_value=1), \
             patch.object(db, 'payloads', return_value=[{'code': 'sh.600000', 'type': '1'}]), \
             patch.object(db, 'connect', return_value=connection), \
             patch.object(engine, 'verify_reference_documents'), \
             patch.object(engine, 'supplemental_actions', return_value=[]), \
             patch.object(engine.importlib.metadata, 'distributions', return_value=[]), \
             patch.object(plugins, 'digest_directory', return_value='offline'), \
             patch.object(plugins, 'archive_directory'), \
             patch.object(engine, 'persist_run', return_value='offline-run') as persist:
            experiments.create('收盘模式费用验证', config, intervals, [{'exposure': .95}])
        self.assertEqual(persist.call_count, 2)
        for call in persist.call_args_list:
            frozen = call.args[1]
            self.assertEqual(frozen['execution_timing'], 'same_close')
            self.assertEqual(frozen['config']['slippage'], 0)
        frozen_experiment = connection.__enter__.return_value.execute.call_args_list[0].args[1][2].obj
        self.assertEqual(frozen_experiment['config']['slippage'], 0)


if __name__ == "__main__":
    unittest.main()
