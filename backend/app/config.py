from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Shared secret the mobile/web app sends as `Authorization: Bearer <token>`.
    app_api_token: SecretStr

    # "paper" uses a local simulated account; "robinhood" reads the real account via robin_stocks.
    broker: Literal["paper", "robinhood"] = "paper"

    # Order placement stays off until explicitly enabled (Phase 6).
    live_trading: bool = False

    rh_username: str | None = None
    rh_password: SecretStr | None = None
    # Base32 secret from Robinhood's authenticator-app MFA setup, used to generate TOTP codes.
    rh_totp_secret: SecretStr | None = None

    database_url: str = "sqlite:///./stonks.db"

    # Symbols whose implied volatility is snapshotted daily (open positions are added automatically).
    watchlist: list[str] = ["SPY", "QQQ", "IWM"]
    # Runs the daily after-close jobs (IV snapshots, narrative) inside the API process.
    scheduler_enabled: bool = True

    # Optional: enables the AI-written daily market narrative.
    anthropic_api_key: SecretStr | None = None
    narrative_model: str = "claude-opus-5-5"

    cors_origins: list[str] = ["http://localhost:8081", "http://localhost:19006"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
