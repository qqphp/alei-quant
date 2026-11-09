"""API request / body models."""
from datetime import date
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ..screening import MarketFilter


class CollectRequest(BaseModel):
    codes: list[str] = Field(default_factory=list, max_length=10000)
    start: date = date(2023, 1, 1)
    end: date = Field(default_factory=date.today)
    frequency: Literal["d", "w", "m", "5", "15", "30", "60"] = "d"
    operations: list[dict] = Field(default_factory=list, max_length=45000)

    @field_validator("codes")
    @classmethod
    def valid_codes(cls, codes):
        if any(not re.fullmatch(r"(sh|sz)\.\d{6}", c) for c in codes):
            raise ValueError("代码格式示例：sh.600000")
        return list(dict.fromkeys(codes))


class BacktestRequest(BaseModel):
    strategy_id: str
    strategy_version: str
    strategy_digest: str
    codes: list[str] = Field(min_length=1, max_length=500)
    start: date
    end: date
    benchmark: str = "sh.000300"
    parameters: dict = Field(default_factory=dict)
    capital: float = Field(default=1000000, gt=0, le=1e12)
    commission_rate: float = Field(default=0.0003, ge=0, le=0.02)
    minimum_commission: float = Field(default=5, ge=0, le=10000)
    transfer_rate: float = Field(default=0.00001, ge=0, le=0.01)
    slippage: float = Field(default=0.0005, ge=0, le=0.1)
    participation: float = Field(default=0.05, gt=0, le=1)
    dividend_tax: float = Field(default=0.1, ge=0, le=0.2)
    risk_free: float = Field(default=0.02, ge=0, le=0.2)


class InstallRequest(BaseModel):
    path: str


class ResearchInterval(BaseModel):
    start: date
    end: date


class ExperimentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    config: BacktestRequest
    intervals: dict[Literal["train", "validation", "out_of_sample"], ResearchInterval]
    candidates: list[dict] = Field(min_length=1, max_length=20)


class ResearchChoice(BaseModel):
    candidate: int = Field(ge=0, lt=20)


class SyncRequest(BaseModel):
    enabled: bool = True
    codes: list[str] = Field(default_factory=list, max_length=100)
    periods: list[Literal["w", "m"]] = Field(default_factory=list)
    minutes: list[Literal["5", "15", "30", "60"]] = Field(default_factory=list)

    @field_validator("codes")
    @classmethod
    def valid_codes(cls, value):
        return CollectRequest.valid_codes(value)


class UniverseRange(BaseModel):
    start: date = date(2023, 1, 1)
    end: date


class HistoryRequest(UniverseRange):
    asset: Literal["stock", "etf"] = "stock"
    pool_mode: Literal["end_day", "historical"] = "end_day"


class SavedFilterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    config: MarketFilter


