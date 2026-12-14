"""Market regime: VIX environment, trend by time horizon, and sector breadth.

Every signal carries plain-language reasons so the app (and the AI narrative) can show
why a read is bullish or bearish instead of just a label.
"""

import math
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from app.engines import indicators as ind

VixLevel = Literal["calm", "normal", "elevated", "stressed"]
Signal = Literal["bullish", "neutral", "bearish"]
Horizon = Literal["short", "intermediate", "long"]

# SPDR sector ETFs used for breadth.
SECTOR_ETFS = {
    "XLK": "Technology",
    "XLF": "Financials",
    "XLV": "Health Care",
    "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples",
    "XLE": "Energy",
    "XLI": "Industrials",
    "XLB": "Materials",
    "XLU": "Utilities",
    "XLRE": "Real Estate",
    "XLC": "Communication Services",
}
INDEXES = ["SPY", "QQQ", "IWM"]


def classify_vix(level: float) -> VixLevel:
    if level < 15:
        return "calm"
    if level < 20:
        return "normal"
    if level < 30:
        return "elevated"
    return "stressed"


@dataclass
class VixRead:
    vix: float
    level: VixLevel
    vix3m: float | None
    # VIX / VIX3M. Below 1 (contango) is normal; above 1 (backwardation) means near-term fear.
    term_ratio: float | None
    term_structure: Literal["contango", "backwardation"] | None
    vvix: float | None
    # Where today's VIX sits in its own last year (0-100).
    percentile_1y: float
    # VIX above its 5-day SMA means fear is rising in the short term.
    above_5d_sma: bool
    change_5d: float
    notes: list[str] = field(default_factory=list)


def read_vix(vix: pd.Series, vix3m: pd.Series | None = None, vvix: pd.Series | None = None) -> VixRead:
    last = float(vix.iloc[-1])
    sma5 = float(ind.sma(vix, 5).iloc[-1])
    v3 = float(vix3m.iloc[-1]) if vix3m is not None and len(vix3m) else None
    ratio = last / v3 if v3 else None
    structure = None if ratio is None else ("backwardation" if ratio >= 1 else "contango")
    vv = float(vvix.iloc[-1]) if vvix is not None and len(vvix) else None
    change_5d = last - float(vix.iloc[-6]) if len(vix) > 5 else 0.0

    level = classify_vix(last)
    notes = []
    if structure == "backwardation":
        notes.append(
            f"VIX term structure is inverted (VIX/VIX3M {ratio:.2f}): near-term fear is high. "
            "Short-premium trades carry extra gap risk."
        )
    if last > sma5:
        notes.append("VIX is above its 5-day average: volatility is rising.")
    else:
        notes.append("VIX is below its 5-day average: volatility is easing.")
    if vv is not None and vv > 110:
        notes.append(f"VVIX is {vv:.0f}: options traders expect big swings in the VIX itself.")
    if level == "calm":
        notes.append("Low VIX: option premium is cheap, so short-premium trades pay less.")
    elif level in ("elevated", "stressed"):
        notes.append("High VIX: option premium is rich, but moves are larger. Size smaller and go wider.")

    return VixRead(
        vix=last,
        level=level,
        vix3m=v3,
        term_ratio=ratio,
        term_structure=structure,
        vvix=vv,
        percentile_1y=ind.percentile_rank(vix.iloc[-ind.TRADING_DAYS :], last),
        above_5d_sma=last > sma5,
        change_5d=change_5d,
        notes=notes,
    )


@dataclass
class HorizonRead:
    signal: Signal
    # Sum of the individual votes; sign gives direction, size gives conviction.
    score: int
    reasons: list[str]


def _signal(score: int, threshold: int) -> Signal:
    if score >= threshold:
        return "bullish"
    if score <= -threshold:
        return "bearish"
    return "neutral"


def _vote(cond: bool, yes: str, no: str, reasons: list[str]) -> int:
    reasons.append(yes if cond else no)
    return 1 if cond else -1


def read_short(close: pd.Series) -> HorizonRead:
    """Days to weeks: 5-day SMA, 8/21 EMA stack, MACD histogram, RSI extremes."""
    price = close.iloc[-1]
    reasons: list[str] = []
    score = _vote(price > ind.sma(close, 5).iloc[-1], "Above the 5-day SMA", "Below the 5-day SMA", reasons)
    score += _vote(
        ind.ema(close, 8).iloc[-1] > ind.ema(close, 21).iloc[-1],
        "8 EMA above 21 EMA",
        "8 EMA below 21 EMA",
        reasons,
    )
    score += _vote(
        ind.macd(close)["hist"].iloc[-1] > 0, "MACD momentum positive", "MACD momentum negative", reasons
    )
    r = ind.rsi(close).iloc[-1]
    if r >= 70:
        reasons.append(f"RSI {r:.0f}: overbought, pullback risk")
        score -= 1
    elif r <= 30:
        reasons.append(f"RSI {r:.0f}: oversold, bounce potential")
        score += 1
    else:
        reasons.append(f"RSI {r:.0f}")
    return HorizonRead(_signal(score, 2), score, reasons)


def read_intermediate(close: pd.Series) -> HorizonRead:
    """Weeks to months: 50-day SMA and its slope, 20 vs 50."""
    price = close.iloc[-1]
    sma50 = ind.sma(close, 50)
    reasons: list[str] = []
    score = _vote(price > sma50.iloc[-1], "Above the 50-day SMA", "Below the 50-day SMA", reasons)
    score += _vote(ind.slope_pct(sma50, 10).iloc[-1] > 0, "50-day SMA rising", "50-day SMA falling", reasons)
    score += _vote(
        ind.sma(close, 20).iloc[-1] > sma50.iloc[-1],
        "20-day SMA above 50-day",
        "20-day SMA below 50-day",
        reasons,
    )
    return HorizonRead(_signal(score, 2), score, reasons)


def read_long(close: pd.Series) -> HorizonRead:
    """Months to years: 200-day SMA, golden/death cross, 10-month SMA, drawdown from the high."""
    price = close.iloc[-1]
    sma200 = ind.sma(close, 200).iloc[-1]
    reasons: list[str] = []
    score = 0
    if not math.isnan(sma200):
        score += _vote(price > sma200, "Above the 200-day SMA", "Below the 200-day SMA", reasons)
        score += _vote(
            ind.sma(close, 50).iloc[-1] > sma200,
            "50-day above 200-day (golden cross)",
            "50-day below 200-day (death cross)",
            reasons,
        )
    m10 = ind.monthly_sma(close).iloc[-1]
    if not math.isnan(m10):
        score += _vote(price > m10, "Above the 10-month SMA", "Below the 10-month SMA", reasons)
    dd = ind.drawdown(close).iloc[-1]
    if dd <= -0.20:
        reasons.append(f"{dd:.0%} from the high: bear-market territory")
        score -= 1
    elif dd <= -0.10:
        reasons.append(f"{dd:.0%} from the high: correction")
    else:
        reasons.append(f"{dd:.0%} from the high")
    return HorizonRead(_signal(score, 2), score, reasons)


@dataclass
class IndexRead:
    symbol: str
    price: float
    change_1d_pct: float
    rsi: float
    hv20: float
    drawdown_pct: float
    horizons: dict[Horizon, HorizonRead]


def read_index(symbol: str, close: pd.Series) -> IndexRead:
    return IndexRead(
        symbol=symbol,
        price=float(close.iloc[-1]),
        change_1d_pct=float((close.iloc[-1] / close.iloc[-2] - 1) * 100),
        rsi=float(ind.rsi(close).iloc[-1]),
        hv20=float(ind.historical_volatility(close).iloc[-1]),
        drawdown_pct=float(ind.drawdown(close).iloc[-1] * 100),
        horizons={
            "short": read_short(close),
            "intermediate": read_intermediate(close),
            "long": read_long(close),
        },
    )


@dataclass
class Breadth:
    pct_above_50d: float
    pct_above_200d: float
    leaders: list[str]
    laggards: list[str]


def read_breadth(closes: dict[str, pd.Series]) -> Breadth:
    """% of sector ETFs above their 50/200-day SMAs, plus 1-month leaders and laggards."""
    above50 = above200 = counted200 = 0
    returns: dict[str, float] = {}
    for sym, close in closes.items():
        above50 += close.iloc[-1] > ind.sma(close, 50).iloc[-1]
        s200 = ind.sma(close, 200).iloc[-1]
        if not math.isnan(s200):
            counted200 += 1
            above200 += close.iloc[-1] > s200
        if len(close) > 21:
            returns[sym] = float(close.iloc[-1] / close.iloc[-22] - 1)
    ranked = sorted(returns, key=returns.get, reverse=True)
    n = len(closes)
    return Breadth(
        pct_above_50d=100 * above50 / n if n else float("nan"),
        pct_above_200d=100 * above200 / counted200 if counted200 else float("nan"),
        leaders=ranked[:3],
        laggards=ranked[-3:][::-1],
    )
