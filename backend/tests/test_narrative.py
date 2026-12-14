import json
from types import SimpleNamespace

import pytest

from app.ai.narrative import Narrative, NarrativeUnavailable, generate_narrative

VALID = {
    "headline": "Calm tape, uptrend intact",
    "summary": "VIX is low and in contango.",
    "by_horizon": {"short": "Up", "intermediate": "Up", "long": "Up"},
    "options_takeaway": "Premium is thin.",
    "watch_items": ["SPY 5-day SMA"],
}


class FakeClient:
    def __init__(self, stop_reason="end_turn", text=None):
        self.kwargs = None
        content = [
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text or json.dumps(VALID)),
        ]
        self._response = SimpleNamespace(stop_reason=stop_reason, content=content)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.kwargs = kwargs
        return self._response


def test_generates_structured_narrative():
    client = FakeClient()
    n = generate_narrative(client, "claude-opus-5-5", {"vix": {"vix": 14.2}})
    assert isinstance(n, Narrative) and n.headline.startswith("Calm")
    kw = client.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["fallbacks"] == "default" and kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert json.loads(kw["messages"][0]["content"]) == {"vix": {"vix": 14.2}}


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_unusable_stop_reasons_raise(stop_reason):
    with pytest.raises(NarrativeUnavailable):
        generate_narrative(FakeClient(stop_reason=stop_reason), "m", {})


def test_blank_key_disables_narrative(monkeypatch):
    from app.config import get_settings
    from app.services.narrative import get_narrative_client

    for value, enabled in [("", False), ("  ", False), ("sk-ant-test", True)]:
        monkeypatch.setenv("ANTHROPIC_API_KEY", value)
        get_settings.cache_clear()
        get_narrative_client.cache_clear()
        assert (get_narrative_client() is not None) is enabled
    get_settings.cache_clear()
    get_narrative_client.cache_clear()
