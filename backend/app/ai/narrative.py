"""Daily market narrative written by Claude from the computed overview numbers.

The model only sees the numbers we computed, and is asked to explain them, not to predict
prices or tell the user what to buy. Output is constrained to a JSON schema.
"""

import json
import logging

import anthropic
from pydantic import BaseModel

log = logging.getLogger(__name__)


class HorizonNotes(BaseModel):
    short: str
    intermediate: str
    long: str


class Narrative(BaseModel):
    headline: str
    summary: str
    by_horizon: HorizonNotes
    options_takeaway: str
    watch_items: list[str]


_STR = {"type": "string"}
NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": _STR,
        "summary": _STR,
        "by_horizon": {
            "type": "object",
            "properties": {"short": _STR, "intermediate": _STR, "long": _STR},
            "required": ["short", "intermediate", "long"],
            "additionalProperties": False,
        },
        "options_takeaway": _STR,
        "watch_items": {"type": "array", "items": _STR},
    },
    "required": ["headline", "summary", "by_horizon", "options_takeaway", "watch_items"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """\
You write a short daily market brief for one retail investor who sells options \
(the wheel strategy, iron condors, credit spreads) and also holds stocks for the long term.

You receive the day's computed market data as JSON: the VIX regime and term structure, \
trend reads for SPY, QQQ and IWM on three horizons (short = days to weeks, intermediate = \
weeks to months, long = months to years) with the reasons behind each read, and sector breadth.

Explain what the numbers say, in plain language. Ground every statement in the data you were \
given; don't invent prices, news, or events. Don't predict where prices will go and don't tell \
the reader to buy or sell anything. When signals disagree across horizons, say so: that \
disagreement is useful information. In options_takeaway, describe what this volatility \
environment means for premium sellers in general terms (premium richness, gap risk, how \
conservative to be). watch_items lists two to four specific levels or conditions from the data \
worth watching. Keep the whole brief readable in under a minute."""


class NarrativeUnavailable(RuntimeError):
    pass


def generate_narrative(client: anthropic.Anthropic, model: str, overview: dict) -> Narrative:
    try:
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": json.dumps(overview, default=str)}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": NARRATIVE_SCHEMA}},
            # On a safety decline, the API retries the same request on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as exc:
        raise NarrativeUnavailable("The Anthropic API key was rejected.") from exc
    except anthropic.RateLimitError as exc:
        raise NarrativeUnavailable("Anthropic rate limit reached. Try again later.") from exc
    except anthropic.APIStatusError as exc:
        log.error("Narrative request failed (%s): %s", exc.status_code, exc.message)
        raise NarrativeUnavailable(f"Anthropic API error ({exc.status_code}).") from exc
    except anthropic.APIConnectionError as exc:
        raise NarrativeUnavailable("Couldn't reach the Anthropic API.") from exc

    if response.stop_reason == "refusal":
        raise NarrativeUnavailable("The model declined to write today's narrative.")
    if response.stop_reason == "max_tokens":
        raise NarrativeUnavailable("The narrative was cut off before it finished.")

    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise NarrativeUnavailable("The response contained no narrative text.")
    return Narrative.model_validate_json(text)
