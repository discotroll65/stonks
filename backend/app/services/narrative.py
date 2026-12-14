from datetime import date
from functools import lru_cache

import anthropic
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.narrative import generate_narrative
from app.config import get_settings
from app.data.base import MarketDataProvider
from app.db import MarketNarrative
from app.services.overview import build_overview


@lru_cache
def get_narrative_client() -> anthropic.Anthropic | None:
    """None when no Anthropic key is configured: the narrative feature is then switched off."""
    key = get_settings().anthropic_api_key
    # An empty ANTHROPIC_API_KEY= line in .env means "not configured", not an empty key.
    value = key.get_secret_value().strip() if key else ""
    return anthropic.Anthropic(api_key=value) if value else None


def get_or_create_narrative(
    session: Session,
    client: anthropic.Anthropic,
    model: str,
    provider: MarketDataProvider,
    day: date,
) -> MarketNarrative:
    """Return today's stored narrative, generating it (one API call) if it doesn't exist yet."""
    row = session.scalar(select(MarketNarrative).where(MarketNarrative.day == day))
    if row is not None:
        return row
    narrative = generate_narrative(client, model, build_overview(provider))
    row = MarketNarrative(day=day, model=model, content=narrative.model_dump())
    session.add(row)
    session.commit()
    return row
