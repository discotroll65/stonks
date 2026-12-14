from datetime import date

import pandas as pd
import pytest

from app.broker.robinhood import _first_market_row, pick_atm_strike, pick_expiration
from app.engines.volatility import MIN_IV_HISTORY, rank_and_percentile, vol_rank
from tests.synthetic import series


def test_rank_and_percentile():
    hist = pd.Series([0.10, 0.20, 0.30, 0.40, 0.50])
    rank, pct = rank_and_percentile(hist, 0.40)
    assert rank == pytest.approx(75) and pct == 80


def test_uses_iv_once_enough_history():
    ivs = pd.Series([0.15 + 0.001 * i for i in range(MIN_IV_HISTORY)])
    r = vol_rank("SPY", ivs, series(300, seed=1))
    assert r.source == "iv" and r.rank == pytest.approx(100) and r.history_days == MIN_IV_HISTORY


def test_falls_back_to_hv_proxy():
    r = vol_rank("SPY", pd.Series([0.2, 0.25]), series(300, seed=1))
    assert r.source == "hv_proxy"
    assert r.current_iv == 0.25 and r.hv20 is not None and 0 <= r.rank <= 100


def test_no_data():
    r = vol_rank("XYZ", pd.Series(dtype=float), None)
    assert r.source == "none" and r.rank is None


def test_pick_expiration_prefers_30_dte_and_skips_weeklies():
    today = date(2026, 12, 14)
    exps = ["2026-12-16", "2027-01-08", "2027-01-15", "2027-02-19"]
    assert pick_expiration(exps, today) == "2027-01-15"  # 32 DTE beats 25 DTE
    assert pick_expiration(["2026-12-16"], today) is None


def test_pick_atm_strike_and_market_row():
    assert pick_atm_strike([95.0, 100.0, 105.0], 101.2) == 100.0
    assert pick_atm_strike([], 100) is None
    assert _first_market_row([[{"implied_volatility": "0.21"}]]) == {"implied_volatility": "0.21"}
    assert _first_market_row([]) == {}
