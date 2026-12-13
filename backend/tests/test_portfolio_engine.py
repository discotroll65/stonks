from datetime import date

import pytest

from app.broker.base import AccountSummary, OptionPosition, StockPosition
from app.engines.portfolio import ETF_SECTOR, Limits, Target, analyze

TODAY = date(2026, 12, 1)


def account(stocks=(), options=(), cash=0.0):
    return AccountSummary(cash=cash, buying_power=cash, stocks=list(stocks), options=list(options))


def test_weights_and_sectors():
    acct = account(
        stocks=[
            StockPosition("AAPL", 10, 100, 150, sector="Technology"),  # 1500
            StockPosition("VOO", 5, 400, 500, is_etf=True),  # 2500
        ],
        cash=1000,
    )
    r = analyze(acct, TODAY)
    assert r.total_value == 5000
    assert [h.symbol for h in r.holdings] == ["VOO", "AAPL"]
    assert r.holdings[1].weight_pct == pytest.approx(30)
    assert r.holdings[1].unrealized_pl_pct == pytest.approx(50)
    assert r.sector_weights == {ETF_SECTOR: pytest.approx(50), "Technology": pytest.approx(30)}


def test_effective_positions_equal_weights():
    acct = account(stocks=[StockPosition(s, 1, 100, 100, sector=s) for s in "ABCD"])
    assert analyze(acct, TODAY).effective_positions == pytest.approx(4)


def test_concentration_warnings_skip_etfs():
    acct = account(
        stocks=[
            StockPosition("NVDA", 10, 100, 100, sector="Technology"),
            StockPosition("SPY", 10, 100, 100, sector="Miscellaneous", is_etf=True),
        ]
    )
    warnings = analyze(acct, TODAY, limits=Limits(max_position_pct=10, max_sector_pct=30)).warnings
    assert any(w.startswith("NVDA is 50.0%") for w in warnings)
    assert any(w.startswith("Technology is 50.0%") for w in warnings)
    assert not any("SPY" in w or "Miscellaneous" in w or ETF_SECTOR in w for w in warnings)


def test_short_put_collateral_delta_and_dte_warning():
    short_put = OptionPosition(
        "SOFI", "put", 14.0, date(2026, 12, 18), quantity=-3, average_price=0.55, mark=0.30, delta=-0.22
    )
    r = analyze(account(options=[short_put], cash=10000), TODAY)
    opt = r.options[0]
    assert opt.collateral == 4200
    assert opt.delta_shares == pytest.approx(66)  # short puts are long delta
    assert opt.unrealized_pl == pytest.approx(75)  # (0.30 - 0.55) * -3 * 100
    assert opt.dte == 17
    assert r.csp_collateral == 4200
    assert any("17 DTE" in w for w in r.warnings)


def test_covered_call_nets_delta_against_shares():
    r = analyze(
        account(
            stocks=[StockPosition("F", 200, 12.5, 11.2)],
            options=[OptionPosition("F", "call", 12.0, date(2027, 1, 15), -2, 0.35, 0.18, delta=0.28)],
        ),
        TODAY,
    )
    assert r.net_delta_by_symbol["F"] == pytest.approx(200 - 56)
    assert r.options[0].collateral == 0


def test_drift_against_targets():
    acct = account(stocks=[StockPosition("AAPL", 1, 100, 100, sector="Technology")], cash=100)
    r = analyze(acct, TODAY, targets=[Target("sector", "Technology", 40), Target("symbol", "MSFT", 10)])
    assert [(d.name, d.actual_pct, d.drift_pct) for d in r.drift] == [
        ("Technology", pytest.approx(50), pytest.approx(10)),
        ("MSFT", 0.0, -10),
    ]
