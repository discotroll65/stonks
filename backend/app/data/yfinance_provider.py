import pandas as pd
import yfinance as yf

from app.data.base import DataUnavailable


class YFinanceProvider:
    """Free, delayed data from Yahoo Finance. Index symbols use Yahoo's caret form, e.g. ^VIX."""

    name = "yfinance"

    def get_history(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        try:
            df = yf.Ticker(symbol).history(
                period=period, interval=interval, auto_adjust=False, raise_errors=True
            )
        except Exception as exc:
            raise DataUnavailable(f"Yahoo Finance request for {symbol} failed: {exc}") from exc
        if df.empty:
            raise LookupError(f"No price history for {symbol}")
        df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        return df
