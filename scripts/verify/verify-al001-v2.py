"""真实本地行情：新版公式、两套回测、冻结重算及旧报告兼容验收。"""
from copy import deepcopy
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, build_opener
from zoneinfo import ZoneInfo

import pandas as pd

from stockapp import db, plugins
from stockapp.config import ROOT, settings
from stockapp.market import price_series

BASE = f"http://127.0.0.1:{settings().api_port}/api"
OPENER = build_opener(ProxyHandler({}))
RECEIPT = ROOT / "runtime/rvc001-v2-runs.json"
START, END, CODE = "2026-07-01", "2026-10-16", "sh.603833"
TARGETS = {"2026-07-29": [33.11, 31.48, 33.92, 30.67],
           "2026-07-30": [33.90, 32.18, 34.75, 31.33],
           "2026-07-31": [34.64, 32.97, 35.47, 32.13],
           "2026-10-15": [31.33, 30.27, 31.86, 29.74],
           "2026-10-16": [31.34, 30.26, 31.89, 29.71]}


def api(path, body=None, method=None):
    request = Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                      method=method, headers={"Content-Type": "application/json", "X-Stock-Local": "1"})
    with OPENER.open(request, timeout=120) as response:
        return json.load(response)


def save(state):
    RECEIPT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def wait(run_id):
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        row = db.one("SELECT status,error FROM jobs WHERE id=%s", (run_id,))
        if row["status"] in {"completed", "failed", "cancelled", "interrupted"}:
            assert row["status"] == "completed", row
            return api(f"/backtests/{run_id}")
        time.sleep(1)
    raise TimeoutError(run_id)


def chart(code, version, **options):
    params = {"start": START, "end": END, "frequency": "d", "adjustment": "raw", "version": version,
              "limit": 20000, **options}
    return api(f"/bars/{code}?" + urlencode(params))


def main():
    if RECEIPT.exists():
        state = json.loads(RECEIPT.read_text("utf-8"))
    else:
        state = {"runs": {}, "replays": {}, "legacy_replays": {}}
    models = {}
    for strategy_id in ("alei_red_change", "alei_green_change"):
        models[strategy_id] = api("/strategies/install", {"path": str(ROOT / "strategies" / strategy_id)})
    for model in api("/strategies"):
        if model["id"] in models:
            enabled = model["version"] == "2.0.0" and model["digest"] == models[model["id"]]["digest"]
            if model["enabled"] != enabled:
                api(f"/strategies/{model['id']}/{model['version']}/{model['digest']}?enabled={str(enabled).lower()}", method="PATCH")
    for strategy_id, model in models.items():
        if strategy_id not in state["runs"]:
            config = {"strategy_id": strategy_id, "strategy_version": model["version"], "strategy_digest": model["digest"],
                      "codes": [CODE], "start": START, "end": END, "parameters": {"exposure": .95}}
            state["runs"][strategy_id] = api("/backtests", config)["job_id"]
            save(state)
    originals = {key: wait(run_id) for key, run_id in state["runs"].items()}
    for key, report in originals.items():
        assert report["manifest"]["engine_version"] == "cash-ledger-0.14.0"
        assert report["manifest"]["rvc001_formula"] == "reconstructed"
        assert report["manifest"]["strategy"]["digest"] == models[key]["digest"]
        if key not in state["replays"]:
            state["replays"][key] = api(f"/backtests/{report['id']}/replay", {})["job_id"]
            save(state)
    old = json.loads((ROOT / "runtime/rvc001-v1.1-runs.json").read_text("utf-8"))
    legacy_ids = {**{f"v1.1-{k}": v for k, v in old["runs"].items()},
                  **{f"v1.0-{k}": v for k, v in old["old_rvc_originals"].items()}, "classic": old["classic_original"]}
    for key, run_id in legacy_ids.items():
        if key not in state["legacy_replays"]:
            state["legacy_replays"][key] = api(f"/backtests/{run_id}/replay", {})["job_id"]
            save(state)
    print(json.dumps({"new_runs": state["runs"], "legacy_replays": state["legacy_replays"]}), flush=True)
    version = next(iter(originals.values()))["manifest"]["data_version"]
    assert all(r["manifest"]["data_version"] == version for r in originals.values())
    values = chart(CODE, version)
    by_date = {b["date"]: b for b in values["data"]}
    for day, expected in TARGETS.items():
        assert [round(by_date[day]["rvc001"][f], 2) for f in ("up", "down", "up1", "down1")] == expected
    assert values["rvc001_anchor_date"] == END
    history = price_series(CODE, version=version, end=END)
    frame = pd.DataFrame(history).set_index("date")
    ko = (frame.open.shift() * frame.signal_scale.shift() + frame.signal_close.shift()) / 2
    kh = pd.concat([frame.high * frame.signal_scale, ko], axis=1).max(axis=1)
    kl = pd.concat([frame.low * frame.signal_scale, ko], axis=1).min(axis=1)
    expected_mid = frame.signal_close.rolling(5).mean()
    expected_width = (kh - kl).rolling(8).mean() / 2
    scale = frame.signal_scale.iloc[-1]
    bullish = False
    for day, bar in frame.iterrows():
        previous = bullish
        if bar.signal_close > expected_mid[day] + expected_width[day]:
            bullish = True
        elif bar.signal_close < expected_mid[day] - expected_width[day]:
            bullish = False
        if day >= START:
            value = by_date[day]["rvc001"]
            assert abs(value["mid"] - expected_mid[day] / scale) < 1e-10
            assert abs(value["width"] - expected_width[day] / scale) < 1e-10
            assert value["buy"] == (bullish and not previous)
            assert value["sell"] == (previous and not bullish)
            color = ("red" if bar.signal_close >= ko[day] else "pink") if bullish else ("blue" if bar.signal_close >= ko[day] else "green")
            assert value["state"] == color
    screenshot = json.loads((ROOT / "runtime/rvc001-603833-candles.json").read_text("utf-8"))
    color_names = {(255, 0, 0): "red", (255, 128, 255): "pink", (0, 128, 255): "blue", (0, 255, 0): "green"}
    assert len(values["data"]) == len(screenshot) == 72
    for sample, bar in zip(screenshot, values["data"]):
        assert bar["rvc001"]["state"] == color_names[tuple(sample["color"])]
    for adjustment in ("forward", "backward"):
        assert [b["rvc001"] for b in chart(CODE, version, adjustment=adjustment)["data"]] == [b["rvc001"] for b in values["data"]]
    assert chart(CODE, version, limit=20)["data"] == values["data"][-20:]
    for bar in chart(CODE, version, start="2026-08-01")["data"]:
        for field in ("open", "close", "high", "low", "mid", "width", "up", "down", "up1", "down1", "state", "bullish", "buy", "sell"):
            assert bar["rvc001"][field] == by_date[bar["date"]]["rvc001"][field]

    calendar = [b["date"] for b in values["data"]]
    next_day = dict(zip(calendar, calendar[1:]))
    reports = []
    for key, report in originals.items():
        replay = wait(state["replays"][key])
        assert report["manifest"] == replay["manifest"] and report["result"] == replay["result"]
        assert api(f"/backtests/{report['id']}/export")["result"] == report["result"]
        expected_orders, target = set(), 0
        exit_states = ("pink", "green") if key == "alei_red_change" else ("green",)
        for bar in values["data"]:
            signal, before = bar["rvc001"], target
            target = (0 if signal["state"] in exit_states else before) if before else (.95 if signal["buy"] else 0)
            if target != before:
                expected_orders.add((bar["date"], "buy" if target else "sell"))
        actual = {(o["signal_date"], o["side"]) for o in report["result"]["orders"]}
        assert actual == expected_orders, (key, actual, expected_orders)
        for order in report["result"]["orders"]:
            if order["execution_date"]:
                assert order["execution_date"] == next_day[order["signal_date"]]
        archive = report["manifest"]["engine_source"]
        assert plugins.digest_directory(Path(archive["package"]) / "stockapp") == archive["digest"]
        reports.append({"strategy": key, "run_id": report["id"], "replay_id": replay["id"],
                        "trades": len(report["result"]["trades"]), "orders": len(actual),
                        "metrics": report["result"]["metrics"], "signals_and_execution_matched": True,
                        "frozen_replay_and_export_equal": True})

    legacy_cases = []
    for key, run_id in legacy_ids.items():
        report, replay = api(f"/backtests/{run_id}"), wait(state["legacy_replays"][key])
        assert report["manifest"] == replay["manifest"] and report["result"] == replay["result"]
        compared = 0
        module_path = Path(report["manifest"]["engine_source"]["package"]) / "stockapp/rvc001.py"
        if key != "classic":
            spec = importlib.util.spec_from_file_location("frozen_legacy_rvc", module_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            cfg = report["manifest"]["config"]
            mode = "pink" if report["manifest"]["engine_version"] == "cash-ledger-0.13.0" else "pink_or_green"
            for code in cfg["codes"]:
                bars = deepcopy(price_series(code, version=report["manifest"]["data_version"], end=cfg["end"]))
                if mode == "pink":
                    module.attach_chart_indicator(bars, cfg["start"])
                else:
                    module.attach_chart_indicator(bars, cfg["start"], mode)
                expected = {b["date"]: b["rvc001"] for b in bars if cfg["start"] <= b["date"] <= cfg["end"]}
                actual = chart(code, report["manifest"]["data_version"], start=cfg["start"], end=cfg["end"], rvc001_formula="legacy", rvc001_red_exit=mode)
                for bar in actual["data"]:
                    before, current = expected[bar["date"]], bar["rvc001"]
                    assert all(current[field] == value for field, value in before.items())
                    # 0.13.1早已为0.13.0图表补充red_exit；其旧pink模式语义不变。
                    assert current.keys() - before.keys() <= {"red_exit"}
                    if "red_exit" not in before:
                        assert current["red_exit"] == before["pink_exit"]
                compared += len(actual["data"])
        legacy_cases.append({"key": key, "run_id": run_id, "replay_id": replay["id"],
                             "manifest_and_result_equal": True, "legacy_chart_bars_matched": compared})

    (ROOT / "runtime/rvc001-v2-chart-inputs.json").write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    proof = {"checked_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "data_version": version,
             "code": CODE, "start": START, "end": END, "target_values_matched": 20,
             "screenshot_colors_matched": 72, "independent_pandas_reference_equal": True,
             "anchor_date": values["rvc001_anchor_date"], "window_and_main_adjustment_invariant": True,
             "engine_version": "cash-ledger-0.14.0", "strategy_version": "2.0.0", "reports": reports,
             "legacy": legacy_cases, "models": models,
             "formula_sha256": hashlib.sha256((ROOT / "docs/research/al001-reconstructed.tdx.txt").read_bytes()).hexdigest()}
    (ROOT / "docs/verification-rvc001-v2.json").write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(proof, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
