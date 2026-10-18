"""MA5 / 变形振幅8日通道；完整前缀计算的信号与展示共用。"""
from collections import deque

from .al001_legacy import ema, next_target


def direction(previous, close, up, down):
    if up is not None and close > up:
        return True
    if down is not None and close < down:
        return False
    return previous


def candle_state(bullish, close, opening):
    if opening is None:
        return None
    if bullish:
        return "red" if close >= opening else "pink"
    return "blue" if close >= opening else "green"


def attach_signals(bars):
    closes, ranges = deque(maxlen=5), deque(maxlen=8)
    previous_open = previous_close = None
    bullish = False
    for bar in bars:
        close, scale = bar["signal_close"], bar["signal_scale"]
        opening = (previous_open + previous_close) / 2 if previous_close is not None else None
        high = max(bar["high"] * scale, opening) if opening is not None else None
        low = min(bar["low"] * scale, opening) if opening is not None else None
        closes.append(close)
        if high is not None:
            ranges.append(high - low)
        mid = sum(closes) / 5 if len(closes) == 5 else None
        width = sum(ranges) / 16 if len(ranges) == 8 else None
        up = mid + width if width is not None else None
        down = mid - width if width is not None else None
        previous_bullish = bullish
        bullish = direction(bullish, close, up, down)
        sell = previous_bullish and not bullish
        bar["signal_al001"] = {
            "formula": "reconstructed", "open": opening, "close": close, "high": high, "low": low,
            "mid": mid, "width": width, "up": up, "down": down,
            "up1": mid + 2 * width if width is not None else None,
            "down1": mid - 2 * width if width is not None else None,
            "bullish": bullish, "state": candle_state(bullish, close, opening),
            "buy": bullish and not previous_bullish, "sell": sell, "down_cross": sell,
            "fast": None, "slow": None, "sd": None,
        }
        previous_open, previous_close = bar["open"] * scale, close


def strategy_targets(context, exposure, exit_state):
    allocation = exposure / len(context["codes"])
    weights = {}
    for code in context["codes"]:
        bars = context["history"][code]
        if len(bars) < 9 or bars[-1]["signal_al001"]["width"] is None:
            raise ValueError(f"{code} 的 AL001 指标预热数据不足")
        weights[code] = next_target(context["targets"].get(code, 0), bars[-1]["signal_al001"],
                                    exit_state, allocation)
    return weights


def attach_chart_indicator(bars, start, red_exit_mode="pink_or_green", normalization=1):
    red_states = ("pink", "green") if red_exit_mode == "pink_or_green" else ("pink",)
    red_target = green_target = 0
    for bar in bars:
        signal = bar["signal_al001"]
        red_exit = green_exit = False
        if bar["date"] >= start:
            red_exit = red_target > 0 and signal["state"] in red_states
            green_exit = green_target > 0 and signal["state"] == "green"
            red_target = next_target(red_target, signal, red_states, 1)
            green_target = next_target(green_target, signal, "green", 1)
        value = dict(signal)
        for field in ("open", "close", "high", "low", "mid", "width", "up", "down", "up1", "down1"):
            if value[field] is not None:
                value[field] /= normalization
        value.update(red_exit=red_exit, pink_exit=red_exit and signal["state"] == "pink", green_exit=green_exit)
        bar["al001"] = value
