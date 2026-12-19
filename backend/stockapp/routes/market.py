from datetime import date
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Depends

from ..screening import MarketFilter, search
from ..services import market as market_svc
from .models import SavedFilterRequest

router = APIRouter(tags=["market"])


@router.get("/instruments")
def instruments(filters: MarketFilter = Depends(), page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=200)):
    return search(filters, page, size)


@router.get("/filters")
def saved_filters():
    return market_svc.list_filters()


@router.get("/filters/{filter_id}/export")
def export_filter(filter_id: UUID):
    return market_svc.export_filter(filter_id)


@router.post("/filters")
def save_filter(request: SavedFilterRequest):
    return market_svc.save_filter(request.name, request.config)


@router.delete("/filters/{filter_id}")
def delete_filter(filter_id: UUID):
    return market_svc.delete_filter(filter_id)


@router.get("/instruments/{code}")
def instrument_detail(code: str):
    return market_svc.instrument_detail(code)


@router.get("/bars/{code}")
def bars(
    code: str,
    start: date = date(2023, 1, 1),
    end: date | None = None,
    frequency: str = "d",
    adjustment: Literal["raw", "forward", "backward"] = "raw",
    limit: int = Query(5000, ge=1, le=20000),
    version: int | None = Query(None, ge=0),
    al001_red_exit: Literal["pink", "pink_or_green"] | None = None,
    al001_formula: Literal["legacy", "reconstructed"] | None = None,
    rvc001_red_exit: Literal["pink", "pink_or_green"] | None = None,
    rvc001_formula: Literal["legacy", "reconstructed"] | None = None,
    compact: bool = False,
    continuous: bool = True,
):
    from stockapp import api as api_mod

    if frequency not in {"d", "w", "m", "5", "15", "30", "60"}:
        raise ValueError("不支持的频率")
    end = end if end is not None else api_mod.datetime.now(ZoneInfo("Asia/Shanghai")).date()
    # Prefer AL001 query params; former rvc001_* names remain accepted aliases.
    red_exit = al001_red_exit or rvc001_red_exit or "pink_or_green"
    formula = al001_formula or rvc001_formula or "reconstructed"
    if start > end:
        raise ValueError("起始日期不得晚于截止日期")
    result = api_mod.chart(code, frequency, str(start), str(end), adjustment, limit, version, red_exit, formula, continuous=continuous)
    if compact:
        fields = {"code", "date", "time", "open", "high", "low", "close", "volume", "ma10", "ma30", "macd", "dif", "dea",
                  "peTTM", "pbMRQ", "psTTM", "pcfNcfTTM", "al001", "display_scale"}
        return {**result, "data": [{k: v for k, v in bar.items() if k in fields} for bar in result["data"]]}
    return result


@router.post("/watchlist/{code}")
def watch_add(code: str):
    return market_svc.watch_add(code)


@router.delete("/watchlist/{code}")
def watch_remove(code: str):
    return market_svc.watch_remove(code)
