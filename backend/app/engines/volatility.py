"""IV rank / percentile from our own daily snapshots, with a historical-volatility fallback.

Free data sources don't provide implied-volatility history, so we record ATM IV daily and
build our own. Until enough history exists, rank falls back to 20-day historical
volatility over the past year, and says so.
"""

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from app.engines import indicators as ind

# Roughly three months of trading days before an IV rank is considered meaningful.
MIN_IV_HISTORY = 60


@dataclass
class VolRank:
    symbol: str
    current_iv: float | None
    hv20: float | None
    # 0-100: where the current value sits between the 1-year low and high.
    rank: float | None
    # 0-100: % of the past year's days with a lower value.
    percentile: float | None
    source: Literal["iv", "hv_proxy", "none"]
    history_days: int


def rank_and_percentile(history: pd.Series, current: float) -> tuple[float, float]:
    lo, hi = float(history.min()), float(history.max())
    rank = 100 * (current - lo) / (hi - lo) if hi > lo else 50.0
    return max(0.0, min(100.0, rank)), ind.percentile_rank(history, current)


def vol_rank(symbol: str, iv_history: pd.Series, close: pd.Series | None) -> VolRank:
    """`iv_history`: ATM IV snapshots (decimal) indexed by date, newest last."""
    iv_history = iv_history.dropna().iloc[-ind.TRADING_DAYS :]
    current_iv = float(iv_history.iloc[-1]) if len(iv_history) else None

    hv_series = ind.historical_volatility(close).dropna() if close is not None else pd.Series(dtype=float)
    hv20 = float(hv_series.iloc[-1]) if len(hv_series) else None

    if current_iv is not None and len(iv_history) >= MIN_IV_HISTORY:
        rank, pct = rank_and_percentile(iv_history, current_iv)
        return VolRank(symbol, current_iv, hv20, rank, pct, "iv", len(iv_history))
    if hv20 is not None:
        rank, pct = rank_and_percentile(hv_series.iloc[-ind.TRADING_DAYS :], hv20)
        return VolRank(symbol, current_iv, hv20, rank, pct, "hv_proxy", len(iv_history))
    return VolRank(symbol, current_iv, hv20, None, None, "none", len(iv_history))
