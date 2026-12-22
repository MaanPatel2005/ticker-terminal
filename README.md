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
| 2 | Company pages & news | ⏳ Next |
| 3 | Market overview & economic data | |
| 4 | Paper trading & watchlists | |
| 5 | Screener | |
| 6 | Alerts | |
| 7 | Scaling, Docker & hardening | |
| 8 | Forecasting | |

## Tech stack

- **Backend:** Python 3.13, FastAPI, Pydantic Settings, yfinance, pandas, httpx · pytest, respx, ruff, mypy
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, TradingView
  Lightweight Charts, Lucide icons, IBM Plex · Vitest,
  React Testing Library, MSW, oxlint, Prettier
- **CI:** GitHub Actions (lint, type check, tests, and build on every push and pull request)

## Features so far

- **Ticker search** over the S&P 500 and common ETFs (press `/` to focus it)
- **Stock pages** with price, change, key stats, and a chart: line or candles, 8 ranges from 1D to
  all time, and SMA, EMA, Bollinger Bands, RSI, and MACD
- **Home market snapshot:** S&P 500 chart, the 11 sectors ranked by today's move, popular tickers
- **"?" help** next to every financial term: what it is, how it's calculated, why it matters
- Light and dark themes
- Backend caching with "serve stale data if the provider is down", plus an optional Finnhub fallback

## Getting started

**Prerequisites:** Python 3.13+, Node 24+, git.

### 1. Backend (terminal 1)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # optional: add a free Finnhub key as a backup quote source
uvicorn app.main:app --reload
```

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
```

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
- Design pass guided by [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky

## License

[MIT](LICENSE)
