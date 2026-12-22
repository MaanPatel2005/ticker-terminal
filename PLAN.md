# Ticker Terminal — Project Plan & Requirements

> A personal, web-based financial terminal for learning trading, finance, and full-stack engineering.
> Inspired by professional market terminals, with its own name, branding, and design.

| | |
|---|---|
| **Owner / PM** | You |
| **Developer** | Claude |
| **Status** | Phase 8a complete (forecasting) — 8b (regression on macro series) optional next |
| **Last updated** | 2026-12-21 |

---

## 1. Goals

1. **Learn full-stack engineering** by building a system that starts as a simple monolith and grows one deliberate step at a time (caching → background jobs → Redis → WebSockets → Docker → Postgres).
2. **Learn trading and finance** through a paper-trading simulator and built-in "?" explanations on every financial term.
3. **Build a portfolio piece**: a public GitHub repo with tests, CI, and clear docs.
4. **Zero cost.** No paid data, no paid hosting, no paid services. Every phase must run for $0.

### Non-goals (for now)
- Multiple users, login, or authentication
- Real-money trading or brokerage connections
- Paid or truly real-time data feeds
- Cloud hosting (runs on your laptop only)
- Crypto, FX, options, futures
- Keyboard command bar / multi-panel layouts (later phases)

---

## 2. Key Decisions (Decision Log)

| # | Decision | Choice | Reason |
|---|---|---|---|
| D1 | App type | Web app, mouse-first dashboard | Familiar UX; command bar can be added later |
| D2 | Layout | One main view at a time | Simpler to start; multi-panel later |
| D3 | Users | Single user, no login | Not scaling to others yet; `user_id` can be added later |
| D4 | Asset classes | US stocks & ETFs | Start narrow |
| D5 | Data | Free sources only; delayed (~15 min) is acceptable | Zero cost |
| D6 | Backend | Python 3.13 + FastAPI | Your strongest language |
| D7 | Frontend | React + TypeScript + Vite + Tailwind CSS | Industry standard, fast styling |
| D8 | Python tooling | `pip` + `venv`, `requirements.txt` | You're comfortable with them |
| D9 | Database | SQLite (Phase 4) → Postgres (Phase 7) | One file is enough for one user; switching is a learning step |
| D10 | Portfolio | Paper-trading simulator (Investopedia-style) | Learn trading without risking money |
| D11 | Order features | Market, limit, stop-loss, short selling, commissions, account reset — all included | PM request |
| D12 | Screener universe | S&P 500 only | Fits free API limits; Dow / all-US in Phase 9+ |
| D13 | Alerts | In-app only | No email spam; email later |
| D14 | Learning aids | "?" help button next to financial terms | Explains *what it is* and *why it matters* |
| D15 | Testing | Tests for every feature; CI on every push | Prevent regressions; realistic workflow |
| D16 | Repo | Public GitHub repo | Portfolio + unlimited free GitHub Actions minutes |
| D17 | Hosting | Local only; Docker locally in Phase 7; cloud is optional & later | Zero cost |
| D18 | Forecasting | Phase 8 | Learn the models first |
| D19 | Name | **Ticker Terminal** | Original name, not a trademark |
| D20 | License | MIT | Standard permissive license for a public portfolio repo |
| D21 | Frontend lint | oxlint + Prettier (Vite's current default) instead of ESLint | Faster, less config |
| D22 | Visual direction | Set with the `unslop` design skill (see §6.12) | Avoid a generic, AI-template look |
| D23 | Symbol universe in Phase 1 | Only symbols in `backend/data/symbols.csv` (S&P 500 + 38 ETFs); others return 404 without an API call | Protects free rate limits; clear errors |
| D24 | History provider | yfinance only (Finnhub candles are a paid feature); Finnhub is the quote fallback when a key is set | Free tiers |
| D25 | Phase 2 sources | Profiles: yfinance → Finnhub. Statements: SEC EDGAR (when `SEC_USER_AGENT` is set) → yfinance. News: Finnhub (when key is set) → yfinance | Works with zero setup; better sources switch on when configured |
| D26 | Stock page layout | One scrolling page (chart, About, Financials, News) instead of tabs | Easier to read; matches the approved design direction |
| D27 | Statement periods | Show the 5 latest fiscal years or 8 latest quarters; derive missing quarters (incl. Q4) from SEC year-to-date totals; hide empty rows/periods | 10-Qs report cash flow year-to-date and Q4 is never filed on its own |
| D28 | Heat map layout | Equal-size tiles grouped by sector, instead of a treemap sized by market cap | Market caps for 500 stocks need ~500 extra calls; sizing by cap can come with the Phase 5 nightly snapshot |
| D29 | S&P 500 snapshot | One batch download for all 503 stocks, served stale-while-revalidate (5 min when trading, 30 min when closed) | The download takes 10–15 s; pages should never wait on it after the first load |
| D30 | Economic data source | FRED public CSV (no key); the FRED API is used first when `FRED_API_KEY` is set | Works with zero setup |
| D31 | Index quotes | Real index symbols (^GSPC, ^IXIC, ^DJI, ^RUT, ^VIX) for levels; each card links to the ETF that tracks it for charts | Indexes are not tradable; the ETFs already have full stock pages |
| D32 | Money storage | Exact decimals everywhere; a `Money` column type stores decimal strings on SQLite and NUMERIC on Postgres; the API sends money as strings | Floats drift by fractions of a cent |
| D33 | Schema changes | Alembic migrations, applied automatically on startup; a test fails if models and migrations drift apart | Safe upgrades and an easy Postgres switch |
| D34 | Queued orders | Market orders placed outside regular hours wait and fill at the next open (job runs every 60 s); queued buys reserve estimated cost × 1.05 | Realistic, and buying power cannot be spent twice |
| D35 | Phase 4 split | 4a (this): account, market orders, positions, history, reset, watchlists. 4b: limit/stop orders, shorts, day/GTC. 4c: equity snapshots and performance vs SPY | Smaller, reviewable PRs |
| D36 | Fill prices | Fills need a quote that traded in the current regular session; until one arrives, orders wait | Prevents fills at yesterday's close when the market opens |
| D37 | Short selling | Cash must stay at least 150% of short market value (Reg T initial margin); no borrow fees; cannot hold long and short in the same symbol | Realistic but simple; no unlimited-loss surprises |
| D38 | Cost basis | Store each position's total cost; partial closes take a proportional share, full closes take the rest | No cents lost to rounding an average |
| D39 | Today's change | Account value now minus its value at the previous close, reconstructed from today's trades | Buying a stock that already rose today is not a gain |
| D40 | Performance tracking | A job saves one equity snapshot per trading day, 5+ minutes after the close; the chart is percent return since start or reset vs SPY from its last close before the start, plus a live point for today | Answers "would I have done better buying the index?" |
| D41 | Trusted trade times | Quotes carry `traded_at` separately from display time; fills require a trade time from the current session | A quote without a trade time may be yesterday's close |
| D42 | Safe downgrades | Migrations refuse to roll back when data cannot be represented safely in the older schema | Never silently turn a limit order into a market order |
| D43 | Screener data | Rebuilt weekdays at 5:15 PM ET (plus an hourly catch-up if missing, old, or failed): one chunked batch of 2 years of daily bars + one fundamentals request per stock; stored as floats in `screener_row` and queried with SQL | Instant screening regardless of how slow the free sources are |
| D44 | Rate limits | Batch downloads go out in chunks of 100 with pauses; failed symbols and fundamentals are retried once; a stock without fresh data keeps its previous row | Yahoo rate-limits bursts; partial failures must never shrink the universe |
| D45 | Equity snapshots | Saved only between the close (+20 min for delayed quotes) and the next open, only with closing prints for every holding and SPY, and published under the trading lock | A snapshot must reflect that day's close exactly |
| D46 | Migrations on SQLite | Run in one transaction (manual BEGIN), so a refused or failing migration changes nothing | Partial downgrades lost data |
| D47 | Alerts | Conditions: price at or above, price at or below, or a daily move of at least X% either way; checked every minute during regular hours with trusted session quotes; fire once, then re-arm | Simple, predictable, and never fires on yesterday's close |
| D48 | Notifications | Stored in a `notification` table, polled by the frontend every 30 s, with pop-ups for ones that arrive while the app is open; kept (unlinked) when their alert is deleted | WebSockets replace polling in Phase 7 |
| D49 | User data on downgrade | Migrations refuse to roll back while saved screens or alerts exist; market data that can be rebuilt (screener rows, snapshots) is not protected the same way | Never silently delete what the user typed |
| D50 | Screener prices | Built only from settled sessions and split-adjusted (not dividend-adjusted) closes; a failed build is retried within the hour | "Last close" and "price return" must mean exactly that |
| D51 | Phase 7 split | 7a: Docker Compose, Postgres, a separate worker, Redis cache. 7b: WebSocket live updates, Playwright end-to-end tests, structured logs and metrics | Smaller, reviewable PRs |
| D52 | Processes | In Docker the API runs with `ENABLE_JOBS=false` and applies migrations; a worker container (`python -m app.worker`) runs all scheduled jobs and starts after the API is healthy | Slow jobs never compete with web requests; one place runs migrations |
| D53 | Cross-process locking | On Postgres the trading lock also takes a Postgres advisory lock on its own connection | The API and worker are separate processes; fills, resets, and snapshots must still never overlap |
| D54 | Shared cache | Redis when `REDIS_URL` is set (pickled values, private network only), in-memory otherwise; Redis outages fall back to direct fetches | Both processes reuse each other's quotes and stay within free API limits |
| D55 | Database in Docker | Postgres 17; SQLite stays the default for running without Docker; a CI job runs migrations, money, and lock tests against real Postgres | The Money type and migrations were designed for this switch |
| D56 | Live updates | One WebSocket per tab (`/api/ws`). The API checks the quotes its clients watch every 5 s and pushes only changed ones; services publish `notification` and `account_changed` events on an event bus (Redis pub/sub in Docker, in-process otherwise) that every API process forwards to its clients. Pages keep polling as a fallback | Works with the free delayed data we already use; the Finnhub trade stream would add a second quote source and a symbol limit for little gain at 15-minute delays |
| D57 | Fake data mode | `DATA_PROVIDER=fake` swaps every network source for made-up, deterministic data (stable price per symbol plus a slow wave) | End-to-end tests and offline demos never depend on Yahoo or rate limits |
| D58 | End-to-end tests | Playwright (Chromium) clicks through search, a trade, a watchlist, an alert, the screener and the live connection against the backend in fake data mode with a throwaway SQLite file; a separate CI job | Catches what unit tests cannot, such as an overlay hidden under the chart |
| D59 | Observability | Every request gets an id (nginx's, or a new one), is logged once with route, status and duration, and is counted in Prometheus metrics at `GET /api/metrics` by route template; provider failures and live clients are counted too. `LOG_FORMAT=json` in Docker | Standard tools can search the logs and graph the metrics; templates keep the number of series small |
| D61 | Forecasting models | Naive, drift, damped-trend exponential smoothing (ETS) and ARIMA(p,1,q) with drift (p, q ≤ 2, picked by AIC); statsmodels. No Prophet | Simple baselines first, so every model has to beat “nothing changes”; Prophet needs a compiler toolchain for little gain on these series |
| D62 | Forecast evaluation | Rolling-origin backtests (up to 5 origins, one horizon apart; ARIMA re-selects its order at each origin) scored by MAE, RMSE, MAPE, 80% interval hit rate and skill vs naive; the best model is the lowest MAE, and an edge under 5% is called “essentially no better” | Out-of-sample errors are the honest measure; no information from the future leaks into a test |
| D63 | Forecast data | Stocks: one year of settled daily closes, modelled as log prices, dated on future NYSE sessions. Economy: 15 years at the series’ own monthly/quarterly spacing (daily yields become monthly averages), with an STL trend/seasonal breakdown. Results cached for an hour | Log prices keep intervals positive and treat moves proportionally; calendars keep dates real |
| D64 | Demo isolation | Redis keys and the event channel are split by data source; fake data defaults to its own database; every database is tagged with its data source and the app refuses to start on a mismatch | Made-up prices must never reach the real paper account (review of #13) |
| D60 | Shared job status | The screener's "building" flag and last error live in a `job_status` table, claimed with a conditional update and treated as stale after 30 minutes | The API and the worker are different processes; both must see the same status and never build twice |

---

## 3. Architecture

### 3.1 Starting architecture (Phases 0–6)

```mermaid
flowchart LR
    U[You in browser] --> FE[React frontend<br/>Vite dev server :5173]
    FE -->|REST /api/*| BE[FastAPI backend :8000]
    BE --> C[(In-memory TTL cache)]
    BE --> DB[(SQLite file)]
    BE --> S[APScheduler<br/>background jobs]
    S --> DB
    BE --> P[Data provider layer]
    P --> YF[yfinance]
    P --> FH[Finnhub free]
    P --> SEC[SEC EDGAR]
    P --> FRED[FRED]
```

A single backend process, a single database file, and a single frontend. Easy to run and easy to understand.

### 3.2 Target architecture (end of Phase 7)

```mermaid
flowchart LR
    U[Browser] --> FE[Frontend container<br/>nginx serving built React]
    FE -->|REST + WebSocket| BE[FastAPI container]
    BE --> R[(Redis<br/>cache + pub/sub)]
    BE --> PG[(Postgres)]
    W[Worker container<br/>scheduled jobs] --> PG
    W --> R
    BE --> P[Providers]
    W --> P
```

Every new piece gets added in response to a specific problem we actually hit, and the plan lists that problem in each phase.

### 3.3 Core design principles

1. **Provider abstraction.** All external data goes through a `MarketDataProvider` interface. If yfinance breaks, we swap or fall back to Finnhub without touching the rest of the app.
2. **Cache first.** Free APIs have rate limits (Finnhub: 60 calls/min). Every provider call is cached with a TTL suited to the data:

   | Data | TTL |
   |---|---|
   | Quotes | 30–60 s |
   | Intraday history | 5 min |
   | Daily history | 1 h |
   | News | 5 min |
   | Company profile / financials | 24 h |
   | FRED economic series | 12 h |

3. **Layered backend.** `routers` (HTTP) → `services` (business logic) → `providers` / `repositories` (data). Business logic is testable without HTTP or the network.
4. **Show the delay honestly.** Every price shows an "as of" timestamp and a "Delayed" badge.
5. **Tests never hit the network.** All external APIs are mocked in tests.

---

## 4. Repository Structure

```
ticker-terminal/
├── README.md
├── PLAN.md
├── .gitignore
├── LICENSE
├── .github/
│   └── workflows/
│       └── ci.yml               # lint + type-check + tests (backend & frontend)
├── backend/
│   ├── .env.example             # FINNHUB_API_KEY=, FRED_API_KEY=, SEC_USER_AGENT=
│   ├── requirements.txt
│   ├── requirements-dev.txt     # pytest, ruff, mypy, respx, freezegun, etc.
│   ├── pyproject.toml           # ruff / mypy / pytest config only (no packaging)
│   ├── alembic/                 # DB migrations (from Phase 4)
│   ├── data/
│   │   └── sp500.csv            # S&P 500 constituents (symbol, name, sector)
│   ├── app/
│   │   ├── main.py              # FastAPI app factory
│   │   ├── core/                # config (pydantic-settings), logging, cache
│   │   ├── api/routers/         # quotes.py, company.py, news.py, market.py,
│   │   │                        # econ.py, trading.py, watchlists.py,
│   │   │                        # screener.py, alerts.py
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── services/            # business logic (order engine, screener, ...)
│   │   ├── providers/           # yfinance, finnhub, sec_edgar, fred
│   │   ├── db/                  # SQLAlchemy models, session, repositories
│   │   └── jobs/                # scheduled jobs (order matching, alerts, snapshots)
│   └── tests/
│       ├── unit/
│       ├── integration/         # API tests with TestClient + test DB
│       └── fixtures/            # recorded JSON responses from providers
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── src/                     # tests live next to code as *.test.tsx
    │   ├── index.css            # Tailwind v4 import + design tokens (@theme)
    │   ├── main.tsx
    │   ├── App.tsx              # layout + router
    │   ├── api/                 # typed API client
    │   ├── hooks/               # TanStack Query hooks (useQuote, useHistory, ...)
    │   ├── components/          # TickerSearch, PriceChart, HelpTip, DataTable, ...
    │   ├── pages/               # Home, Security, Market, Economy, Portfolio,
    │   │                        # Screener, Alerts
    │   ├── help/
    │   │   └── glossary.ts      # content for every "?" HelpTip
    │   └── test/                # Vitest setup, MSW fake API, render helpers
```

---

## 5. Data Sources (all free)

| Need | Primary | Fallback | Notes |
|---|---|---|---|
| Quotes & price history | **yfinance** | Finnhub `/quote`, `/stock/candle` | yfinance is unofficial and can break; personal, non-commercial use only |
| Company profile | Finnhub `/stock/profile2` | yfinance `.info` | |
| Key metrics (P/E, EPS, margins…) | Finnhub `/stock/metric` | yfinance | |
| Financial statements | **SEC EDGAR** XBRL "company facts" API | yfinance | Official, free; requires a User-Agent header with a contact string (stored in `.env`, never committed) |
| News | Finnhub `/company-news`, `/news` | — | Headlines + links |
| Economic data | **FRED** API | — | Free API key |
| S&P 500 list | Static `sp500.csv` in repo | — | Updated manually a few times per year |
| Market hours/holidays | `pandas-market-calendars` | — | Needed for realistic order fills |
| Near-live prices (Phase 7) | Finnhub WebSocket (free tier) | Polling | Free tier limits the number of symbols |

**API keys** (free sign-ups): Finnhub, FRED. These go in `backend/.env`, which is git-ignored. **Never commit keys to the public repo.**

---

## 6. Feature Requirements

### 6.1 Ticker search & Security page
- Search box (top bar, always visible) with autocomplete over S&P 500 plus common ETFs.
- Security page sections (one scrolling page): **Chart · About · Financials · News**, with key stats in the right rail.
- Header: symbol, name, last price, change, % change, "as of" time, Delayed badge.

### 6.2 Charts
- Candlestick + volume (TradingView **Lightweight Charts**, Apache-2.0).
- Ranges: 1D, 5D, 1M, 6M, YTD, 1Y, 5Y, Max.
- Indicators: SMA(20/50/200), EMA, RSI(14), MACD, Bollinger Bands — computed in the backend (pandas) so they are unit-testable.

### 6.3 Company pages
- Profile (sector, industry, employees, description, website).
- Key stats: market cap, P/E, forward P/E, EPS, dividend yield, beta, 52-week range, avg volume.
- Financial statements: income statement, balance sheet, cash flow (annual & quarterly), with simple trend charts.

### 6.4 News
- Per-ticker news on the Security page.
- General market news on the Home page.

### 6.5 Market overview
- Major indices: S&P 500, Nasdaq Composite, Dow, Russell 2000, VIX (index levels; charts via SPY, QQQ, DIA, IWM).
- Sector performance using the 11 SPDR sector ETFs (XLK, XLF, XLE…).
- Top gainers / losers / most active within the S&P 500.
- Sector heat map (equal tiles grouped by sector, colored by % change; see D28).

### 6.6 Economic data
- Yield curve (3M, 2Y, 5Y, 10Y, 30Y Treasuries), plus the 10Y–2Y spread.
- Fed funds rate, CPI (YoY), unemployment rate, real GDP growth.
- Each with a historical chart and a "?" explanation.

### 6.7 Paper trading simulator (Investopedia-style)
**Account**
- Starting cash: **$100,000** (configurable on reset).
- **Reset account** button: wipes positions, orders, and history and restores starting cash (requires confirmation).
- **Commissions:** flat fee per trade, configurable in Settings (default **$1.00**; set to $0 to disable).

**Order types**
| Type | Behavior |
|---|---|
| **Market** | During market hours: fills at the latest (delayed) price. Outside market hours: queued and filled at the next open. |
| **Limit** | Buy fills when price ≤ limit; sell fills when price ≥ limit. Stays open until filled or cancelled (Day or GTC). |
| **Stop-loss** | When the price crosses the stop, it becomes a market order. |
| **Short sell / Buy to cover** | Sell shares you don't own; profit if the price falls. |

**Simplified rules (documented in the UI so you learn the real-world equivalents)**
- Buying requires enough cash (no margin borrowing for longs in v1).
- Shorting requires **150% of the short value** in equity (mirrors the Reg T initial margin requirement). No borrow fees in v1.
- Fractional shares: no (whole shares only).
- Fills use delayed data. The UI explains this, because it's a lesson in itself (slippage, stale quotes).

**Portfolio views**
- Positions: qty, avg cost, last price, market value, unrealized P&L ($/%), day change.
- Orders: open / filled / cancelled, with a cancel button.
- Transaction history.
- Performance: account equity over time vs **SPY** benchmark; total return, realized vs unrealized P&L.

### 6.8 Watchlists
- Multiple named watchlists; add/remove symbols; columns: last, change, % change, volume.

### 6.9 Screener (S&P 500)
- Filters: sector, market cap, price, P/E, forward P/E, dividend yield, % change (1D / 1M / YTD / 1Y), distance from the 52-week high, average volume, beta. Strategy presets: mega caps, value, dividend, momentum, near 52-week high, low volatility.
- Sortable results table; click a row to open the Security page.
- Data comes from a **nightly snapshot job**, not live calls (≈500 symbols would blow the rate limits).
- Saved screens (name + filter set).

### 6.10 Alerts (in-app)
- Conditions: price at or above X, price at or below X, or a daily move of at least X% (up or down).
- Checked by a background job every minute during market hours.
- When triggered: notification bell badge + toast + alerts history. Alert auto-disables after firing (re-arm option).

### 6.11 "?" Help system
- Reusable `<HelpTip term="pe_ratio" />` component: a small "?" button next to a term.
- Clicking opens a popover with: **What it is** (1–2 sentences), **How it's calculated** (if applicable), **Why it matters** (how traders/analysts use it), and optionally **Watch out for** (common misreadings).
- All content lives in `frontend/src/help/glossary.ts`, which is easy to read and extend.
- A test ensures every `term` used in the UI has a glossary entry.
- Covers: every key stat, every indicator, order types, short selling, margin, P&L terms, economic series, screener fields.

### 6.12 Look & feel
Direction (set with the `unslop` design skill, approved 2026-12-21):
- **Character:** exact, unhurried, instructive.
- **World:** the stock tables of a newspaper's financial pages and the ticker tape.
- **Moments:** the main price chart (hovering updates the big price) and the price itself, set large.
- **Signature:** a mono time stamp on every live figure, e.g. `Dec 21, 4:00 PM ET · delayed`, using the last trade time.

Rules:
- Graphite neutral ramp in light and dark themes; three text roles (primary, secondary, muted); hairline borders.
- One teal accent, used only for selection and focus. Green/red only mean up/down.
- IBM Plex Sans (interface) + IBM Plex Mono (stamps, axis labels, meta), weights 400–500, bundled locally.
- Lucide icons at 16–18px, stroke 1.5.
- Radius by size: 6 small buttons, 8 inputs, 12–16 cards. No full pills.
- Top bar: logo (flat OHLC-bar glyph + wordmark), search with `/` shortcut, text nav with an underline on the active page, status dot, theme toggle, settings.
- Content up to 1440px wide: main column + 320px right rail.
- Motion: color changes only, one easing curve, popovers fade and rise 4px.

---

## 7. Data Model (SQLite → Postgres)

| Table | Key columns |
|---|---|
| `account` | id, cash, starting_cash, commission_per_trade, created_at, reset_at |
| `position` | id, symbol, quantity (negative = short), avg_cost, opened_at |
| `order` | id, symbol, side (`buy`/`sell`/`short`/`cover`), type (`market`/`limit`/`stop`), quantity, limit_price, stop_price, time_in_force (`day`/`gtc`), status (`pending`/`filled`/`cancelled`/`rejected`), reject_reason, created_at, filled_at, fill_price, commission |
| `transaction` | id, order_id, symbol, side, quantity, price, commission, cash_after, executed_at |
| `equity_snapshot` | id, date, equity, cash, benchmark_close (SPY) |
| `watchlist` | id, name, created_at |
| `watchlist_item` | id, watchlist_id, symbol, added_at |
| `alert` | id, symbol, condition (`above`/`below`/`pct_change`), threshold, active, created_at, triggered_at |
| `notification` | id, alert_id, message, read, created_at |
| `screener_snapshot` | symbol, as_of, name, sector, price, market_cap, pe, div_yield, beta, chg_1d, chg_1m, chg_ytd, high_52w, low_52w, avg_volume |
| `saved_screen` | id, name, filters (JSON), created_at |

Migrations are managed with **Alembic** from day one of the database, so the Postgres switch in Phase 7 is a config change, not a rewrite.

---

## 8. API Outline (FastAPI, all under `/api`)

| Method & path | Purpose |
|---|---|
| `GET /health` | Health check |
| `GET /search?q=` | Ticker autocomplete |
| `GET /quotes/{symbol}` · `GET /quotes?symbols=` | Single / batch quotes |
| `GET /history/{symbol}?range=&interval=&indicators=` | OHLCV + indicators |
| `GET /company/{symbol}/profile` · `/stats` · `/financials?statement=&period=` | Company data |
| `GET /news?symbol=` | Company or market news |
| `GET /market/overview` · `/market/sectors` · `/market/movers` · `/market/heatmap` · `/market/status` | Market overview |
| `GET /econ/series/{id}` · `GET /econ/yield-curve` | Economic data |
| `GET /account` · `POST /account/reset` · `PATCH /account/settings` | Paper account |
| `GET /positions` · `GET /transactions` · `GET /performance` | Portfolio |
| `GET /orders` · `POST /orders` · `DELETE /orders/{id}` | Orders |
| `GET/POST/DELETE /watchlists[...]` | Watchlists |
| `POST /screener/query` · `GET/POST/DELETE /screener/saved[...]` | Screener |
| `GET/POST/PATCH/DELETE /alerts[...]` · `GET /notifications` · `POST /notifications/{id}/read` | Alerts |

FastAPI auto-generates interactive docs at `http://localhost:8000/docs`.

---

## 9. Testing & CI/CD Strategy

### Backend
- **pytest** with unit tests (services, indicators, order engine) and integration tests (FastAPI `TestClient` against a temporary SQLite DB).
- **respx / unittest.mock** to fake provider HTTP calls; recorded JSON fixtures in `tests/fixtures/`.
- **freezegun** to control time (market open/closed, order expiry).
- **ruff** (lint + format) and **mypy** (type checks).
- Coverage target: **≥ 80%** on `services/` and `jobs/`. The order engine must be thoroughly tested, since it's where money math lives.

### Frontend
- **Vitest + React Testing Library** for components and pages.
- **MSW (Mock Service Worker)** to mock the backend API.
- **oxlint + Prettier + `tsc -b`**.

### End-to-end (Phase 7)
- **Playwright** (`frontend/e2e/`, `npm run e2e`): home page and live connection, search → stock page, buy a share → portfolio, add to a watchlist, create an alert, screener results.
- Runs against the backend in **fake data mode** (D57) with a throwaway database, so it never depends on Yahoo.

### CI (GitHub Actions, free for public repos)
On every push and pull request:
1. Backend: install → ruff → mypy → pytest (with coverage report)
2. Frontend: install → oxlint → prettier → tsc → vitest → production build
3. Backend on Postgres: migrations, money and lock tests against a real Postgres service
4. End-to-end: Playwright in Chromium against fake data
5. Docker: compose file check and image builds
6. All jobs must pass to merge.

### Definition of Done (every phase)
- Feature works locally end-to-end.
- New code has tests; **all** tests pass locally and in CI.
- New financial terms have "?" glossary entries.
- README updated (how to run, what's new).
- Merged to `main` via a pull request (a realistic workflow, even solo).

### Git workflow
- `main` is always green.
- Feature branches: `phase-1/quote-page`, `phase-4/order-engine`, etc.
- Small PRs with descriptive messages; tag releases per phase (`v0.1.0` = Phase 1).

---

## 10. Phased Roadmap

Each phase lists **what we build**, **what you'll learn (engineering + finance)**, and **why** any new infrastructure is introduced.

### Phase 0 — Foundation & tooling
- Create the GitHub repo (public), `.gitignore`, `.env.example`, README.
- Backend: `venv`, FastAPI app, `/api/health`, config via `pydantic-settings`, logging.
- Frontend: Vite + React + TS + Tailwind, app shell (top bar, left nav, dark theme), React Router, TanStack Query.
- Vite dev proxy `/api` → `localhost:8000`.
- CI workflow running lint + tests for both sides.
- **Learn:** project structure, virtual environments, how a frontend talks to a backend, CI basics.

### Phase 1 — Search, quotes & charts
- S&P 500 + ETF symbol list, `/search`, ticker search with autocomplete.
- Provider interface + yfinance provider (+ Finnhub fallback).
- In-memory TTL cache (`cachetools`).
- Security page header (quote) + candlestick chart with ranges and indicators.
- `HelpTip` component + first glossary entries (OHLC, volume, SMA, RSI, MACD…).
- **Learn:** REST design, caching and *why* it's needed (rate limits), time-series data. Finance: candlesticks, volume, moving averages, momentum indicators.

### Phase 2 — Company pages & news
- Profile, key stats, financial statements (SEC EDGAR + Finnhub).
- Company and market news.
- **Learn:** normalizing messy external data, handling partial/missing data. Finance: reading the three financial statements, valuation ratios.

### Phase 3 — Market overview & economic data
- Indices, sector ETFs, market status (open/closed via market calendar).
- Movers (initially computed from batch quotes for the S&P 500, cached).
- Sector heat map.
- FRED integration: yield curve, Fed funds, CPI, unemployment, GDP.
- **Learn:** batching requests, aggregation, more chart types. Finance: sectors, breadth, the yield curve and inversions, inflation, how macro drives markets.

### Phase 4 — Paper trading & watchlists (first database)
- **Why a database now:** we need to remember state (cash, positions, orders) across restarts.
- SQLite + SQLAlchemy + Alembic; repository layer.
- **4a:** account, market orders, commissions, positions, transactions, reset, watchlists.
- **4b:** order engine with limit, stop-loss, short/cover, Day/GTC, market-hours queuing. First background job (APScheduler, every 60 s during market hours) to match pending orders.
- **4c:** daily equity snapshots, performance chart vs SPY.
- **Learn:** relational modeling, migrations, transactions/atomicity (cash and positions must update together), background jobs. Finance: order types, slippage, short selling and margin, P&L, benchmarking.

### Phase 5 — Screener
- **Why a nightly job:** screening 500 stocks live would exceed free API limits.
- Nightly snapshot job → `screener_snapshot` table (≈10 min run, rate-limited).
- Filter UI, sortable table, saved screens.
- **Learn:** batch/ETL jobs, rate limiting, querying and indexing. Finance: screening strategies (value, growth, momentum, dividend).

### Phase 6 — Alerts (in-app)
- Alerts CRUD, alert-checking job, notifications table, bell badge + toasts.
- Frontend polls `/notifications` every 30 s (WebSockets come in Phase 7).
- **Learn:** event-driven thinking, polling vs push. Finance: setting price levels, risk management.

### Phase 7 — Scaling, Docker & hardening
- **Redis:** shared cache + pub/sub (needed once we have more than one process).
- **Worker process:** move scheduled jobs out of the web server.
- **WebSockets:** the backend pushes changed quotes for the symbols on screen, new notifications and account changes to the browser (D56); pages keep polling as a fallback.
- **Postgres:** switch from SQLite (one config change thanks to SQLAlchemy + Alembic).
- **Docker Compose:** `frontend` (nginx), `backend`, `worker`, `redis`, `postgres`, started with one command (`docker compose up`).
- Playwright E2E tests in CI; structured logs; basic request metrics.
- **Learn:** containers, service separation, horizontal scaling concepts, push vs pull. **Cost: $0** (all local).

### Phase 8 — Forecasting
- **8a (done):** a Forecast page for any stock or the economic series. Four models (naive, drift, exponential smoothing, ARIMA) with 80% prediction intervals; rolling backtests with MAE, RMSE, MAPE, interval hit rate and skill vs naive; trend/seasonality decomposition (STL) for economic data. Every model and metric has "?" help. Linked from each stock page.
- **8b (optional):** regression on macro series (e.g. unemployment explained by the yield-curve spread with lags), and comparing it with the time-series models in the same backtest.
- **Learn:** why prices are close to a random walk, out-of-sample testing, error metrics, prediction intervals, decomposition.

### Phase 9+ — Backlog (only when requested)
- Expand universe: Dow 30, Nasdaq-100, all US stocks
- Email alerts
- Keyboard command bar (e.g., typing `AAPL CHART`)
- Multi-panel / customizable layouts
- Multi-user support with authentication
- Crypto & FX
- Margin borrowing for longs, borrow fees for shorts, fractional shares, options
- Cloud deployment (see §11)

---

## 11. Hosting & Cost Guardrails

| Stage | Where | Cost | Difficulty |
|---|---|---|---|
| Phases 0–6 | Laptop: `uvicorn` + `npm run dev` | $0 | Easy |
| Phase 7 | Laptop: Docker Compose | $0 | Moderate (a few config files) |
| Optional, later | Cloud | Possible charges | Hardest |

**Notes for the later cloud option**
- Vite is a *build tool*, not a host. The built frontend is static files that can be hosted free (GitHub Pages / Netlify / Vercel). The **Python backend + database need a running server**, which is where costs come from.
- AWS EC2's free offerings are time- or credit-limited, and it's easy to be charged for storage, data transfer, or a forgotten instance.
- **Before any cloud deployment:** set an AWS billing budget alert at $1, use the smallest free-eligible instance, write a teardown checklist, and review the free-tier terms at that time.
- yfinance/Yahoo data is for personal use. Re-check data terms before making the app publicly accessible.

**Zero-cost rules for the whole project**
- Only free-tier API keys; the app must degrade gracefully (show cached data + a warning) when rate-limited, never retry in a tight loop.
- Public GitHub repo → unlimited free Actions minutes.
- No paid SaaS dependencies.

---

## 12. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| yfinance breaks (unofficial) | Quotes/charts fail | Provider abstraction + Finnhub fallback; pin version |
| Free-tier rate limits | Errors, slow pages | Caching, batching, nightly snapshots, backoff |
| API keys leaked in public repo | Key abuse | `.env` git-ignored, `.env.example` only, GitHub secret scanning on |
| Delayed data makes fills unrealistic | Misleading results | Clear "Delayed" labels; explain in "?" help |
| Scope creep | Project stalls | Strict phases; backlog for new ideas |
| Money math bugs (floating point) | Wrong balances | Use `Decimal` for all cash/price math; heavy order-engine tests |
| Data quality (EDGAR/XBRL gaps) | Missing financials | Show "N/A" gracefully; fallback provider |

---

## 13. Disclaimer
Ticker Terminal is an educational project. It is not financial advice, does not place real trades, and uses free, delayed data that may be inaccurate. It is not affiliated with any commercial terminal provider.

---

## 14. Next Step
Start **Phase 0**: create the repo, scaffold backend and frontend, and get a green CI run. Before starting, sign up for free **Finnhub** and **FRED** API keys (needed from Phase 1 and Phase 3, respectively).
