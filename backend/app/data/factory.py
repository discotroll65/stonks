from functools import lru_cache

from app.data.base import MarketDataProvider
from app.data.cache import CachedProvider
from app.data.yfinance_provider import YFinanceProvider


@lru_cache
def get_market_data() -> MarketDataProvider:
    return CachedProvider(YFinanceProvider())
