import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.ai.narrative import NarrativeUnavailable
from app.api.deps import require_token
from app.api.routes import market, portfolio
from app.broker.base import BrokerUnavailable
from app.broker.factory import get_broker, get_iv_source
from app.config import get_settings
from app.data.base import DataUnavailable
from app.data.factory import get_market_data
from app.db import get_engine
from app.jobs import make_session_factory, snapshot_iv, snapshot_symbols, start_scheduler
from app.services.narrative import get_narrative_client, get_or_create_narrative
from app.services.overview import market_today

log = logging.getLogger(__name__)


def run_daily_jobs() -> None:
    """After-close jobs: snapshot IV, then pre-generate the narrative so the app opens fast."""
    settings = get_settings()
    today = market_today()
    provider = get_market_data()
    with make_session_factory(get_engine())() as session:
        try:
            symbols = snapshot_symbols(settings.watchlist, get_broker())
            written = snapshot_iv(session, provider, get_iv_source(), symbols, today)
            log.info("IV snapshot: %d symbols", written)
        except Exception:
            log.exception("IV snapshot job failed")
        client = get_narrative_client()
        if client is not None:
            try:
                get_or_create_narrative(session, client, settings.narrative_model, provider, today)
            except (NarrativeUnavailable, DataUnavailable) as exc:
                log.warning("Narrative job skipped: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = start_scheduler(run_daily_jobs) if get_settings().scheduler_enabled else None
    yield
    if scheduler is not None:
        scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Stonks", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(BrokerUnavailable)
    async def broker_unavailable(_: Request, exc: BrokerUnavailable):
        # The app shows this as an "advisory mode" banner rather than an error screen.
        return JSONResponse(status_code=503, content={"detail": str(exc), "advisory_mode": True})

    @app.exception_handler(DataUnavailable)
    async def data_unavailable(_: Request, exc: DataUnavailable):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/health")
    def health():
        return {"status": "ok", "broker": settings.broker, "live_trading": settings.live_trading}

    protected = [Depends(require_token)]
    app.include_router(portfolio.router, dependencies=protected)
    app.include_router(market.router, dependencies=protected)
    return app


app = create_app()
