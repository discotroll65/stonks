import threading
import time

import pandas as pd

from app.data.base import MarketDataProvider


class CachedProvider:
    """Wraps a provider with a short in-memory cache so repeated screens don't refetch history."""

    def __init__(self, inner: MarketDataProvider, ttl_seconds: float = 900):
        self.name = inner.name
        self._inner = inner
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str, str], tuple[float, pd.DataFrame]] = {}

    def get_history(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        key = (symbol, period, interval)
        with self._lock:
            hit = self._entries.get(key)
            if hit and time.monotonic() - hit[0] < self._ttl:
                return hit[1]
        df = self._inner.get_history(symbol, period=period, interval=interval)
        with self._lock:
            self._entries[key] = (time.monotonic(), df)
        return df
