"""新版公式、完整前缀状态、策略差异与副图归一的离线验收。"""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from stockapp import market, plugins, al001, rvc001 as rvc001_compat
from test_al001 import source_rows


ROOT = Path(__file__).resolve().parents[1]


def history(rows):
    with patch.object(market.db, "payloads", return_value=rows):
        return market.price_series("fixture")


def chart(rows, start=None, end=None, **kwargs):
    with patch.object(market.db, "payloads", return_value=deepcopy(rows)), patch.object(market.db, "one", return_value=None):
        return market.chart("fixture", kwargs.pop("frequency", "d"), start or rows[0]["date"],
                            end or rows[-1]["date"], kwargs.pop("adjustment", "raw"), version=7, **kwargs)


class ReconstructedFormulaTests(unittest.TestCase):
    def test_transformed_ohlc_and_independent_full_windows(self):
        bars = history(source_rows())
        for i, bar in enumerate(bars):
            value = bar["signal_al001"]
            if i == 0:
                self.assertIsNone(value["open"])
                self.assertIsNone(value["state"])
            else:
                prev = bars[i-1]
                opening = (prev["open"] * prev["signal_scale"] + prev["signal_close"]) / 2
                self.assertAlmostEqual(value["open"], opening)
                self.assertAlmostEqual(value["high"], max(bar["high"] * bar["signal_scale"], opening))
                self.assertAlmostEqual(value["low"], min(bar["low"] * bar["signal_scale"], opening))
            if i < 8:
                self.assertIsNone(value["width"])
                self.assertFalse(value["buy"] or value["sell"])
            else:
                mid = sum(b["signal_close"] for b in bars[i-4:i+1]) / 5
                width = sum(b["signal_al001"]["high"] - b["signal_al001"]["low"] for b in bars[i-7:i+1]) / 16
                self.assertAlmostEqual(value["mid"], mid)
                self.assertAlmostEqual(value["width"], width)
                for field, multiplier in (("up", 1), ("down", -1), ("up1", 2), ("down1", -2)):
                    self.assertAlmostEqual(value[field], mid + multiplier * width)
                self.assertEqual(value["sell"], value["down_cross"])

    def test_strict_breakouts_hold_direction_and_body_equality(self):
        for previous in (False, True):
            self.assertEqual(al001.direction(previous, 11, 11, 9), previous)
            self.assertEqual(al001.direction(previous, 9, 11, 9), previous)
            self.assertEqual(al001.direction(previous, 10, 11, 9), previous)
            self.assertTrue(al001.direction(previous, 11.01, 11, 9))
            self.assertFalse(al001.direction(previous, 8.99, 11, 9))
        for bullish, close, expected in ((True, 10, "red"), (True, 9, "pink"),
                                          (False, 10, "blue"), (False, 9, "green")):
            self.assertEqual(al001.candle_state(bullish, close, 10), expected)

    def test_constant_prices_have_no_breakout_or_invented_entry(self):
        rows = source_rows(25)
        for row in rows:
            row.update(open="10", high="10", low="10", close="10", preclose="10")
        bars = history(rows)
        self.assertFalse(any(b["signal_al001"]["buy"] for b in bars))
        self.assertEqual(bars[-1]["signal_al001"]["width"], 0)
        self.assertEqual(bars[-1]["signal_al001"]["state"], "blue")

    def test_full_prefix_state_is_not_recomputed_in_strategy_window(self):
        bars = history(source_rows(100))
        red = green = 0
        al001.attach_chart_indicator(bars, bars[20]["date"])
        for i in range(20, len(bars)):
            context = {"codes": ["x"], "history": {"x": bars[i-8:i+1]}}
            before_red, before_green = red, green
            red = al001.strategy_targets({**context, "targets": {"x": red}}, .95, ("pink", "green"))["x"]
            green = al001.strategy_targets({**context, "targets": {"x": green}}, .95, "green")["x"]
            self.assertEqual(bars[i]["al001"]["red_exit"], before_red > 0 and red == 0)
            self.assertEqual(bars[i]["al001"]["green_exit"], before_green > 0 and green == 0)
        changed = deepcopy(source_rows(100))
        for row in changed[70:]:
            for key in ("open", "high", "low", "close"):
                row[key] = str(float(row[key]) * 3)
        self.assertEqual([b["signal_al001"] for b in bars[:70]],
                         [b["signal_al001"] for b in history(changed)[:70]])

    def test_display_normalization_never_changes_signals_or_their_source(self):
        bars = history(source_rows())
        original = deepcopy(bars)
        al001.attach_chart_indicator(bars, bars[0]["date"], normalization=2)
        for b, before in zip(bars, original):
            self.assertEqual(b["signal_al001"], before["signal_al001"])
            self.assertEqual(b["al001"]["buy"], before["signal_al001"]["buy"])
            self.assertEqual(b["al001"]["close"], before["signal_close"] / 2)


class ReconstructedStrategyTests(unittest.TestCase):
    def setUp(self):
        self.models = {}
        for strategy_id in ("alei_red_change", "alei_green_change"):
            directory = ROOT / "strategies" / strategy_id
            manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
            plugins.validate_manifest(manifest)
            self.assertEqual(manifest["version"], "3.0.0")
            self.assertEqual(manifest["frequency"], "d")
            self.assertEqual(manifest["lookback"], 9)
            self.assertEqual(set(manifest["parameters"]), {"exposure"})
            cls = plugins.load({"source_path": str(directory), "digest": plugins.digest_directory(directory), "manifest": manifest})
            self.models[strategy_id] = cls(plugins.validate_parameters(manifest, {}))

    def test_shared_entry_distinct_exits_and_no_reentry_without_turn(self):
        context = {"codes": ["x", "y"], "history": {}, "targets": {}}
        for code in context["codes"]:
            context["history"][code] = [{"signal_al001": {"width": 1, "buy": False, "state": "red"}} for _ in range(9)]
        context["history"]["x"][-1]["signal_al001"]["buy"] = True
        for model in self.models.values():
            self.assertEqual(model.on_bar(context), {"x": .475, "y": 0})
        context["targets"] = {"x": .475}
        signal = context["history"]["x"][-1]["signal_al001"]
        signal.update(buy=False, state="pink")
        self.assertEqual(self.models["alei_red_change"].on_bar(context)["x"], 0)
        self.assertEqual(self.models["alei_green_change"].on_bar(context)["x"], .475)
        signal["state"] = "blue"
        for model in self.models.values():
            self.assertEqual(model.on_bar(context)["x"], .475)
        signal["state"] = "green"
        for model in self.models.values():
            self.assertEqual(model.on_bar(context)["x"], 0)
        context["targets"] = {}
        signal["state"] = "red"
        for model in self.models.values():
            self.assertEqual(model.on_bar(context)["x"], 0)
            with self.assertRaisesRegex(ValueError, "预热"):
                model.on_bar({**context, "history": {c: context["history"][c][-8:] for c in context["codes"]}})


class ReconstructedChartTests(unittest.TestCase):
    def test_renamed_module_and_chart_fields_keep_legacy_aliases(self):
        rows = source_rows()
        self.assertIs(rvc001_compat.strategy_targets, al001.strategy_targets)
        canonical = chart(rows, al001_formula="legacy", al001_red_exit="pink")
        legacy = chart(rows, rvc001_formula="legacy", rvc001_red_exit="pink")
        self.assertEqual(canonical["al001_formula"], legacy["rvc001_formula"])
        self.assertEqual(canonical["al001_red_exit"], legacy["rvc001_red_exit"])
        self.assertEqual([bar["al001"] for bar in canonical["data"]],
                         [bar["rvc001"] for bar in legacy["data"]])

    def test_window_limit_and_main_adjustment_invariance(self):
        rows = source_rows()
        whole = chart(rows)
        self.assertEqual(whole["al001_anchor_date"], rows[-1]["date"])
        self.assertEqual(whole["rvc001_anchor_date"], whole["al001_anchor_date"])
        self.assertEqual(whole["rvc001_formula"], whole["al001_formula"])
        self.assertEqual(whole["data"][-1]["rvc001"], whole["data"][-1]["al001"])
        for adjustment in ("forward", "backward"):
            self.assertEqual([b["al001"] for b in chart(rows, adjustment=adjustment)["data"]],
                             [b["al001"] for b in whole["data"]])
        self.assertEqual(chart(rows, limit=20)["data"], whole["data"][-20:])
        for clipped, complete in zip(chart(rows, start=rows[20]["date"])["data"], whole["data"][20:]):
            for field in ("mid", "width", "open", "close", "high", "low", "buy", "sell", "bullish", "state"):
                self.assertEqual(clipped["al001"][field], complete["al001"][field])
        self.assertAlmostEqual(whole["data"][-1]["al001"]["close"], float(rows[-1]["close"]))

    def test_all_frequencies_and_only_ready_bars_set_anchor(self):
        rows = source_rows(20)
        for frequency in ("d", "w", "m", "5", "15", "30", "60"):
            result = chart(rows, frequency=frequency)
            self.assertEqual(result["al001_formula"], "reconstructed")
            self.assertEqual(len(result["data"]), len(rows))
        with patch.object(market, "ready_at", side_effect=lambda day, freq: market.datetime.max.replace(tzinfo=market.ZoneInfo("Asia/Shanghai")) if day == rows[-1]["date"] else market.datetime.min.replace(tzinfo=market.ZoneInfo("Asia/Shanghai"))):
            result = chart(rows)
        self.assertEqual(result["al001_anchor_date"], rows[-2]["date"])
        self.assertEqual(result["not_ready"], 1)
        self.assertEqual(chart([], start="2024-01-01", end="2024-01-02")["data"], [])

    def test_api_formula_selection_and_rejection(self):
        from test_regressions import api, request
        with patch.object(api, "chart", return_value={"data": []}) as called:
            for query, expected in (("", "reconstructed"), ("al001_formula=legacy", "legacy"),
                                    ("rvc001_formula=legacy", "legacy")):
                status, _ = asyncio.run(request("/api/bars/sh.603833", query=query))
                self.assertEqual(status, 200)
                self.assertEqual(called.call_args.args[-1], expected)
            called.reset_mock()
            status, _ = asyncio.run(request("/api/bars/sh.603833", query="al001_formula=unknown"))
            self.assertEqual(status, 422)
            called.assert_not_called()
