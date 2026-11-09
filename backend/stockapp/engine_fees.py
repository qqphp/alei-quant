"""费用与金额量化。"""
from decimal import Decimal, ROUND_HALF_UP

ENGINE_VERSION = "cash-ledger-0.15.0"
D = lambda value: Decimal(str(value))


def cents(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def fee(notional, side, day, config, rule=None):
    commission = cents(max(D(config["minimum_commission"]), notional * D(config["commission_rate"])))
    etf = rule and rule["kind"] == "etf"
    stamp = cents(notional * (D("0.0005") if day >= "2023-08-28" else D("0.001"))) if side == "sell" and not etf else D(0)
    transfer = cents(notional * D(0 if etf else config["transfer_rate"]))
    return {"commission": commission, "stamp": stamp, "transfer": transfer, "total": commission + stamp + transfer}

