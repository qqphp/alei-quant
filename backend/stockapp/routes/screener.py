# -*- coding: utf-8 -*-
from typing import Literal

from fastapi import APIRouter, Query

from ..services import screener as screener_svc

router = APIRouter(tags=["screener"])


@router.get("/screener/{rule_id}/run")
def run_screener(
    rule_id: str,
    signal_lookback: int = Query(5, ge=1, le=20),
    exchange: Literal["", "sh", "sz"] = Query(""),
    require_mild: bool = Query(
        True,
        description="优先要求买点量不超过前期均量的 1.5 倍；无匹配时仍会放宽为仅 2x 地量并标注 mild=false",
    ),
    limit: int | None = Query(None, ge=1, le=6000, description="可选：缩小扫描证券数量，便于调试"),
    align_mode: Literal["strict", "soft"] | None = Query(
        None,
        description="多周期 MACD 对齐：strict=三周期金叉 bar 同周同月；soft=允许周/月金叉最多提前 1 根且仍多头",
    ),
):
    return screener_svc.run_screener(
        rule_id,
        signal_lookback=signal_lookback,
        exchange=exchange or None,
        require_mild=require_mild,
        limit=limit,
        align_mode=align_mode,
    )


@router.post("/screener/run")
def run_screener_post(
    rule_id: str = Query(...),
    signal_lookback: int = Query(5, ge=1, le=20),
    exchange: Literal["", "sh", "sz"] = Query(""),
    require_mild: bool = Query(True),
    limit: int | None = Query(None, ge=1, le=6000),
    align_mode: Literal["strict", "soft"] | None = Query(None),
):
    return screener_svc.run_screener(
        rule_id,
        signal_lookback=signal_lookback,
        exchange=exchange or None,
        require_mild=require_mild,
        limit=limit,
        align_mode=align_mode,
    )
