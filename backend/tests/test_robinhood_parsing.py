from datetime import date

from app.broker.robinhood import parse_option_position, parse_stock_positions


def test_parse_stock_positions():
    holdings = {
        "AAPL": {
            "price": "235.10",
            "quantity": "50.00000000",
            "average_buy_price": "165.0000",
            "type": "stock",
        },
        "VOO": {"price": "560.00", "quantity": "1.5", "average_buy_price": "410.00", "type": "etp"},
    }
    fundamentals = {"AAPL": {"symbol": "AAPL", "sector": "Electronic Technology"}, "VOO": {"sector": ""}}
    aapl, voo = parse_stock_positions(holdings, fundamentals)
    assert (aapl.symbol, aapl.quantity, aapl.average_cost, aapl.price) == ("AAPL", 50, 165, 235.10)
    assert aapl.sector == "Electronic Technology" and not aapl.is_etf
    assert voo.is_etf and voo.sector is None


def test_parse_short_option_position():
    position = {"chain_symbol": "SOFI", "quantity": "3.0000", "type": "short", "average_price": "-55.0000"}
    instrument = {"type": "put", "strike_price": "14.0000", "expiration_date": "2027-01-15"}
    market = {"adjusted_mark_price": "0.300000", "delta": "-0.221500"}
    opt = parse_option_position(position, instrument, market)
    assert opt.symbol == "SOFI"
    assert opt.option_type == "put"
    assert opt.strike == 14.0
    assert opt.expiration == date(2027, 1, 15)
    assert opt.quantity == -3
    assert opt.average_price == 0.55
    assert opt.mark == 0.30
    assert opt.delta == -0.2215


def test_parse_option_missing_delta():
    position = {"chain_symbol": "F", "quantity": "1", "type": "long", "average_price": "20"}
    instrument = {"type": "call", "strike_price": "12", "expiration_date": "2027-01-15"}
    opt = parse_option_position(position, instrument, {"mark_price": "0.18", "delta": None})
    assert opt.quantity == 1 and opt.delta is None and opt.mark == 0.18
