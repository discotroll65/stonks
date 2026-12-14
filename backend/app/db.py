from collections.abc import Iterator
from datetime import date, datetime
from functools import lru_cache

from sqlalchemy import JSON, Date, DateTime, Float, String, UniqueConstraint, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


class TargetAllocation(Base):
    """A target weight for a sector or a single symbol, used for drift and rebalance checks."""

    __tablename__ = "target_allocations"
    __table_args__ = (UniqueConstraint("kind", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # "sector" | "symbol"
    name: Mapped[str] = mapped_column(String(64))
    target_pct: Mapped[float] = mapped_column(Float)


class PortfolioSnapshot(Base):
    """Daily record of account value and positions, for performance history."""

    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    taken_on: Mapped[date] = mapped_column(Date, unique=True)
    total_value: Mapped[float] = mapped_column(Float)
    cash: Mapped[float] = mapped_column(Float)
    positions: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class IVSnapshot(Base):
    """One per symbol per trading day: ~30-day ATM implied vol plus 20-day historical vol."""

    __tablename__ = "iv_snapshots"
    __table_args__ = (UniqueConstraint("symbol", "taken_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    taken_on: Mapped[date] = mapped_column(Date)
    atm_iv: Mapped[float | None] = mapped_column(Float, nullable=True)
    hv20: Mapped[float | None] = mapped_column(Float, nullable=True)


class MarketNarrative(Base):
    """The AI-written market narrative, generated at most once per day."""

    __tablename__ = "market_narratives"

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, unique=True)
    model: Mapped[str] = mapped_column(String(64))
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


@lru_cache
def get_engine():
    url = get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    Base.metadata.create_all(engine)
    return engine


def get_session() -> Iterator[Session]:
    session = sessionmaker(bind=get_engine(), expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
