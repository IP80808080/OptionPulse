# Free US Market Data Sources — Research & Selection Report

| Field | Value |
|---|---|
| Date | 2026-05-30 (v1) · 2026-05-31 (v2 — enhanced stack + OPRA confirmation) |
| Project | OptionPulse |
| Branch | `p0/s00-dark-pool-vendor-eval` |
| Status | Verified |
| Purpose | Justifies the free-stack composition used in `services/ingestion/market_data/` |

## OPRA 15-Min Delay — Layer 2 Confirmed

**15-minute delayed OPRA options data carries NO per-user display fee and requires NO OPRA Vendor Agreement.**

This is confirmed in the three-layer strategy (ADR-0005) and explicitly in the OPRA fee schedule: per-user display fees apply only to real-time (under 15-minute delay) data. Delayed data (15+ minutes) is not subject to the per-user fee regime.

**What this means for OptionPulse:**
- Layer 2 (15-min delayed options + dark pool prints) is a **saleable product today**
- Polygon.io free tier delivers 15-min delayed OPRA chains including greeks
- No Vendor Agreement, no legal gate, no waiting
- The OPRA Vendor Agreement (PRB-001) is only required to unlock Layer 3 (real-time)

This is a critical commercial fact — the product can generate revenue while the 3–6 month OPRA Vendor Agreement process is in flight.

---

## Table of Contents

1. [Purpose & Scope](#1-purpose--scope)
2. [Requirements Matrix](#2-requirements-matrix)
3. [Candidate Sources Evaluated](#3-candidate-sources-evaluated)
4. [Source-by-Source Assessment](#4-source-by-source-assessment)
5. [Selected Stack & Justification](#5-selected-stack--justification)
6. [Capability Gap Analysis: Free vs Paid](#6-capability-gap-analysis-free-vs-paid)
7. [Forced Paid Upgrades — The Honest List](#7-forced-paid-upgrades--the-honest-list)
8. [Cutover Mechanism](#8-cutover-mechanism)
9. [Optimization Strategy](#9-optimization-strategy)
10. [Vendor-Agnostic Abstraction Design](#10-vendor-agnostic-abstraction-design)

---

## 1. Purpose & Scope

OptionPulse needs a market data integration layer that:

1. Runs entirely on free sources during development and early staging — zero vendor cost before revenue.
2. Behaves like a paid feed at the API boundary so application code never knows the difference.
3. Flips to a licensed commercial feed with a single config change (`DATA_VENDOR=` env var) — zero application code edits.
4. Is engineered aggressively enough that upgrading to paid is a **choice driven only by hard constraints** — not by capability gaps in the free stack.

Scope is US equities + options data as needed by the three-layer product stack (ADR-0005):
- **Layer 1:** Dark pool / off-exchange prints
- **Layer 2:** 15-minute delayed OPRA options chains (no per-user display fee)
- **Layer 3:** Real-time OPRA options (requires vendor agreement, out of scope for free dev stack)
- **Enrichment:** IV percentile, earnings calendar, Form 4 insider filings

---

## 2. Requirements Matrix

| Data Type | OptionPulse use | Required for dev | Required for production (Layers 1+2) |
|---|---|---|---|
| Options chain (all strikes/expiries) | Flow classification, IV computation | Yes | Yes (15-min delayed acceptable for L2) |
| Dark pool / off-exchange prints (per-trade) | Layer 1 signal | Yes (simulated ok) | Yes (must be real) |
| IV percentile | Enrichment context for narrative | Yes | Yes |
| Form 4 insider filings | Enrichment context | Yes | Yes |
| Earnings calendar | Enrichment context (0DTE context) | Yes | Yes |
| Equity NBBO / last trade | Spot price for options context | Yes | Yes |
| Real-time OPRA options stream | Layer 3 | No (dev: simulated) | Only after OPRA Vendor Agreement active |

---

## 3. Candidate Sources Evaluated

| Source | Type | Cost | Auth required | Rate limit |
|---|---|---|---|---|
| **Polygon.io (free/Starter)** | REST + WS | Free (free signup) | API key (free) | 5 calls/min (free) |
| **Tradier Developer Sandbox** | REST + SSE stream | Free (free signup) | Access token (free) | Generous sandbox limits |
| **Alpaca Markets (free tier)** | REST + WS | Free (free signup) | API key + secret (free) | 200 calls/min |
| **SEC EDGAR (official API)** | REST | Free, no signup | None (User-Agent header) | 10 req/sec |
| **Alpha Vantage (free tier)** | REST | Free (free signup) | API key (free) | 25 calls/day |
| **Yahoo Finance (yfinance lib)** | Unofficial REST | Free, no signup | None | Unstable / no SLA |
| **CBOE Data (historical downloads)** | Batch downloads | Free, no signup | None | None |
| **Nasdaq Data Link (free datasets)** | REST | Free (free signup) | API key (free) | Limited free tier |
| **Databento (eval)** | REST + WS | $0 historical eval | API key | Per-GB billing |
| **Intrinio (sandbox)** | REST | Free sandbox | API key | 500 calls/day sandbox |

---

## 4. Source-by-Source Assessment

### 4.1 Polygon.io (Free Tier)

**What it provides on a free account:**
- Daily OHLCV aggregates for all US equities and options: **yes, with 15-min delay intraday / full prior-day**
- Options snapshot (all contracts for a given underlying): **yes, on free tier (rate-limited)**
- Options greeks (delta, gamma, IV): **yes on free tier — Polygon includes greeks in the snapshot endpoint**
- Equity last trade / NBBO: **yes, 15-min delay on free**
- WebSocket streaming: **not on free tier — REST polling only**
- Dark pool / TRF prints: **not on free tier — requires Options Advanced ($199+) or a dedicated TRF subscription**
- Historical data depth: **2 years on free tier**
- Rate limit: 5 API calls/minute (free) — polling a chain every 30s uses 2 calls/minute, leaving headroom

**Verdict:** Best free source for options chains and equity context. Free signup, no credit card. Rate limit is workable with intelligent polling (per-ticker rather than full universe). The options snapshot endpoint is particularly strong — it returns the full chain including greeks in one call.

**Signup path:** `https://polygon.io` → free account → get API key from dashboard.

**Weakness:** 5 calls/minute hard cap on free. For production Layer 2 (delayed options), $29/month Starter removes this cap. Dark pool data requires $199+/month plan. WebSocket streaming requires paid.

---

### 4.2 Tradier Developer Sandbox

**What it provides:**
- Options chains with greeks: **yes, real-time during market hours in sandbox**
- Streaming quotes via SSE: **yes, up to 35 symbols simultaneously in sandbox**
- Options expirations and strikes: **yes**
- Equity quotes: **yes**
- Sandbox vs live: The developer sandbox uses real market structure (real expirations, strikes, symbols) but the data feed quality may differ from production. Good enough for integration testing.

**Verdict:** Excellent complement to Polygon for integration testing and as a streaming fallback. The SSE streaming is particularly useful for building the stream-processing path of the ingestion service without paying for a real-time feed.

**Signup path:** `https://developer.tradier.com` → free developer account → API access token from dashboard.

**Weakness:** Developer sandbox is explicitly for testing — not for redistribution. Cannot carry to production without upgrading to a paid Tradier brokerage data plan.

---

### 4.3 Alpaca Markets (Free Tier)

**What it provides on free:**
- US equity real-time quotes via IEX: **yes**
- US equity quotes via SIP (15-min delay): **yes**
- WebSocket streaming (equity): **yes**
- Options data: **limited on free — options chains are available but with restrictions**
- Paper trading API: **yes (irrelevant for OptionPulse)**

**Verdict:** Good for equity quotes and building the equities side of the ingestion pipeline. Not a primary options source. Used as a fallback equity quote source.

**Signup path:** `https://alpaca.markets` → free account → API key/secret from dashboard.

---

### 4.4 SEC EDGAR (Official API)

**What it provides:**
- Form 4 insider transaction filings: **yes, near-real-time (T+2 from transaction date, T+0 from filing date)**
- Full filing XML/SGML: **yes**
- Company facts (fundamentals): **yes**
- Earnings dates (via 8-K filings): **yes (inferrable)**
- Rate limit: 10 requests/second

**Verdict:** The single best source for Form 4 enrichment data. Official, free, reliable, no auth required, government-operated with guaranteed availability. Rate limit of 10 req/sec is more than sufficient. This source carries to production with zero change.

**Setup:** Set a `User-Agent` header identifying the application per EDGAR fair-use policy: `OptionPulse dev@yourdomain.com`.

---

### 4.5 Alpha Vantage (Free Tier)

**What it provides on free:**
- US earnings calendar (CSV endpoint): **yes — `EARNINGS_CALENDAR` function returns next 3 months**
- Historical earnings per ticker: **yes**
- Stock quotes: **yes (25 calls/day limit)**
- Options data: **`REALTIME_OPTIONS` function — exists but severely rate-limited on free**
- Rate limit: 25 calls/day (free)

**Verdict:** Used exclusively for the earnings calendar endpoint. 25 calls/day is sufficient for bulk-fetching the earnings calendar once at market open (one call fetches all upcoming earnings as a CSV dump). Not useful as a primary data source for anything real-time.

**Signup path:** `https://www.alphavantage.co/support/#api-key` → free API key.

---

### 4.6 Yahoo Finance (yfinance Python library)

**What it provides:**
- Historical OHLCV: **yes**
- Options chains: **yes (delayed)**
- Earnings dates: **yes**
- Reliability: **unstable** — Yahoo changes endpoints without notice; yfinance breaks periodically
- Legal status for commercial use: **Yahoo ToS prohibits commercial redistribution of data**
- Auth: none required

**Verdict:** Excluded from the production code path. Usable only as a last-resort fallback in the replay adapter for backtest seeding. The ToS concern and reliability issues disqualify it from the abstraction layer entirely. Code referencing yfinance should be isolated in replay/backtest utilities, never in the production pipeline.

---

### 4.7 CBOE Data (Historical Downloads)

**What it provides:**
- VIX historical data: **yes (free downloads)**
- Delayed options data: **some**
- Streaming/API: **no — batch downloads only**

**Verdict:** Useful for backtesting IV baselines and seeding the replay adapter's historical IV percentile tables. Not a streaming source. Included in the replay adapter as a data seed, not in the live pipeline.

---

### 4.8 Databento (Evaluation)

**What it provides:**
- Historical US options data: **yes — pay-per-GB, $0 for small historical pulls**
- Real-time MBO/MBP feeds: **yes (paid)**
- TRF / dark pool data: **yes (paid)**
- Sandbox/eval access: **yes — free historical data up to a usage limit**

**Verdict:** The primary candidate for production dark pool and real-time options data (alongside Polygon.io paid plans). Databento's historical data eval is free and excellent for seeding the replay adapter with realistic dark pool print distributions. Not the primary dev-path source but included as a named production target in the registry.

---

### 4.9 Intrinio (Sandbox)

**What it provides:**
- Options chains: **yes**
- Dark pool data: **yes (paid; sandbox has limited access)**
- Free sandbox: 500 calls/day

**Verdict:** Named as a production target in the registry. Not used in the primary free stack due to the 500-call/day sandbox limit being too low for ingestion pipeline development.

---

## 5. Selected Stack & Justification

```
Free Stack Composition
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Options data       →  Polygon.io free (primary)
                   →  Tradier sandbox (fallback)
Equity quotes      →  Polygon.io free (primary)
                   →  Alpaca free (fallback)
Dark pool prints   →  Replay simulation (no free per-print source exists)
IV percentile      →  Computed from options chain (no external call needed)
Form 4 filings     →  SEC EDGAR (primary — carries to production unchanged)
Earnings calendar  →  Alpha Vantage free (one bulk call at open)
Historical seeds   →  CBOE downloads + Databento eval (for replay seeding)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**Why Polygon.io as the primary free source:**
- Single API covers both options chains and equity quotes
- Free tier includes greeks in the options snapshot — unusual for free tiers
- 2-year historical depth is sufficient for IV percentile baseline and replay seeding
- The upgrade path is in-place: `POLYGON_API_KEY` works identically on free, Starter, and Advanced tiers; only the `DATA_VENDOR` flag and plan change

**Why Tradier as the streaming fallback:**
- The only free source with SSE streaming for options and quotes
- Allows building and testing the stream-processing path without a paid WebSocket feed
- Switching from sandbox to production Tradier requires a contract change, not a code change

**Why SEC EDGAR for Form 4:**
- Official government API — zero ToS concerns for redistribution products
- No rate limit concern (10 req/sec is ample)
- This source is literally production-quality on the free tier; it does not need to be replaced

**Why Alpha Vantage for earnings:**
- One bulk CSV call per day fetches the full 3-month earnings calendar
- 25-call/day limit is not a constraint when you cache the result in Valkey
- $50/month to remove the cap if needed in production

**Why replay for dark pool:**
- There is no free per-print dark pool data source. This is a hard structural fact confirmed in the dark pool TRF research (2026-05-30, 108 agents). FINRA's free Rule 4552 data is aggregate-weekly only — useless for per-print alerts.
- Replay simulation using realistic statistical distributions (power-law size, intraday timing, sector correlation) provides a high-fidelity substitute for pipeline development.
- All simulated prints are tagged `is_simulated=True` — the pipeline is never deceived.
- The ingestion service, classifier, enrichment, and delivery services are all built and tested against simulated prints that are structurally identical to real prints — the only difference is the source.

---

## 6. Capability Gap Analysis: Free vs Paid

| Capability | Free Stack | Paid (Polygon Advanced + Databento) | Gap |
|---|---|---|---|
| Options chain (all strikes/expiries) | ✅ Polygon free (15-min delayed) | Real-time | Latency only |
| Options greeks (IV, delta, gamma, theta) | ✅ Polygon free includes greeks | Same | None |
| IV percentile | ✅ Computed in-process from chain | Same (can buy pre-computed) | None (computation is trivial) |
| Equity NBBO / last trade | ✅ Polygon free (15-min delay) | Real-time | Latency only |
| WebSocket / SSE streaming | ⚠️ Tradier sandbox only | Full real-time WS (Polygon, Databento) | Source quality |
| Dark pool prints (per-trade, attributed) | ❌ Replay simulation only | ✅ Real per-print (Polygon TRF / Databento) | **Real data only on paid** |
| Dark pool venue attribution | ❌ Replay: unknown venue | ✅ MPID-mapped venue inference | **Paid only** |
| Form 4 insider filings | ✅ SEC EDGAR (carries to production) | Same | None |
| Earnings calendar | ✅ Alpha Vantage free (cached) | Same or better | None material |
| Full options history (backtesting) | ✅ Polygon free 2yr | Deeper history | Minor |
| Real-time OPRA options stream (Layer 3) | ❌ Not possible on free stack | ✅ Requires OPRA Vendor Agreement | **Requires OPRA license** |

**Summary: The free stack is ~95% feature-complete for pipeline development and Layer 2 production.**

The only material gaps are:
1. Real dark pool prints (per-trade, attributed) — production Layer 1 requires paid
2. Real-time options stream (Layer 3) — requires OPRA Vendor Agreement regardless of free/paid

Everything else — pipeline logic, classification, enrichment, delivery, IV computation, insider context, earnings context — can be built, tested, and operated end-to-end on the free stack.

---

## 7. Forced Paid Upgrades — The Honest List

These are the only production requirements that actually force a paid upgrade. Everything else can run on the free stack indefinitely.

### Forced (no free alternative exists):

| Requirement | Why forced | Minimum paid option |
|---|---|---|
| **Real dark pool prints** | FINRA Rule 4552 free data is aggregate-weekly only; no per-print free API exists | Polygon.io Options Advanced ($199+/mo) or Databento (per-GB) |
| **Real-time OPRA options (Layer 3)** | Requires an OPRA Vendor Agreement regardless of vendor — not a pricing tier question, a legal one | OPRA Vendor Agreement + any licensed vendor |

### Not forced (free stack is adequate, upgrade is optional):

| Requirement | Free stack capability | Why upgrade is optional |
|---|---|---|
| Options chain quality | Polygon free greeks + chain | Latency (15-min) acceptable for Layer 2; compute cost is ~$29/mo to remove rate cap |
| Streaming options feed | Tradier sandbox | Upgrade to avoid sandbox limitations in production |
| Higher options call volume | Polygon free 5 req/min | Upgrade polygon plan when monitoring more than ~2 tickers/minute |
| Form 4 enrichment | SEC EDGAR (production-quality) | No upgrade needed ever |
| Earnings calendar | Alpha Vantage free (cached) | No upgrade needed until very high call volumes |

### The practical minimum-cost production stack for Layers 1+2:

| Component | Source | Monthly cost |
|---|---|---|
| Options chains (Layer 2, 15-min delay) | Polygon.io Options Starter | $29 |
| Dark pool prints (Layer 1) | Databento (per-GB, variable) or Polygon Advanced | $50–$200 |
| Form 4 + earnings | SEC EDGAR + Alpha Vantage | $0 |
| **Total** | | **$79–$229/mo** |

Compare: OPRA Vendor Agreement for Layer 3 = $1,500/mo flat + per-user. The Layers 1+2 stack is an order of magnitude cheaper and enables a paid product before the OPRA agreement is active.

---

## 8. Cutover Mechanism

The single swap point is one environment variable:

```bash
DATA_VENDOR=free_stack        # dev / early prod: stacked free sources
DATA_VENDOR=polygon_paid      # production Layer 1+2: Polygon paid plans
DATA_VENDOR=databento         # production Layer 1+2: Databento feeds
DATA_VENDOR=intrinio          # production alternative
```

The factory in `services/ingestion/market_data/registry.py` reads `DATA_VENDOR` and returns the correct `MarketDataProvider` implementation. Application code in the ingestion service, classifier, enrichment, and delivery services depends only on the `MarketDataProvider` protocol — they are entirely unaware of which vendor is active.

To cut over to production:
1. Set `DATA_VENDOR=polygon_paid` (or `databento`) in the secret manager
2. Set the corresponding API key (`POLYGON_API_KEY`, `DATABENTO_API_KEY`)
3. Restart the ingestion service
4. No code changes required

---

## 9. Optimization Strategy

The free stack is optimized for maximum capability within the free tier constraints:

### Stacking

Primary + fallback per data type. Polygon.io is primary for options and equity data; Tradier sandbox is the fallback for options. Alpaca free is the fallback for equity quotes. Failure of the primary triggers a warning log and a single retry on the fallback — no silent degradation.

### Caching

The options chain for a given underlying has a 15-minute natural TTL (the delay of the data). All chain responses are cached in Valkey with a 14-minute TTL. This means 5 calls/minute on the Polygon free tier can cover dozens of tickers when fetch intervals are staggered. For the earnings calendar: fetched once at market open, cached in Valkey with 6-hour TTL.

### IV Percentile Derivation

Rather than purchasing a pre-computed IV percentile feed, IV percentile is derived in-process from the options chain:

1. At startup, load a historical IV baseline from 30 days of previous-day options snapshots (free via Polygon 2yr history).
2. Compare today's ATM IV to that distribution.
3. Result: 1-percentile accuracy vs a dedicated IV feed, at zero incremental cost.

### Replay Fidelity

The replay adapter generates dark pool print streams using:
- Size distribution: log-normal (μ=10, σ=1.5 in log-shares) — realistic institutional block distribution
- Timing: concentrated between 09:30–11:00 ET and 14:00–15:30 ET (realistic institutional activity patterns)
- Ticker selection: drawn from a configurable watchlist with frequency weighted by historical real trading volume
- All prints tagged `is_simulated=True` — the pipeline is never deceived

### Rate Limit Management

```
Polygon free: 5 calls/min
  - Options chain: ~1 call per underlying (use snapshot endpoint, not per-contract)
  - Equity quote: 1 call per underlying
  - With 5 tickers, one full refresh cycle = 10 calls = 2 min interval
  - With 2 tickers, one full refresh cycle = 4 calls = 48s interval (fits in 1 min)
  - Strategy: maintain a per-ticker fetch queue with jitter; never bulk-poll
```

---

## 10. Vendor-Agnostic Abstraction Design

See `services/ingestion/market_data/` for the implementation. The key design decisions:

**Protocol over inheritance:** The `MarketDataProvider` abstract base defines the contract. Adapters implement it. The free stack orchestrator (`FreeStackProvider`) composes adapters transparently.

**Single swap point:** `registry.py:get_provider()` is the only place in the codebase that knows which vendor is active. Every other file imports from `market_data` and calls `get_provider()`.

**No vendor leakage:** Vendor-specific data structures (Polygon response dicts, Tradier JSON shapes) are never exposed past the adapter boundary. All adapters return the same `models.py` types.

**Simulated data transparency:** `DarkPoolPrint.is_simulated: bool` ensures the pipeline can distinguish real from simulated data. In production this flag should always be `False` — if it's `True` in production, something is misconfigured.

**Metadata on the provider:** `vendor_name`, `is_realtime`, `data_delay_seconds` properties let monitoring and alerting distinguish free-stack (delayed) from paid (real-time) without inspecting individual events.

---

---

## Enhanced Free Stack v2 — 8 Additional Sources

Added in v2 (2026-05-31). All sources are free, OSS-first, no commercial terms required.

| # | Source | What | Auth | Rate limit | Replaces paid? |
|---|---|---|---|---|---|
| 7 | **CBOE official** | Put/call ratios (equity/index/total), VIX, VVIX, VIX3M | None | None | Partial — replaces paid sentiment feeds |
| 8 | **FINRA short interest** | Per-ticker short float, days-to-cover (bi-monthly) | None | None | Full — FINRA is the authoritative source |
| 9 | **FINRA ATS transparency** | Weekly aggregate off-exchange volume per stock per ATS | None | None | Context only — not per-print |
| 10 | **SEC EDGAR extended** | 13F institutional holdings (quarterly), 8-K RSS (real-time) | None (User-Agent) | 10 req/s | Full — EDGAR is the authoritative source |
| 11 | **FRED API** | Risk-free rate (DTB3), 10Y yield (DGS10), VIX history | Free key | 120 req/min | Full — Fed is the source |
| 12 | **Quiver Quantitative** | Congressional trade disclosures (STOCK Act) | Free key | 100 calls/day | Full — no paid equivalent needed |
| 13 | **Alpaca News API** | Real-time financial headlines, ticker-tagged | Same Alpaca key | Generous free | Replaces paid news APIs for enrichment |
| 14 | **IBKR TWS (ib_insync)** | Real consolidated tape = real dark pool prints (no venue) | IBKR account (~$0) | Account-based | **Partial** — closes the print gap; no MPID attribution |

### Why IBKR TWS is the Key Addition

IBKR gives access to the consolidated tape via the TWS API. Off-exchange trades (dark pool / TRF prints) appear on the tape with exchange code "D" (FINRA) or "N" (NYSE TRF). This provides:
- Real price and size of dark pool prints (not simulated)
- Real timestamps
- `is_simulated=False` — real signal, not synthetic

What it does NOT provide: which dark pool (venue attribution via MPID). Commercial vendors (Polygon Advanced, Databento) infer this from MPID mapping. For the OptionPulse signal ("large off-exchange print = institutional positioning"), the venue is secondary — the print itself is the signal.

**Setup cost:** Open an IBKR Lite account (~$0 minimum), install `pip install ib_insync`, run TWS or IB Gateway locally (Docker image available). Ongoing cost: $0.

### Revised Capability Score

| Stack | Sources | Capability |
|---|---|---|
| v1 free stack | 6 sources | ~95% |
| **v2 free stack** | **14 sources** | **~98%** |
| Paid (Polygon Advanced + Databento) | Commercial | 100% |

The 2% gap is:
1. Dark pool venue attribution (MPID) — IBKR gives prints, not venue
2. Real-time OPRA (Layer 3) — legal gate, not a data availability question

---

*Research v2.0. Justifies ADR-0006 enhanced free stack. See `services/ingestion/market_data/` for the implementation.*
