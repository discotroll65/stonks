"""Technical indicators on pandas Series of daily closes (or OHLC frames for ATR).

All functions return a Series aligned to the input index; leading values are NaN until
enough history exists.
"""

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def sma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n, min_periods=n).mean()


def ema(close: pd.Series, n: int) -> pd.Series:
    return close.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss
    out = 100 - 100 / (1 + rs)
    # No losses in the window means RSI is 100, not NaN.
    return out.where(avg_loss != 0, 100.0).where(avg_gain.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()
    sig = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev_close = df["close"].shift()
    true_range = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()], axis=1
    ).max(axis=1)
    return true_range.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def historical_volatility(close: pd.Series, n: int = 20) -> pd.Series:
    """Annualized close-to-close volatility, as a decimal (0.18 = 18%)."""
    log_ret = np.log(close / close.shift())
    return log_ret.rolling(n, min_periods=n).std() * np.sqrt(TRADING_DAYS)


def drawdown(close: pd.Series) -> pd.Series:
    """Fraction below the running high (0 at a new high, -0.2 = 20% below)."""
    return close / close.cummax() - 1


def slope_pct(series: pd.Series, lookback: int) -> pd.Series:
    """Percent change of a series (typically a moving average) over `lookback` bars."""
    return series / series.shift(lookback) - 1


def monthly_sma(close: pd.Series, months: int = 10) -> pd.Series:
    """SMA of month-end closes (the classic 10-month trend filter), forward-filled to daily."""
    month_end = close.resample("ME").last()
    return sma(month_end, months).reindex(close.index, method="ffill")


def percentile_rank(series: pd.Series, value: float) -> float:
    """Percent of observations in `series` at or below `value` (0-100)."""
    clean = series.dropna()
    if clean.empty:
        return float("nan")
    return float((clean <= value).mean() * 100)
