# Stonks

A personal options and portfolio co-pilot for a Robinhood account: wheel and iron-condor screeners, position tracking, diversification checks, and a market overview with strategy suggestions by time horizon and VIX regime.

**Suggestions only, not financial advice.** Every order will need your explicit confirmation.

## Layout

```
backend/   Python FastAPI service: broker adapters, market data, analytics engines
mobile/    Expo (React Native) app for iOS, Android and web
```

## Status

| Phase | What | State |
|---|---|---|
| 1 | Foundation: backend, broker adapters (paper + read-only Robinhood), portfolio analytics, app shell | ✅ done |
| 2 | Market overview: indicators, VIX regime, daily IV snapshots, AI narrative | ✅ done |
| 3 | Wheel screener and cycle tracker | next |
| 4 | Iron condor / spread screener and management alerts | |
| 5 | Strategy playbook by horizon, FiguringOutMoney TA presets, backtests | |
| 6 | Semi-auto orders: preview, guardrails, confirm | |
| 7 | Rebalancing and push alerts | |

## Run it locally

### Backend

Needs [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env          # then set APP_API_TOKEN
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

API docs are at http://localhost:8000/docs. The default `BROKER=paper` serves a simulated account from `app/broker/paper_seed.json`.

Tests and lint:

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

### App

```bash
cd mobile
npm install
npm run web        # browser
npm start          # then scan the QR code with Expo Go on your phone
```

In the app, open **Settings** and enter the backend URL and your `APP_API_TOKEN`.

Checks: `npm run typecheck` and `npm run lint`.

## Connecting your real Robinhood account

There is no official Robinhood API for stocks or options. The backend uses [robin_stocks](https://github.com/jmfernandes/robin_stocks), which calls Robinhood's private API. Expect it to break occasionally. When it does, the app shows an "advisory mode" banner and keeps working without account data.

1. In Robinhood, set up MFA with an **authenticator app**. When it shows the setup key, save that base32 secret.
2. In `backend/.env` set `BROKER=robinhood`, `RH_USERNAME`, `RH_PASSWORD`, `RH_TOTP_SECRET`.
3. Restart the backend. The Robinhood adapter is read-only for now. Order placement comes in Phase 6, behind `LIVE_TRADING`.

**Security:** the backend holds credentials that control your brokerage account.
- Run it only on a machine you control.
- Never expose port 8000 to the internet.
- To use the app from your phone, put the machine and the phone on [Tailscale](https://tailscale.com) and run `tailscale serve --bg 8000`. This shares the API with your own devices only.

## Docker

```bash
cp backend/.env.example backend/.env   # edit it
docker compose up -d --build
```

The SQLite database lives in the `stonks-data` volume. The Dockerfile has not been test-built yet.

## Market overview (Phase 2)

The Overview tab shows:

- **VIX regime:** calm below 15, normal 15–20, elevated 20–30, stressed above 30. Alongside it: the VIX/VIX3M term structure (backwardation means near-term fear), VVIX, the 1-year percentile, and whether VIX is above its 5-day average.
- **Trend for each horizon,** for SPY, QQQ and IWM. Each read lists the reasons behind it.
  - Short (days to weeks): 5-day SMA, 8/21 EMA, MACD, RSI.
  - Intermediate (weeks to months): 50-day SMA and its slope, 20 vs 50.
  - Long (months to years): 200-day SMA, golden/death cross, 10-month SMA, drawdown from the high.
- **Sector breadth:** the share of the 11 SPDR sector ETFs above their 50- and 200-day SMAs, plus 1-month leaders and laggards.
- **Volatility rank** for your watchlist and holdings. Free data has no IV history, so the backend records ~30-day ATM IV every weekday after the close, from Robinhood option chains. Until about 3 months of snapshots exist, rank uses 20-day historical volatility instead, marked with `*`. On the paper broker only historical volatility is recorded.
- **Daily brief:** written by Claude from the computed numbers. It needs `ANTHROPIC_API_KEY`, makes one API call per day, and the result is stored. The model only sees the numbers above and is told not to predict prices or recommend trades.

To take a snapshot now instead of waiting for 4:30pm: `curl -X POST -H "Authorization: Bearer $APP_API_TOKEN" localhost:8000/market/volatility/snapshot`.

**Not built yet:** the gamma flip line (FiguringOutMoney uses it). It needs options open-interest data across the whole chain, which free sources don't provide.

## Data sources

- **Price history and VIX:** Yahoo Finance via `yfinance`. It's free and delayed, and sometimes rate-limited.
- **Positions and option chains:** Robinhood via `robin_stocks`.

Both sit behind small interfaces (`app/data/base.py`, `app/broker/base.py`), so a paid provider such as Tradier or Polygon can replace them later.
