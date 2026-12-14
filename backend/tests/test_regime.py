import pytest

from app.engines import regime
from tests.synthetic import series


@pytest.mark.parametrize(
    ("vix", "expected"),
    [
        (82.69, "stressed"),  # 2020-03-16 close, COVID crash
        (36.07, "stressed"),  # 2022 bear-market high
        (25.0, "elevated"),
        (17.5, "normal"),
        (9.14, "calm"),  # Nov 2017 record low
    ],
)
def test_classify_vix(vix, expected):
    assert regime.classify_vix(vix) == expected


def test_read_vix_contango_vs_backwardation():
    vix = series(252, 0, 0.02, start=14, seed=5)
    calm = regime.read_vix(vix, vix3m=vix * 1.2)
    assert calm.term_structure == "contango" and calm.term_ratio == pytest.approx(1 / 1.2)
    assert not any("inverted" in n for n in calm.notes)

    spike = vix / vix.iloc[-1] * 40  # same path, ending at VIX 40
    scared = regime.read_vix(spike, vix3m=spike * 0.8)
    assert scared.level == "stressed"
    assert scared.term_structure == "backwardation"
    assert any("inverted" in n for n in scared.notes)
    assert 0 <= scared.percentile_1y <= 100


def test_read_vix_without_term_data():
    r = regime.read_vix(series(30, 0, 0.02, start=18, seed=6))
    assert r.vix3m is None and r.term_structure is None and r.vvix is None


def test_uptrend_reads_bullish():
    close = series(504, daily_drift=0.002, vol=0.004, seed=7)
    read = regime.read_index("SPY", close)
    assert read.horizons["intermediate"].signal == "bullish"
    assert read.horizons["long"].signal == "bullish"
    # Short-term momentum can dip inside an uptrend; price structure still has to read up.
    assert read.horizons["short"].signal != "bearish"
    assert {"Above the 5-day SMA", "8 EMA above 21 EMA"} <= set(read.horizons["short"].reasons)
    assert "Above the 200-day SMA" in read.horizons["long"].reasons


def test_downtrend_reads_bearish_with_drawdown():
    close = series(504, daily_drift=-0.002, vol=0.004, seed=8)
    read = regime.read_index("SPY", close)
    assert read.horizons["intermediate"].signal == "bearish"
    assert read.horizons["long"].signal == "bearish"
    assert read.drawdown_pct < -20
    assert any("bear-market" in r for r in read.horizons["long"].reasons)


def test_long_read_with_short_history_skips_200d():
    read = regime.read_long(series(120, 0.001, 0.005, seed=9))
    assert not any("200-day" in r for r in read.reasons)


def test_breadth():
    up = series(504, 0.002, 0.004, seed=10)
    down = series(504, -0.002, 0.004, seed=11)
    b = regime.read_breadth({"XLK": up, "XLE": down, "XLF": up * 1.0})
    assert b.pct_above_50d == pytest.approx(200 / 3)
    assert b.pct_above_200d == pytest.approx(200 / 3)
    assert b.laggards[0] == "XLE"
