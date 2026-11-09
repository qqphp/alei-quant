"""回测绩效指标。"""
import numpy as np


def metrics(equity, trades, initial, risk_free):
    values = np.array([float(e["nav"]) for e in equity], dtype=float)
    sampled = np.concatenate(([float(initial)], values))
    returns = sampled[1:] / sampled[:-1] - 1
    days = len(values)
    years = days / 252
    total = float(values[-1] / float(initial) - 1)
    annual = float((values[-1] / float(initial)) ** (1 / years) - 1) if years > 0 else None
    volatility = float(np.std(returns, ddof=1) * np.sqrt(252)) if days > 1 else None
    sharpe = float((np.mean(returns) - risk_free / 252) / np.std(returns, ddof=1) * np.sqrt(252)) if days > 1 and np.std(returns, ddof=1) > 0 else None
    peak = np.maximum.accumulate(sampled)
    drawdowns = sampled / peak - 1
    benchmark_return = float(equity[-1]["benchmark"] - 1)
    undefined = []
    if not trades:
        undefined.append("区间内没有成交；净值仍包括持仓估值和现金权益，不能据此解释为交易策略有效")
    if volatility is None:
        undefined.append("交易日样本少于两个，波动率和 Sharpe 未定义")
    elif sharpe is None:
        undefined.append("日收益样本标准差为零，Sharpe 未定义")
    return {"total_return": total, "annual_return": annual, "max_drawdown": float(-np.min(drawdowns)),
            "benchmark_return": benchmark_return, "excess_return": total-benchmark_return,
            "excess_method": "策略区间总收益减价格指数区间总收益；百分点差，不是相对净值比或 alpha",
            "notes": undefined,
            "volatility": volatility, "sharpe": sharpe, "trade_count": len(trades),
            "fees": sum(float(t["fees"]["total"]) for t in trades),
            "turnover": sum(float(t["notional"]) for t in trades) / float(np.mean(values)),
            "risk_free": risk_free, "annualization": "252 个交易日；日末净值、样本标准差；换手=双向成交额/平均净资产"}

