"""Portfolio analytics: weights, sector concentration, option exposure and drift from targets."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from app.broker.base import AccountSummary

ETF_SECTOR = "Diversified ETF"
UNKNOWN_SECTOR = "Unknown"


@dataclass(frozen=True)
class Limits:
    max_position_pct: float = 10.0
    max_sector_pct: float = 30.0
    # Collateral tied up in short puts, as % of account value.
    max_csp_collateral_pct: float = 50.0


@dataclass(frozen=True)
class Target:
    kind: str  # "sector" | "symbol"
    name: str
    target_pct: float


@dataclass
class Holding:
    symbol: str
    sector: str
    is_etf: bool
    quantity: float
    price: float
    market_value: float
    weight_pct: float
    unrealized_pl: float
    unrealized_pl_pct: float


@dataclass
class OptionExposure:
    symbol: str
    description: str
    quantity: int
    dte: int
    market_value: float
    unrealized_pl: float
    # Share-equivalent delta for the whole position (signed).
    delta_shares: float | None
    # Cash reserved to cover assignment for short puts.
    collateral: float


@dataclass
class Drift:
    kind: str
    name: str
    target_pct: float
    actual_pct: float

    @property
    def drift_pct(self) -> float:
        return self.actual_pct - self.target_pct


@dataclass
class PortfolioReport:
    total_value: float
    cash: float
    buying_power: float
    holdings: list[Holding]
    options: list[OptionExposure]
    sector_weights: dict[str, float]
    # 1 / sum(w^2): how many equal-sized positions the portfolio "acts like".
    effective_positions: float
    net_delta_by_symbol: dict[str, float]
    csp_collateral: float
    drift: list[Drift]
    warnings: list[str] = field(default_factory=list)


def _pct(part: float, whole: float) -> float:
    return 100 * part / whole if whole else 0.0


def analyze(
    account: AccountSummary,
    today: date,
    targets: list[Target] = (),
    limits: Limits = Limits(),
) -> PortfolioReport:
    stock_value = sum(s.market_value for s in account.stocks)
    option_value = sum(o.market_value for o in account.options)
    total = account.cash + stock_value + option_value

    holdings = []
    sector_values: dict[str, float] = defaultdict(float)
    net_delta: dict[str, float] = defaultdict(float)
    for s in sorted(account.stocks, key=lambda s: s.market_value, reverse=True):
        # ETFs are their own bucket; looking through sector ETFs to their holdings comes later.
        sector = ETF_SECTOR if s.is_etf else (s.sector or UNKNOWN_SECTOR)
        sector_values[sector] += s.market_value
        net_delta[s.symbol] += s.quantity
        cost = s.average_cost * s.quantity
        holdings.append(
            Holding(
                symbol=s.symbol,
                sector=sector,
                is_etf=s.is_etf,
                quantity=s.quantity,
                price=s.price,
                market_value=s.market_value,
                weight_pct=_pct(s.market_value, total),
                unrealized_pl=s.unrealized_pl,
                unrealized_pl_pct=_pct(s.unrealized_pl, cost),
            )
        )

    options = []
    csp_collateral = 0.0
    for o in sorted(account.options, key=lambda o: (o.expiration, o.symbol)):
        collateral = o.strike * 100 * abs(o.quantity) if o.is_short and o.option_type == "put" else 0.0
        csp_collateral += collateral
        delta_shares = o.delta * o.quantity * 100 if o.delta is not None else None
        if delta_shares is not None:
            net_delta[o.symbol] += delta_shares
        side = "Short" if o.is_short else "Long"
        options.append(
            OptionExposure(
                symbol=o.symbol,
                description=f"{side} {abs(o.quantity)}x {o.symbol} "
                f"{o.expiration.isoformat()} {o.strike:g}{o.option_type[0].upper()}",
                quantity=o.quantity,
                dte=o.days_to_expiration(today),
                market_value=o.market_value,
                unrealized_pl=o.unrealized_pl,
                delta_shares=delta_shares,
                collateral=collateral,
            )
        )

    sector_weights = {k: _pct(v, total) for k, v in sorted(sector_values.items(), key=lambda kv: -kv[1])}
    stock_weights = [h.weight_pct / 100 for h in holdings]
    hhi = sum(w * w for w in stock_weights)
    effective_positions = (sum(stock_weights) ** 2 / hhi) if hhi else 0.0

    warnings = []
    for h in holdings:
        if not h.is_etf and h.weight_pct > limits.max_position_pct:
            warnings.append(
                f"{h.symbol} is {h.weight_pct:.1f}% of the account (limit {limits.max_position_pct:g}%)."
            )
    for sector, w in sector_weights.items():
        if sector not in (ETF_SECTOR, UNKNOWN_SECTOR) and w > limits.max_sector_pct:
            warnings.append(f"{sector} is {w:.1f}% of the account (limit {limits.max_sector_pct:g}%).")
    collateral_pct = _pct(csp_collateral, total)
    if collateral_pct > limits.max_csp_collateral_pct:
        warnings.append(
            f"Short-put collateral is {collateral_pct:.1f}% of the account "
            f"(limit {limits.max_csp_collateral_pct:g}%)."
        )
    for o in options:
        if o.quantity < 0 and 0 <= o.dte <= 21:
            warnings.append(f"{o.description} is at {o.dte} DTE: consider closing or rolling.")

    symbol_weights = {h.symbol: h.weight_pct for h in holdings}
    drift = [
        Drift(
            kind=t.kind,
            name=t.name,
            target_pct=t.target_pct,
            actual_pct=(sector_weights if t.kind == "sector" else symbol_weights).get(t.name, 0.0),
        )
        for t in targets
    ]

    return PortfolioReport(
        total_value=total,
        cash=account.cash,
        buying_power=account.buying_power,
        holdings=holdings,
        options=options,
        sector_weights=sector_weights,
        effective_positions=effective_positions,
        net_delta_by_symbol=dict(net_delta),
        csp_collateral=csp_collateral,
        drift=drift,
        warnings=warnings,
    )
