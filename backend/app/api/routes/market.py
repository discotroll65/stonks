from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.data.base import MarketDataProvider
from app.data.yfinance_provider import YFinanceProvider

router = APIRouter(prefix="/market", tags=["market"])

Period = Literal["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]


@lru_cache
def get_market_data() -> MarketDataProvider:
    return YFinanceProvider()


@router.get("/history/{symbol}")
def get_history(
    symbol: str,
    provider: Annotated[MarketDataProvider, Depends(get_market_data)],
    period: Annotated[Period, Query()] = "1y",
):
    try:
        df = provider.get_history(symbol.upper(), period=period)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {
        "symbol": symbol.upper(),
        "bars": [
            {"t": ts.isoformat(), "o": r.open, "h": r.high, "l": r.low, "c": r.close, "v": r.volume}
            for ts, r in df.iterrows()
        ],
    }
