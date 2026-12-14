import numpy as np
import pandas as pd
import pytest

from app.engines import indicators as ind

IDX = pd.bdate_range("2026-01-01", periods=10)


def s(values):
    return pd.Series(values, index=IDX[: len(values)], dtype=float)


def test_sma_and_ema():
    x = s([1, 2, 3, 4, 5])
    assert ind.sma(x, 3).tolist()[2:] == [2, 3, 4]
    assert np.isnan(ind.sma(x, 3).iloc[1])
    # EMA span 3 -> alpha 0.5, seeded with the first value.
    assert ind.ema(x, 3).iloc[-1] == pytest.approx(4.0625)


def test_rsi_extremes_and_balance():
    assert ind.rsi(s(range(1, 11)), 5).iloc[-1] == 100  # only gains
    assert ind.rsi(s(range(10, 0, -1)), 5).iloc[-1] == pytest.approx(0)  # only losses
    # Wilder smoothing with alternating equal moves settles near 50.
    alt = pd.Series([100 + (i % 2) for i in range(200)], dtype=float)
    assert ind.rsi(alt, 14).iloc[-1] == pytest.approx(50, abs=4)


def test_macd_flat_is_zero():
    m = ind.macd(pd.Series([50.0] * 60))
    assert m.iloc[-1].tolist() == pytest.approx([0, 0, 0])


def test_historical_volatility():
    steady = pd.Series(100 * np.exp(0.001 * np.arange(40)))
    assert ind.historical_volatility(steady).iloc[-1] == pytest.approx(0, abs=1e-12)
    # Alternating +1%/-1% log returns: sample std over 20 days is 0.01 * sqrt(20/19).
    zigzag = pd.Series(100 * np.exp(0.01 * (np.arange(41) % 2)))
    assert ind.historical_volatility(zigzag).iloc[-1] == pytest.approx(
        0.01 * (20 / 19) ** 0.5 * 252**0.5, rel=1e-6
    )


def test_drawdown_and_slope():
    x = s([100, 120, 90, 120, 130])
    assert ind.drawdown(x).tolist() == pytest.approx([0, 0, -0.25, 0, 0])
    assert ind.slope_pct(x, 2).iloc[-1] == pytest.approx(130 / 90 - 1)


def test_monthly_sma_uses_month_end_closes():
    idx = pd.bdate_range("2025-01-01", "2025-12-31")
    close = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    m10 = ind.monthly_sma(close, 10)
    month_ends = close.resample("ME").last()
    assert m10.iloc[-1] == pytest.approx(month_ends.iloc[-10:].mean())
    assert np.isnan(m10.loc["2025-05-15"])  # fewer than 10 month-ends so far


def test_percentile_rank():
    assert ind.percentile_rank(s([1, 2, 3, 4]), 3) == 75
    assert np.isnan(ind.percentile_rank(pd.Series(dtype=float), 1))
