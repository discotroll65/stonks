import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.routes.market import get_market_data
from app.broker.base import BrokerUnavailable
from app.broker.factory import get_broker
from app.data.base import DataUnavailable

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client(db_url):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        c.app = app
        yield c


def test_health_is_public(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["broker"] == "paper"
    assert r.json()["live_trading"] is False


def test_requires_token(client):
    assert client.get("/portfolio").status_code == 401
    assert client.get("/portfolio", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_portfolio_from_paper_broker(client):
    r = client.get("/portfolio", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["broker"] == "paper"
    assert {h["symbol"] for h in body["holdings"]} >= {"AAPL", "VOO"}
    assert body["csp_collateral"] == 4200  # SOFI 14P x3 in the paper seed
    assert body["warnings"]


def test_targets_roundtrip_and_drift(client):
    targets = [{"kind": "sector", "name": "Technology", "target_pct": 25}]
    r = client.put("/portfolio/targets", json=targets, headers=AUTH)
    assert r.status_code == 200 and r.json() == targets
    drift = client.get("/portfolio", headers=AUTH).json()["drift"]
    assert drift[0]["name"] == "Technology" and drift[0]["drift_pct"] > 0


def test_broker_failure_returns_advisory_503(client):
    class Broken:
        name = "robinhood"

        def get_account(self):
            raise BrokerUnavailable("login failed")

    client.app.dependency_overrides[get_broker] = lambda: Broken()
    r = client.get("/portfolio", headers=AUTH)
    assert r.status_code == 503
    assert r.json() == {"detail": "login failed", "advisory_mode": True}


def test_market_history(client):
    class FakeData:
        name = "fake"

        def get_history(self, symbol, period="1y", interval="1d"):
            idx = pd.to_datetime(["2026-12-01", "2026-12-02"])
            return pd.DataFrame(
                {"open": [1, 2], "high": [2, 3], "low": [0.5, 1.5], "close": [1.5, 2.5], "volume": [10, 20]},
                index=idx,
            )

    client.app.dependency_overrides[get_market_data] = lambda: FakeData()
    r = client.get("/market/history/spy?period=5d", headers=AUTH)
    assert r.status_code == 200
    assert r.json()["symbol"] == "SPY"
    assert r.json()["bars"][1]["c"] == 2.5


def test_market_data_outage_returns_503(client):
    class DownData:
        name = "down"

        def get_history(self, symbol, period="1y", interval="1d"):
            raise DataUnavailable("yahoo unreachable")

    client.app.dependency_overrides[get_market_data] = lambda: DownData()
    r = client.get("/market/history/SPY", headers=AUTH)
    assert r.status_code == 503 and r.json()["detail"] == "yahoo unreachable"


def test_overview(client):
    from tests.synthetic import FakeProvider

    client.app.dependency_overrides[get_market_data] = lambda: FakeProvider(missing={"^VVIX"})
    body = client.get("/market/overview", headers=AUTH).json()
    assert body["vix"]["level"] == regime_level(body["vix"]["vix"])
    assert body["vix"]["term_structure"] == "contango"
    assert body["vix"]["vvix"] is None  # missing optional series is tolerated
    assert [i["symbol"] for i in body["indexes"]] == ["SPY", "QQQ", "IWM"]
    assert set(body["indexes"][0]["horizons"]) == {"short", "intermediate", "long"}
    assert body["breadth"]["pct_above_50d"] is not None


def regime_level(v):
    from app.engines.regime import classify_vix

    return classify_vix(v)


def test_overview_requires_vix(client):
    from tests.synthetic import FakeProvider

    client.app.dependency_overrides[get_market_data] = lambda: FakeProvider(missing={"^VIX"})
    assert client.get("/market/overview", headers=AUTH).status_code == 503


def test_snapshot_then_volatility(client):
    from datetime import date

    from app.api.routes.market import get_today
    from app.broker.factory import get_iv_source
    from tests.synthetic import FakeProvider

    class FakeIV:
        def get_atm_iv(self, symbol, today):
            return 0.22

    client.app.dependency_overrides.update(
        {
            get_market_data: lambda: FakeProvider(),
            get_iv_source: lambda: FakeIV(),
            get_today: lambda: date(2026, 12, 14),
        }
    )
    r = client.post("/market/volatility/snapshot", headers=AUTH)
    # Watchlist (SPY, QQQ, IWM) plus paper-account symbols.
    assert r.status_code == 200 and r.json()["written"] >= 8
    # Same day again updates rather than duplicates.
    assert client.post("/market/volatility/snapshot", headers=AUTH).json()["written"] == r.json()["written"]

    vols = {v["symbol"]: v for v in client.get("/market/volatility", headers=AUTH).json()}
    assert {"SPY", "SOFI", "AAPL"} <= set(vols)
    assert vols["SPY"]["current_iv"] == 0.22
    assert vols["SPY"]["source"] == "hv_proxy" and vols["SPY"]["history_days"] == 1


def test_narrative_disabled_without_key(client):
    assert client.get("/market/narrative", headers=AUTH).json() == {"enabled": False}


def test_narrative_generated_once_per_day(client):
    from datetime import date

    from app.api.routes.market import get_today
    from app.services.narrative import get_narrative_client
    from tests.synthetic import FakeProvider
    from tests.test_narrative import FakeClient

    fake = FakeClient()
    calls = []
    original = fake.beta.messages.create
    fake.beta.messages.create = lambda **kw: calls.append(kw) or original(**kw)
    client.app.dependency_overrides.update(
        {
            get_market_data: lambda: FakeProvider(),
            get_narrative_client: lambda: fake,
            get_today: lambda: date(2026, 12, 14),
        }
    )
    first = client.get("/market/narrative", headers=AUTH).json()
    second = client.get("/market/narrative", headers=AUTH).json()
    assert first["enabled"] and first["narrative"]["headline"].startswith("Calm")
    assert second == first
    assert len(calls) == 1
    # The model saw the computed overview, not raw prices.
    assert "vix" in calls[0]["messages"][0]["content"]
