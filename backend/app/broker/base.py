from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol


@dataclass(frozen=True)
class StockPosition:
    symbol: str
    quantity: float
    average_cost: float
    price: float
    sector: str | None = None
    is_etf: bool = False

    @property
    def market_value(self) -> float:
        return self.quantity * self.price

    @property
    def unrealized_pl(self) -> float:
        return (self.price - self.average_cost) * self.quantity


@dataclass(frozen=True)
class OptionPosition:
    symbol: str
    option_type: Literal["call", "put"]
    strike: float
    expiration: date
    # Signed contract count: negative for short positions.
    quantity: int
    # Per-share premium paid (long) or received (short) when opened.
    average_price: float
    mark: float
    delta: float | None = None

    @property
    def is_short(self) -> bool:
        return self.quantity < 0

    @property
    def market_value(self) -> float:
        return self.quantity * self.mark * 100

    @property
    def unrealized_pl(self) -> float:
        return (self.mark - self.average_price) * self.quantity * 100

    def days_to_expiration(self, today: date) -> int:
        return (self.expiration - today).days


@dataclass(frozen=True)
class AccountSummary:
    cash: float
    buying_power: float
    stocks: list[StockPosition]
    options: list[OptionPosition]


class BrokerUnavailable(RuntimeError):
    """The broker could not be reached or rejected our session (e.g. robin_stocks broke)."""


class BrokerAdapter(Protocol):
    name: str

    def get_account(self) -> AccountSummary: ...


class ImpliedVolSource(Protocol):
    """Anything that can quote ~30-day at-the-money implied volatility (decimal, 0.18 = 18%)."""

    def get_atm_iv(self, symbol: str, today: date) -> float | None: ...
