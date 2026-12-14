import os

import pytest

os.environ.setdefault("APP_API_TOKEN", "test-token")
os.environ["BROKER"] = "paper"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ.pop("ANTHROPIC_API_KEY", None)


@pytest.fixture
def db_url(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.db import get_engine

    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield url
    get_settings.cache_clear()
    get_engine.cache_clear()
