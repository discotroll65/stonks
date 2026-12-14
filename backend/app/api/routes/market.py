from dataclasses import asdict
from datetime import date
from typing import Annotated, Literal

import anthropic
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.narrative import NarrativeUnavailable
from app.broker.base import BrokerAdapter, ImpliedVolSource
from app.broker.factory import get_broker, get_iv_source
from app.config import Settings, get_settings
from app.data.base import DataUnavailable, MarketDataProvider
from app.data.factory import get_market_data
from app.db import IVSnapshot, get_session
from app.engines.volatility import vol_rank
from app.jobs import snapshot_iv, snapshot_symbols
from app.services.narrative import get_narrative_client, get_or_create_narrative
from app.services.overview import build_overview, market_today, scrub_nans

router = APIRouter(prefix="/market", tags=["market"])

Period = Literal["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]
Provider = Annotated[MarketDataProvider, Depends(get_market_data)]
DbSession = Annotated[Session, Depends(get_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_today() -> date:
    return market_today()


Today = Annotated[date, Depends(get_today)]


@router.get("/history/{symbol}")
def get_history(symbol: str, provider: Provider, period: Annotated[Period, Query()] = "1y"):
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


@router.get("/overview")
def get_overview(provider: Provider):
    return build_overview(provider)


@router.get("/volatility")
def get_volatility(
    provider: Provider,
    session: DbSession,
    settings: AppSettings,
    broker: Annotated[BrokerAdapter, Depends(get_broker)],
):
    """IV rank per symbol from our snapshots, falling back to an HV-based proxy."""
    results = []
    for symbol in snapshot_symbols(settings.watchlist, broker):
        rows = session.scalars(
            select(IVSnapshot).where(IVSnapshot.symbol == symbol).order_by(IVSnapshot.taken_on)
        ).all()
        iv_history = pd.Series([r.atm_iv for r in rows], index=[r.taken_on for r in rows], dtype=float)
        try:
            close = provider.get_history(symbol, period="2y")["close"]
        except (DataUnavailable, LookupError):
            close = None
        results.append(asdict(vol_rank(symbol, iv_history, close)))
    return scrub_nans(results)


@router.post("/volatility/snapshot")
def run_snapshot(
    provider: Provider,
    session: DbSession,
    settings: AppSettings,
    broker: Annotated[BrokerAdapter, Depends(get_broker)],
    iv_source: Annotated[ImpliedVolSource | None, Depends(get_iv_source)],
    today: Today,
):
    """Take today's IV snapshot now (normally done by the 4:30pm job)."""
    symbols = snapshot_symbols(settings.watchlist, broker)
    return {"day": today, "written": snapshot_iv(session, provider, iv_source, symbols, today)}


@router.get("/narrative")
def get_narrative(
    provider: Provider,
    session: DbSession,
    settings: AppSettings,
    client: Annotated[anthropic.Anthropic | None, Depends(get_narrative_client)],
    today: Today,
):
    if client is None:
        return {"enabled": False}
    try:
        row = get_or_create_narrative(session, client, settings.narrative_model, provider, today)
    except NarrativeUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"enabled": True, "day": row.day, "model": row.model, "narrative": row.content}
