from typing import Protocol

import pandas as pd


class DataUnavailable(RuntimeError):
    """The data source could not be reached or errored (distinct from 'symbol has no data')."""


class MarketDataProvider(Protocol):
    name: str

    def get_history(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        """OHLCV bars indexed by timestamp, with columns open/high/low/close/volume."""
        ...
