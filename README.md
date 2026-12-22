# Ticker Terminal

[![CI](https://github.com/MaanPatel2005/ticker-terminal/actions/workflows/ci.yml/badge.svg)](https://github.com/MaanPatel2005/ticker-terminal/actions/workflows/ci.yml)

A personal, web-based market terminal for learning trading, finance, and full-stack engineering:
quotes and charts, company pages, news, market overview, economic data, a paper-trading
simulator, a screener, and alerts. All data comes from free, delayed sources.

> **Disclaimer:** Educational project. Not financial advice. No real trades are placed. Not
> affiliated with any commercial terminal provider.

See [PLAN.md](PLAN.md) for the full requirements and roadmap.

## Status

| Phase | Scope | Status |
|---|---|---|
| 0 | Foundation, tooling, CI | ✅ Done |
| 1 | Search, quotes & charts | ✅ Done |
| 2 | Company pages & news | ✅ Done |
| 3 | Market overview & economic data | ✅ Done |
| 4 | Paper trading & watchlists | ✅ Done |
| 5 | Screener | ✅ Done |
| 6 | Alerts | ✅ Done |
| 7 | Scaling, Docker & hardening | ✅ Done |
| 8 | Forecasting | ✅ 8a done (models, backtests, decomposition); 8b optional |

## Tech stack

- **Backend:** Python 3.13, FastAPI, Pydantic Settings, SQLAlchemy, Alembic, APScheduler, yfinance,
  pandas, statsmodels, httpx, prometheus-client · pytest, respx, ruff, mypy
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, TradingView
  Lightweight Charts, Lucide icons, IBM Plex · Vitest,
  React Testing Library, MSW, Playwright, oxlint, Prettier
- **Infrastructure:** Docker Compose, Postgres 17, Redis 7, nginx
- **CI:** GitHub Actions (lint, type check, tests, and build on every push and pull request; Postgres
  tests against a real database; Playwright browser tests on fake data; Docker image builds)

## Features so far

- **Ticker search** over the S&P 500 and common ETFs (press `/` to focus it)
- **Stock pages** with price, change, key stats, and a chart: line or candles, 8 ranges from 1D to
  all time, and SMA, EMA, Bollinger Bands, RSI, and MACD
- **Company details:** About (sector, industry, employees, headquarters), valuation stats (P/E,
  forward P/E, EPS, dividend yield, beta), and ETF facts (expense ratio, fund assets)
- **Financial statements:** income statement, balance sheet, and cash flow, annual or quarterly
- **News** for each stock and for the market
- **Market page:** major indices, S&P 500 breadth, top gainers / losers / most active, sector
  returns over 1D / 1W / 1M / YTD, and a heat map of all 503 stocks
- **Economy page:** the Treasury yield curve (today, a month ago, a year ago) and the Fed funds
  rate, inflation, unemployment, GDP growth, 10-year yield, and 10Y–2Y spread with history
- **Paper trading:** $100,000 of pretend money; market, limit, and stop orders (day or good 'til
  cancelled); short selling and covering with collateral; a configurable commission; positions with
  gains and losses, order and trade history, and account reset. Orders wait outside market hours
  and fill once their conditions are met
- **Screener:** filter all 503 S&P 500 stocks by sector, market cap, valuation, dividend yield,
  beta, returns, and distance from the 52-week high; start from strategy presets; save screens.
  The data is rebuilt every weekday after the close
- **Price alerts:** get notified when a stock reaches a price or moves more than a set percent in a
  day; a notification bell in the top bar, pop-ups for new alerts, and an Alerts page
- **Performance vs the S&P 500:** a chart of the paper account's return since the start, next to
  SPY over the same period, from a snapshot saved after every market close
- **Watchlists:** create, rename, and delete lists; add symbols from any stock page
- **Market clock** in the top bar: open, pre-market, after hours, or closed, with a countdown
- **Home market snapshot:** S&P 500 chart, the 11 sectors ranked by today's move, market news,
  popular tickers
- **"?" help** next to every financial term: what it is, how it's calculated, why it matters
- Light and dark themes
- Backend caching with "serve stale data if the provider is down", plus an optional Finnhub fallback
- **Forecasts:** for any stock or economic series, four models (naive, drift, exponential smoothing,
  ARIMA) with 80% ranges, each scored by a rolling backtest against the naive guess, plus a
  trend and seasonality breakdown for economic data
- **Live updates:** prices on screen, new alerts and account changes arrive over a WebSocket
  instead of waiting for the next refresh
- **Logs and metrics:** each request is logged once with an id and its duration (JSON in Docker),
  and Prometheus metrics are served at `/api/metrics`

## Run with Docker (everything at once)

**Prerequisite:** Docker Desktop.

```bash
docker compose up --build
```

Then open http://localhost:8080. This starts five containers:

| Service | What it does |
|---|---|
| `frontend` | nginx serving the built React app, forwarding `/api` to the backend |
| `backend` | FastAPI (API docs at http://localhost:8000/docs); applies database migrations on startup |
| `worker` | Runs the scheduled jobs: order matching, alerts, equity snapshots, screener rebuilds |
| `postgres` | The database (data kept in a Docker volume) |
| `redis` | A cache shared by the backend and the worker, and the channel that carries live events from the worker to the browser |

Optional API keys are read from `backend/.env` if it exists. Stop with `docker compose down`
(add `-v` to also delete the database volume and start fresh).

## Getting started (without Docker)

**Prerequisites:** Python 3.13+, Node 24+, git.

### 1. Backend (terminal 1)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # optional: Finnhub key, SEC contact string, FRED key
uvicorn app.main:app --reload
```

On startup the API creates or upgrades its SQLite database (`backend/ticker_terminal.db`, git-ignored)
with Alembic migrations. After changing `app/db/models.py`, create a migration with
`alembic revision --autogenerate -m "describe the change"`.

The API runs at http://localhost:8000 and its interactive docs at http://localhost:8000/docs.

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The top-right indicator turns green ("API v…") when the frontend
can reach the backend.

## Running checks locally

The same checks run in CI:

```bash
# backend/ (with the venv active)
ruff check . && ruff format --check . && mypy && pytest --cov=app

# frontend/
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build

# frontend/ end-to-end tests in a real browser (first time: npx playwright install chromium)
npm run e2e
```

The end-to-end tests start their own backend with `DATA_PROVIDER=fake` (made-up prices, no
network) and a throwaway database, so they never touch your account. You can run the app on
fake data yourself the same way: `DATA_PROVIDER=fake uvicorn app.main:app`. The demo uses its own
database (`backend/ticker_terminal_demo.db`), and the app refuses to start fake data on the live
database or the reverse, so made-up prices never touch your real paper account.

## Project layout

```
backend/    FastAPI app (app/), tests (tests/), requirements*.txt
frontend/   React app (src/), tests live next to the code (*.test.tsx)
.github/    CI workflow
PLAN.md     Requirements, decisions, and roadmap
```

## Credits

- Charts: [TradingView Lightweight Charts](https://www.tradingview.com/lightweight-charts/) (Apache 2.0)
- Market data: Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance), personal use only
- Financial statements: [SEC EDGAR](https://www.sec.gov/edgar) XBRL company facts (optional)
- News: [Finnhub](https://finnhub.io) (optional) and Yahoo Finance
- Economic data: [FRED](https://fred.stlouisfed.org), Federal Reserve Bank of St. Louis
- Market calendar: [pandas-market-calendars](https://github.com/rsheftel/pandas_market_calendars)
- Forecasting models: [statsmodels](https://www.statsmodels.org) (BSD 3-Clause)
- Design pass guided by [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky

## License

[MIT](LICENSE)
