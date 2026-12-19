from decimal import Decimal, InvalidOperation
from bisect import bisect_right
from datetime import date, datetime, timedelta, time
from zoneinfo import ZoneInfo

from . import db
from .code_changes import CHANGE, CODES, published_markers, series_rows
from .al001 import ema, attach_signals, attach_chart_indicator
from .al001_legacy import attach_chart_indicator as attach_legacy_indicator


def ready_at(day, frequency):
    day = date.fromisoformat(day)
    clock = time(17, 30)
    if frequency in {"5", "15", "30", "60"}:
        clock = time(20)
    elif frequency == "w":
        day += timedelta(days=(5-day.weekday()) % 7)
    elif frequency == "m":
        day = (day.replace(day=28)+timedelta(days=4)).replace(day=1)
    return datetime.combine(day, clock, ZoneInfo("Asia/Shanghai"))


def price_series(code, frequency="d", version=None, end=None, *, continuous=True):
    boundary = end + "T23:59:59.999" if end and frequency in {"5", "15", "30", "60"} else end
    source = (series_rows if continuous else db.payloads)("bars:" + frequency, code=code, version=version, end=boundary)
    scale, previous_close, output = 1.0, None, []
    ema3 = ema8 = None
    for row in source:
        bar = dict(row)
        for key in ("open", "high", "low", "close", "preclose", "volume", "amount", "pctChg", "turn", "peTTM", "pbMRQ", "psTTM", "pcfNcfTTM"):
            bar[key] = float(row[key]) if row.get(key) not in (None, "") else None
        # 涨跌幅复权：基准为指定版本中最早一根行情，之后只使用已结束 bar 的前收盘参考价。
        if frequency == "d" and previous_close and bar["preclose"]:
            scale *= previous_close / bar["preclose"]
        bar["signal_close"] = bar["close"] * scale
        bar["signal_scale"] = scale
        ema3 = ema(ema3, bar["signal_close"], 3)
        ema8 = ema(ema8, bar["signal_close"], 8)
        bar.update(signal_ema3=ema3, signal_ema8=ema8)
        previous_close = bar["close"]
        output.append(bar)
    attach_signals(output)
    return output


def chart(code, frequency, start, end, adjustment, limit=10000, version=None,
          al001_red_exit="pink_or_green", al001_formula="reconstructed",
          *, rvc001_red_exit=None, rvc001_formula=None, continuous=True):
    # Legacy query aliases: map former RVC001 names onto AL001 internals only.
    if rvc001_red_exit is not None:
        al001_red_exit = rvc001_red_exit
    if rvc001_formula is not None:
        al001_formula = rvc001_formula
    version = db.latest_version() if version is None else version
    linked = continuous and code in CODES
    data = price_series(code, frequency, version=version, end=end, continuous=continuous)
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    not_ready = sum(start <= b["date"] <= end and ready_at(b["date"], frequency) > now for b in data)
    data = [b for b in data if ready_at(b["date"], frequency) <= now]
    if adjustment != "raw" and frequency != "d":
        raise ValueError("其它周期的复权因子对齐尚待验证，目前支持原始行情")
    indicator_normalization = data[-1]["signal_scale"] if data and frequency == "d" else 1
    if al001_formula == "legacy":
        attach_legacy_indicator(data, start, al001_red_exit)
    else:
        attach_chart_indicator(data, start, al001_red_exit, indicator_normalization)
    factor_version, factors, factor_dates = None, [], []
    if data and adjustment != "raw" and not linked:
        coverage = db.one("SELECT id FROM data_batches WHERE method='query_adjust_factor' AND status='published' AND id<=%s "
                          "AND arguments->>'code'=%s AND arguments->>'start_date'<=%s AND arguments->>'end_date'>=%s "
                          "ORDER BY id DESC LIMIT 1", (version, code, data[0]["date"], data[-1]["date"]))
        if coverage:
            candidates = db.payloads("factors", code=code, version=coverage["id"])
            if candidates and candidates[0]["dividOperateDate"] <= data[0]["date"]:
                factor_field = "foreAdjustFactor" if adjustment == "forward" else "backAdjustFactor"
                try:
                    invalid = any(not Decimal(row[factor_field]).is_finite() or Decimal(row[factor_field]) <= 0 for row in candidates)
                except (InvalidOperation, KeyError, TypeError):
                    invalid = True
                if invalid:
                    raise ValueError("复权因子非正或非有限值，请检查来源批次")
                factor_version, factors = coverage["id"], candidates
                factor_dates = [row["dividOperateDate"] for row in factors]
    normalization = data[-1]["signal_scale"] if data and adjustment == "forward" else 1
    for bar in data:
        bar.pop("signal_al001", None)
        # Legacy alias: prefer al001; keep rvc001 mirror for old clients/reports.
        bar["rvc001"] = bar.get("al001")
        if factors:
            factor = float(factors[bisect_right(factor_dates, bar["date"]) - 1][factor_field])
        else:
            factor = bar["signal_scale"] / normalization if adjustment != "raw" else 1
        bar["display_scale"] = factor
        for field in ("open", "high", "low", "close"):
            bar[field] *= factor
    closes = [b["close"] for b in data]
    ema12 = ema26 = dea = None
    for i, bar in enumerate(data):
        close = closes[i]
        for size in (5, 10, 20, 30, 60):
            bar["ma" + str(size)] = sum(closes[i-size+1:i+1]) / size if i + 1 >= size else None
        ema12 = close if ema12 is None else ema12 * 11/13 + close * 2/13
        ema26 = close if ema26 is None else ema26 * 25/27 + close * 2/27
        dif = ema12 - ema26
        dea = dif if dea is None else dea * 8/10 + dif * 2/10
        bar.update(dif=dif, dea=dea, macd=2 * (dif - dea))
    selected = [b for b in data if start <= b["date"] <= end]
    if factors:
        price_note = "官方累积因子展示：逐日原始 OHLC × 最近已生效因子；前复权沿用该来源批次的最新归一，可能包含所选区间之后的事件，仅供展示；后复权沿用官方上市基准。"
    elif adjustment != "raw":
        price_note = "因子区间覆盖不足，显示涨跌幅连续序列：后复权以最早已入库行情为基准，前复权按所选结束日归一；绝对价格不等同官方复权返回。"
    else:
        price_note = "未复权原始价格。"
    markers = published_markers(CODES[0], start, end, version) if frequency == "d" and (linked or code == CODES[0]) else []
    if linked:
        price_note += f" {CHANGE['effective_date']} 起 {CODES[0]} 变更为 {CODES[1]}，按生效日拼接，两段不重复计价。"
    elif markers:
        price_note += " 旧代码停用标记已保留，当前按原代码展示。"
    al001_note = (("AL001 新公式：MA5 / 变形振幅8日通道；日线信号使用连续价，副图按结束日最后已完成行情归一为前复权价格，不随主图复权切换。" if frequency == "d" else
                  "AL001 新公式：MA5 / 变形振幅8日通道，使用本周期原始价格；回测仅支持日线。") +
                 "红/绿箭头为公式多空转折；实际成交日期和价格按报告冻结的成交模式展示。"
                 if al001_formula == "reconstructed" else
                ("AL001 旧公式：日线使用平台连续信号价格，与阿雷红变/绿变策略一致，不随主图复权切换。" if frequency == "d" else
                 "AL001 旧公式：使用本周期原始信号价格；阿雷红变/绿变回测策略仅支持日线。") +
                ("红变出场：首次粉K或绿K；绿变出场：首次绿K。" if al001_red_exit == "pink_or_green" else
                 "旧版红变出场：首次粉K；绿变出场：首次绿K。") +
                "红箭头为金叉，粉/绿箭头为区间起点空仓后两套规则的出场信号，小标记为原公式死叉；信号不表示已经成交。")
    # Compatibility mirrors for frozen clients/reports that still read rvc001_* keys.
    al001_anchor = data[-1]["date"] if data and frequency == "d" and al001_formula == "reconstructed" else None
    rvc001_note = al001_note.replace("AL001 新公式", "RVC001 新公式").replace("AL001 旧公式", "RVC001")
    return {"code": code, "frequency": frequency, "adjustment": adjustment, "code_change": CHANGE if linked else None,
            "total": len(selected), "data": selected[-limit:], "truncated": len(selected) > limit,
            "not_ready": not_ready, "non_price_markers": markers,
            "adjustment_source": "official_factors" if factors else "raw" if adjustment == "raw" else "continuous",
            "factor_version": factor_version, "price_note": price_note,
            "al001_formula": al001_formula,
            "al001_anchor_date": al001_anchor,
            "al001_red_exit": al001_red_exit,
            "al001_note": al001_note,
            "rvc001_formula": al001_formula,
            "rvc001_anchor_date": al001_anchor,
            "rvc001_red_exit": al001_red_exit,
            "rvc001_note": rvc001_note,
            "algorithm": price_note + " MACD 12/26/9，柱线为 2*(DIF-DEA)",
            "version": version}

