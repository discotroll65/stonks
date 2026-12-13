from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import require_token
from app.api.routes import market, portfolio
from app.broker.base import BrokerUnavailable
from app.config import get_settings
from app.data.base import DataUnavailable


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Stonks", version="0.1.0")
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
