"""Read-only Robinhood adapter built on the unofficial robin_stocks library.

robin_stocks talks to Robinhood's private API, so any call here can break when Robinhood
changes things. Every failure is surfaced as BrokerUnavailable so the app can fall back
to advisory mode instead of crashing.
"""

import logging
import math
import threading
from datetime import date
from typing import Any

import pyotp
import robin_stocks.robinhood as rh

from app.broker.base import AccountSummary, BrokerUnavailable, OptionPosition, StockPosition

log = logging.getLogger(__name__)


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_stock_positions(holdings: dict[str, dict], fundamentals: dict[str, dict]) -> list[StockPosition]:
    """Map `rh.build_holdings()` output (+ fundamentals keyed by symbol) to StockPositions."""
    positions = []
    for symbol, h in holdings.items():
        fund = fundamentals.get(symbol) or {}
        positions.append(
            StockPosition(
                symbol=symbol,
                quantity=_f(h.get("quantity")),
                average_cost=_f(h.get("average_buy_price")),
                price=_f(h.get("price")),
                sector=fund.get("sector") or None,
                # Robinhood labels ETFs/ETNs as "etp".
                is_etf=h.get("type") == "etp",
            )
        )
    return positions


def parse_option_position(position: dict, instrument: dict, market: dict) -> OptionPosition:
    """Map one open option position plus its instrument and market data to an OptionPosition.

    Robinhood reports `average_price` per contract (x100); we store it per share.
    """
    contracts = int(_f(position.get("quantity")))
    sign = -1 if position.get("type") == "short" else 1
    return OptionPosition(
        symbol=position.get("chain_symbol") or instrument.get("chain_symbol", ""),
        option_type=instrument["type"],
        strike=_f(instrument.get("strike_price")),
        expiration=date.fromisoformat(instrument["expiration_date"]),
        quantity=sign * contracts,
        average_price=abs(_f(position.get("average_price"))) / 100,
        mark=_f(market.get("adjusted_mark_price") or market.get("mark_price")),
        delta=_f(market["delta"]) if market.get("delta") not in (None, "") else None,
    )


def pick_expiration(expirations: list[str], today: date, target_dte: int = 30) -> str | None:
    """The expiration closest to `target_dte` days out, ignoring ones under a week away."""
    candidates = [d for d in expirations if (date.fromisoformat(d) - today).days >= 7]
    if not candidates:
        return None
    return min(candidates, key=lambda d: abs((date.fromisoformat(d) - today).days - target_dte))


def pick_atm_strike(strikes: list[float], price: float) -> float | None:
    return min(strikes, key=lambda k: abs(k - price)) if strikes else None


def _first_market_row(data: Any) -> dict:
    """robin_stocks nests market data as [dict] or [[dict]] depending on the call."""
    while isinstance(data, list):
        if not data:
            return {}
        data = data[0]
    return data or {}


class RobinhoodBroker:
    name = "robinhood"

    def __init__(self, username: str, password: str, totp_secret: str | None):
        self._username = username
        self._password = password
        self._totp_secret = totp_secret
        self._logged_in = False
        self._lock = threading.Lock()

    def _ensure_login(self) -> None:
        with self._lock:
            if self._logged_in:
                return
            mfa = pyotp.TOTP(self._totp_secret).now() if self._totp_secret else None
            try:
                result = rh.login(self._username, self._password, mfa_code=mfa, store_session=True)
            except Exception as exc:  # robin_stocks raises a variety of exception types
                raise BrokerUnavailable(f"Robinhood login failed: {exc}") from exc
            if not result or "access_token" not in result:
                raise BrokerUnavailable("Robinhood login returned no access token")
            self._logged_in = True

    def get_account(self) -> AccountSummary:
        self._ensure_login()
        try:
            profile = rh.load_account_profile() or {}
            holdings = rh.build_holdings() or {}
            symbols = list(holdings)
            fundamentals_list = rh.get_fundamentals(symbols) if symbols else []
            fundamentals = {f["symbol"]: f for f in fundamentals_list or [] if f and f.get("symbol")}
            options = []
            for pos in rh.get_open_option_positions() or []:
                option_id = pos.get("option_id")
                if not option_id:
                    continue
                instrument = rh.get_option_instrument_data_by_id(option_id) or {}
                market_list = rh.get_option_market_data_by_id(option_id) or [{}]
                options.append(parse_option_position(pos, instrument, market_list[0] or {}))
        except BrokerUnavailable:
            raise
        except Exception as exc:
            # A failure mid-session often means the token expired; force re-login next time.
            self._logged_in = False
            log.exception("Robinhood account fetch failed")
            raise BrokerUnavailable(f"Robinhood request failed: {exc}") from exc

        return AccountSummary(
            cash=_f(profile.get("cash")),
            buying_power=_f(profile.get("buying_power")),
            stocks=parse_stock_positions(holdings, fundamentals),
            options=options,
        )

    def get_atm_iv(self, symbol: str, today: date) -> float | None:
        """Average of the ATM call and put IV at the expiration nearest 30 days out."""
        self._ensure_login()
        try:
            chain = rh.get_chains(symbol) or {}
            expiration = pick_expiration(chain.get("expiration_dates") or [], today)
            if not expiration:
                return None
            price = _f((rh.get_latest_price(symbol) or [None])[0])
            instruments = rh.find_tradable_options(symbol, expirationDate=expiration, optionType="call") or []
            strike = pick_atm_strike([_f(i.get("strike_price")) for i in instruments if i], price)
            if strike is None:
                return None
            ivs = []
            for option_type in ("call", "put"):
                row = _first_market_row(
                    rh.get_option_market_data(symbol, expiration, f"{strike:.4f}", option_type)
                )
                iv = _f(row.get("implied_volatility"), default=float("nan"))
                if not math.isnan(iv) and iv > 0:
                    ivs.append(iv)
        except Exception as exc:
            self._logged_in = False
            raise BrokerUnavailable(f"Robinhood option data failed for {symbol}: {exc}") from exc
        return sum(ivs) / len(ivs) if ivs else None
