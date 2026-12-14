"""Daily after-close jobs: implied-volatility snapshots and the market narrative."""

import logging
import math
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.broker.base import BrokerAdapter, BrokerUnavailable, ImpliedVolSource
from app.data.base import DataUnavailable, MarketDataProvider
from app.db import IVSnapshot
from app.engines import indicators as ind

log = logging.getLogger(__name__)


def snapshot_symbols(watchlist: list[str], broker: BrokerAdapter) -> list[str]:
    """Watchlist plus every symbol with an open stock or option position."""
    symbols = {s.upper() for s in watchlist}
    try:
        account = broker.get_account()
        symbols |= {s.symbol for s in account.stocks} | {o.symbol for o in account.options}
    except BrokerUnavailable:
        log.warning("Broker unavailable; snapshotting watchlist only")
    return sorted(symbols)


def snapshot_iv(
    session: Session,
    provider: MarketDataProvider,
    iv_source: ImpliedVolSource | None,
    symbols: list[str],
    today: date,
) -> int:
    """Record today's ATM IV and 20-day HV per symbol. Re-running the same day updates the row."""
    written = 0
    for symbol in symbols:
        try:
            close = provider.get_history(symbol, period="3mo")["close"]
            hv = ind.historical_volatility(close).iloc[-1]
            hv20 = None if math.isnan(hv) else float(hv)
        except (DataUnavailable, LookupError):
            hv20 = None
        atm_iv = None
        if iv_source is not None:
            try:
                atm_iv = iv_source.get_atm_iv(symbol, today)
            except BrokerUnavailable as exc:
                log.warning("IV unavailable for %s: %s", symbol, exc)
        if atm_iv is None and hv20 is None:
            continue
        row = session.scalar(
            select(IVSnapshot).where(IVSnapshot.symbol == symbol, IVSnapshot.taken_on == today)
        )
        if row is None:
            row = IVSnapshot(symbol=symbol, taken_on=today)
            session.add(row)
        row.atm_iv, row.hv20 = atm_iv, hv20
        written += 1
    session.commit()
    return written


def start_scheduler(run_daily) -> BackgroundScheduler:
    """Run `run_daily()` at 4:30pm New York time on weekdays, after the close."""
    scheduler = BackgroundScheduler(timezone="America/New_York")
    scheduler.add_job(run_daily, "cron", day_of_week="mon-fri", hour=16, minute=30, id="daily", coalesce=True)
    scheduler.start()
    return scheduler


def make_session_factory(engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)
