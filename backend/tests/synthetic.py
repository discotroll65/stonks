import numpy as np
import pandas as pd


def series(n: int = 504, daily_drift: float = 0.0, vol: float = 0.01, start: float = 100.0, seed: int = 1):
    """Business-day price series with a deterministic random walk."""
    rng = np.random.default_rng(seed)
    returns = daily_drift + vol * rng.standard_normal(n)
    idx = pd.bdate_range(end="2026-12-11", periods=n)
    return pd.Series(start * np.exp(np.cumsum(returns)), index=idx)


def ohlcv(close: pd.Series) -> pd.DataFrame:
    return pd.DataFrame(
        {"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1_000_000}
    )


class FakeProvider:
    """Uptrending indexes and sectors, calm VIX in contango."""

    name = "fake"

    def __init__(self, missing: set[str] = frozenset()):
        self.missing = missing
        self.calls: list[str] = []

    def get_history(self, symbol, period="1y", interval="1d"):
        self.calls.append(symbol)
        if symbol in self.missing:
            raise LookupError(symbol)
        if symbol == "^VIX":
            return ohlcv(series(252, 0, 0.03, start=14, seed=2))
        if symbol == "^VIX3M":
            return ohlcv(series(252, 0, 0.01, start=17, seed=3))
        if symbol == "^VVIX":
            return ohlcv(series(252, 0, 0.02, start=90, seed=4))
        return ohlcv(series(504, 0.0015, 0.008, seed=sum(map(ord, symbol))))
