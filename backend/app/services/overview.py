"""Assembles the market overview from price history: VIX regime, index trends, breadth."""

import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

from app.data.base import DataUnavailable, MarketDataProvider
from app.engines import regime

MARKET_TZ = ZoneInfo("America/New_York")


def market_today() -> date:
    return datetime.now(MARKET_TZ).date()


def _closes(provider: MarketDataProvider, symbols: list[str], period: str) -> dict[str, pd.Series]:
    """Fetch closes in parallel. Symbols that fail are left out; callers decide what is required."""

    def fetch(sym: str) -> tuple[str, pd.Series | None]:
        try:
            return sym, provider.get_history(sym, period=period)["close"]
        except (DataUnavailable, LookupError):
            return sym, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return {s: c for s, c in pool.map(fetch, symbols) if c is not None}


def scrub_nans(value):
    """Replace NaN/inf with None so the result is valid JSON."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: scrub_nans(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub_nans(v) for v in value]
    return value


def build_overview(provider: MarketDataProvider) -> dict:
    # Two years of history so the 200-day SMA and 10-month SMA are fully formed.
    indexes = _closes(provider, regime.INDEXES, "2y")
    vix = _closes(provider, ["^VIX", "^VIX3M", "^VVIX"], "1y")
    sectors = _closes(provider, list(regime.SECTOR_ETFS), "2y")

    if "^VIX" not in vix or "SPY" not in indexes:
        raise DataUnavailable("Couldn't load VIX or SPY history, which the overview needs.")

    vix_read = regime.read_vix(vix["^VIX"], vix.get("^VIX3M"), vix.get("^VVIX"))
    return scrub_nans(
        {
            "as_of": indexes["SPY"].index[-1].date().isoformat(),
            "vix": asdict(vix_read),
            "indexes": [
                asdict(regime.read_index(sym, indexes[sym])) for sym in regime.INDEXES if sym in indexes
            ],
            "breadth": asdict(regime.read_breadth(sectors)) if sectors else None,
            "sector_names": regime.SECTOR_ETFS,
        }
    )
