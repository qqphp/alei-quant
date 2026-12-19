from datetime import date
from unittest import TestCase
from unittest.mock import patch

from stockapp import catalog, provider, scheduler
from stockapp.services import data, quality


def history(fields, **options):
    return {"method": "query_history_k_data_plus",
            "arguments": {"code": "sh.600000", "fields": fields, **options}}


class BaoStockTests(TestCase):
    def test_incomplete_bars(self):
        for op in [history("date,code,open,high,low,close"),
                   history("date,code,open,high,low,close,adjustflag", frequency="5"),
                   history(catalog.DAILY_FIELDS, frequency="w")]:
            with self.subTest(op=op), self.assertRaises(ValueError):
                catalog.validate_operation(op)

    def test_etf_paths_preserve_daily_columns(self):
        code = "sh.510300"
        with patch.object(provider.db, "payloads", return_value=[{"code": code, "type": "5"}]):
            bundled = provider.bundle({"codes": [code], "start": "2026-10-09", "end": "2026-10-09"})
        repair = quality._operations({"day": date(2026, 10, 9)}, "5",
                                     [{"asset": "5", "code": code, "paused": False}])
        for op in [bundled[2], repair[0]]:
            self.assertEqual(op["arguments"]["fields"], catalog.DAILY_FIELDS)

    def test_minute_row_requires_time(self):
        with self.assertRaises(ValueError):
            catalog.record_identity(catalog.BY_METHOD["query_history_k_data_plus"], {"frequency": "5"},
                                    {"date": "2026-01-05", "code": "sh.600000", "time": ""})

    def test_manual_subset_cannot_hide_full_daily_record(self):
        fields = "date,code,open,high,low,close,adjustflag"
        for code, expected in [("sh.510300", catalog.ETF_FIELDS), ("sh.000300", catalog.INDEX_FIELDS),
                               ("sh.600000", catalog.DAILY_FIELDS)]:
            op = catalog.validate_operation(history(fields, code=code))
            self.assertEqual(op["arguments"]["fields"], expected)
        reference = catalog.validate_operation(history(fields, adjustflag="2"))
        self.assertEqual(reference["arguments"]["fields"], fields)

    def test_index_response_accepts_only_unadjusted_or_verified_blank(self):
        args = history(catalog.INDEX_FIELDS, code="sh.000300")["arguments"]
        endpoint = catalog.BY_METHOD["query_history_k_data_plus"]
        fields = args["fields"].split(",")
        row = dict.fromkeys(fields, "")
        row["code"] = args["code"]
        with patch.object(provider.db, "one", return_value={"code": row["code"]}):
            provider.validate_bar_response(endpoint, args, fields, [row])
        with patch.object(provider.db, "one", return_value=None), self.assertRaises(provider.SourceError):
            provider.validate_bar_response(endpoint, args, fields, [row])
        row["adjustflag"] = "3"
        provider.validate_bar_response(endpoint, args, fields, [row])
        row["adjustflag"] = "2"
        with self.assertRaises(provider.SourceError):
            provider.validate_bar_response(endpoint, args, fields, [row])

    def test_response_cannot_drop_or_duplicate_columns(self):
        endpoint = catalog.BY_METHOD["query_daily_history_k_ETF"]
        fields = catalog.ETF_FIELDS.split(",")
        for bad in [fields + ["turn"], [k for k in fields if k != "turn"]]:
            with self.assertRaises(provider.SourceError):
                provider.validate_bar_response(endpoint, {}, bad, [{"adjustflag": "3"}])

    def test_invalid_parameters_rejected_before_enqueue(self):
        bad = [
            ("query_profit_data", {"code": "sh.600000", "quarter": 5}),
            ("query_dividend_data", {"code": "sh.600000", "yearType": "Report"}),
            ("query_required_reserve_ratio_data", {"yearType": "operate"}),
            ("query_money_supply_data_year", {"start_date": "2024-01"}),
            ("query_money_supply_data_month", {"end_date": "2025-13"}),
            ("query_daily_adjust_factor", {"date": "2025-02-29"}),
            ("query_all_stock", {"day": "2026-1-01"}),
            ("query_trade_dates", {"start_date": "2026-02-01", "end_date": "2026-01-01"}),
        ]
        with patch.object(data.jobs, "submit_collection") as submit:
            for method, arguments in bad:
                with self.subTest(method=method), self.assertRaises(ValueError):
                    data.collect({}, start=date.today(), end=date.today(), codes=[],
                                 operations=[{"method": method, "arguments": arguments}])
            submit.assert_not_called()

    def test_index_minutes_rejected_for_both_forms(self):
        code = "sh.880001"
        with patch.object(provider.db, "rows", return_value=[{"code": code, "type": "2"}]):
            for ops in [[], [history(catalog.MINUTE_FIELDS, code=code, frequency="5")]]:
                with self.assertRaisesRegex(ValueError, "指数分钟"):
                    catalog.validate_operations(ops, [code], "5")

    def test_macro_schedule_keeps_only_updating_series(self):
        config = {"enabled": True, "codes": [], "periods": [], "minutes": []}
        day = "2020-01-02"
        with patch.object(scheduler.db, "one", return_value={"config": config, "day": day}), \
                patch.object(scheduler.db, "rows", return_value=[]), \
                patch.object(scheduler.db, "payloads", side_effect=[[{"calendar_date": day, "is_trading_day": "1"}], []]), \
                patch.object(scheduler, "bar_watermarks", return_value={(c, "d"): day for c in scheduler.INDEX_CODES}), \
                patch.object(scheduler, "enqueue_many"), patch.object(scheduler, "schedule_quality"), \
                patch.object(scheduler, "enqueue") as enqueue:
            scheduler.tick()
        macro = next(call.args[1] for call in enqueue.call_args_list if call.args[0].startswith("macro:"))
        self.assertEqual({op["method"] for op in macro}, {"query_required_reserve_ratio_data",
                                                          "query_money_supply_data_month", "query_money_supply_data_year"})
