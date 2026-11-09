"""现金账本；固定历史输入，成交时点按运行清单冻结。

对外入口仍从本模块导出，内部实现拆到 engine_fees / engine_metrics / engine_lifecycle / engine_core。
"""
from copy import deepcopy
from datetime import date, datetime, time
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import random
from uuid import uuid4
from zoneinfo import ZoneInfo

import numpy as np

from . import db, jobs, plugins
from .market import price_series, ready_at
from .period_signals import PeriodSignals
from .minute_bars import MinuteBars, FREQUENCIES as MINUTE_FREQUENCIES
from .fundamentals import load_financial, visible_financial, availability
from .universe_input import HistoricalUniverse, NOTE as UNIVERSE_NOTE
from .corporate_actions import merge_dividends, reference_cash, VERIFIED_REFERENCES, verify_reference_documents
from .asset_rules import rules_for, supplemental_actions, growth_documents, floor_quantity, quantity_error, ipo_unlimited_days, price_bounds
from .config import ROOT

from .engine_fees import ENGINE_VERSION, D, cents, fee
from .engine_metrics import metrics
from .engine_lifecycle import manifest, freeze, persist_run, submit_backtest, replay
from .engine_core import backtest

__all__ = [
    "ENGINE_VERSION", "D", "cents", "fee", "metrics",
    "manifest", "freeze", "persist_run", "submit_backtest", "replay", "backtest",
]
