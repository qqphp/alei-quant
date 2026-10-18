"""复核用户截图的候选公式；只读取行情快照，不修改回测与数据库。"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


TARGETS = {
    "2026-07-29": [33.11, 31.48, 33.92, 30.67],
    "2026-07-30": [33.90, 32.18, 34.75, 31.33],
    "2026-07-31": [34.64, 32.97, 35.47, 32.13],
    "2026-10-15": [31.33, 30.27, 31.86, 29.74],
    "2026-10-16": [31.34, 30.26, 31.89, 29.71],
}
ORIGINAL = {
    "2026-07-29": [33.82, 31.21, 35.13, 29.90],
    "2026-10-15": [31.17, 29.88, 31.81, 29.24],
    "2026-10-16": [31.14, 30.12, 31.64, 29.62],
}
COLORS = {(255, 0, 0): "red", (255, 128, 255): "pink",
          (0, 128, 255): "blue", (0, 255, 0): "green"}


def tracks(mid, width):
    return pd.DataFrame({"UP": mid + width, "DOWN": mid - width,
                         "UP1": mid + 2 * width, "DOWN1": mid - 2 * width})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--image", type=Path)
    parser.add_argument("--output", type=Path, default=Path("docs/research/al001-603833-verification.json"))
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    raw = pd.DataFrame(snapshot["rows"]).set_index("date")
    fields = ["open", "high", "low", "close"]
    raw[fields] = raw[fields].astype(float)
    old = tracks(raw.close.ewm(span=10, adjust=False).mean(), raw.close.rolling(10).std(ddof=1))
    for day, values in ORIGINAL.items():
        assert [float(f"{x:.2f}") for x in old.loc[day]] == values, day

    # 官方已入库因子只覆盖其首个生效日之后；不为更早日期编造因子。
    factors = pd.DataFrame(snapshot["factors"]).set_index("dividOperateDate").sort_index()
    factor = factors.foreAdjustFactor.astype(float).reindex(raw.index, method="ffill")
    frame = raw.loc[factor.notna()].copy()
    frame[fields] = frame[fields].mul(factor.loc[frame.index], axis=0)
    ko = (frame.open.shift() + frame.close.shift()) / 2
    kh = pd.concat([frame.high, ko], axis=1).max(axis=1)
    kl = pd.concat([frame.low, ko], axis=1).min(axis=1)
    mid = frame.close.rolling(5).mean()
    width = (kh - kl).rolling(8).mean() / 2
    candidate = tracks(mid, width)
    bullish, previous, states, arrows = False, False, [], []
    for day in frame.index:
        if frame.close[day] > candidate.UP[day]:
            bullish = True
        elif frame.close[day] < candidate.DOWN[day]:
            bullish = False
        up_body = frame.close[day] >= ko[day]
        states.append(("red" if up_body else "pink") if bullish else ("blue" if up_body else "green"))
        if bullish != previous and day >= "2026-07-01":
            arrows.append({"date": day, "direction": "buy" if bullish else "sell"})
        previous = bullish

    cases = []
    for day, expected in TARGETS.items():
        actual = [float(f"{x:.2f}") for x in candidate.loc[day]]
        assert actual == expected, (day, actual, expected)
        cases.append({"date": day, "mid": float(mid[day]), "width": float(width[day]),
                      "actual": actual, "expected": expected, "matched": True})
    result = {"code": snapshot["code"], "data_version": snapshot["version"],
              "raw_source_count": len(raw), "raw_source_first": raw.index[0],
              "raw_source_last": raw.index[-1], "price_basis": "stored official forward-adjustment factors",
              "snapshot_sha256": hashlib.sha256(args.snapshot.read_bytes()).hexdigest(),
              "track_order": list(candidate.columns), "cases": cases,
              "original_three_dates_matched": True, "arrows": arrows,
              "tdx_client_compiled": False}

    if args.image:
        from PIL import Image

        screenshot = Image.open(args.image).convert("RGB")
        assert screenshot.size == (2511, 1231), "需要用户提供的原尺寸截图"
        pixels = screenshot.load()
        sampled, color_matches = [], 0
        for i in range(72):
            x, day = 77 + 30 * i, frame.index[-72 + i]
            counts = {color: sum(pixels[x + 2, y] == color for y in range(867, 1208)) for color in COLORS}
            color = max(counts, key=counts.get)
            assert counts[color] > 0
            assert COLORS[color] == states[-72 + i], (day, COLORS[color], states[-72 + i])
            color_matches += 1
            # 十字线覆盖最后一根中心；取旁边一列，最多引入1列栅格误差。
            track_x = x - 1 if i == 71 else x
            ys = [y for y in range(867, 1208) if pixels[track_x, y] == (128, 128, 128)]
            if len(ys) == 4:
                sampled.append((day, ys))
        indices = [day for day, _ in sampled]
        observed = np.array([ys for _, ys in sampled])
        slope, intercept = np.polyfit(mid.loc[indices], observed.mean(axis=1), 1)
        # 从上到下依次为UP1、UP、DOWN、DOWN1。
        predicted = intercept + slope * candidate.loc[indices, ["UP1", "UP", "DOWN", "DOWN1"]].to_numpy()
        residual = predicted - observed
        rms = float(np.sqrt(np.mean(residual ** 2)))
        assert len(sampled) == 70 and rms < 0.5, rms
        result["screenshot"] = {
            "sha256": hashlib.sha256(args.image.read_bytes()).hexdigest(),
            "size": list(screenshot.size), "colored_bars_matched": color_matches,
            "colored_bars_total": 72, "track_positions_sampled": len(sampled),
            "track_values_sampled": int(residual.size), "track_rms_pixels": rms,
            "track_max_abs_pixels": float(np.max(np.abs(residual))),
            "price_to_y_slope": float(slope), "price_to_y_intercept": float(intercept),
            "limitation": "像素为近似图形证据，不是额外精确报价；箭头核对日期，未拟合纵向留白。"}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
