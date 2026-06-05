# DECISIONS — Architecture Decision Records

> Owns ADRs. Immutable once Accepted — supersede, never edit (enforced by guard-edit).

## ADR Index
| ID | Title | Status |
|---|---|---|
| ADR-0001 | Licensed OPRA redistribution model | ~~Accepted~~ SUPERSEDED by ADR-0008 |
| ADR-0002 | Descriptive-only AI narratives | Accepted |
| ADR-0003 | Append-only compliance tables + status gating | Accepted |
| ADR-0004 | Self-hosted, zero-cap dev stack | Accepted |
| ADR-0005 | Three-Layer Data Strategy — Dark Pool + Delayed Options as Interim Launch Path | ~~Accepted~~ SUPERSEDED by ADR-0009 |
| ADR-0006 | Vendor-agnostic market data abstraction + free stack composition | ~~Accepted~~ SUPERSEDED by ADR-0010 |
| ADR-0007 | flow.events ClickHouse schema + Redpanda topic contract | Accepted |
| ADR-0008 | Indian market pivot — no redistribution license required | Accepted |
| ADR-0009 | Indian two-layer data strategy — EOD Bhavcopy + Kite WebSocket | Accepted |
| ADR-0010 | Indian data abstraction — KiteAdapter + BhavCopyAdapter | Accepted |
| ADR-0011 | Frontend-last strategy — backend complete before any frontend work | Accepted |
| ADR-0012 | Free-first strategy — EOD signals beat incumbents' paid tiers | Accepted |
| ADR-0013 | Jugaad Multi-Broker Stack (5 simultaneous broker APIs) | Accepted |
| ADR-0014 | NSE Hidden JSON API Integration | Accepted |
| ADR-0015 | Three-Tier User System (Founder / Paid / Trial) | Accepted |
| ADR-0016 | All 25 Signal Types in Classifier | Accepted |
| ADR-0017 | GEX + Max Pain as First-Class Signals | Accepted |

---

## ADR-0001 — Licensed OPRA redistribution model
**Context:** Showing US options data to paying users is redistribution; retail data tiers forbid it.
**Decision:** Obtain a direct OPRA Vendor Agreement (flat $1,500/mo + per-user fees) before launch; treat it as the critical path.
**Consequences:** ✅ Legal redistribution; ⚠️ ~$1,700–2,000/mo cost floor + 3–6mo lead time; loss-making below ~150–200 subs.
**Alternatives:** Retail tier (illegal for resale); derived-only product (different thesis).
**Status:** ~~Accepted~~ SUPERSEDED by ADR-0008 (India pivot; OPRA licensing model no longer applicable)

---

## ADR-0002 — Descriptive-only AI narratives
**Context:** The narrative feature is the differentiator and the biggest regulatory risk. In the Indian context this maps to SEBI (Investment Advisers) Regulations 2013 and SEBI (Research Analysts) Regulations 2014 — we are a data product, not an investment adviser or registered research analyst.
**Decision:** Narratives are descriptive only; enforced by system prompt + deterministic filter + CI battery (B-AI-1). No "bullish/bearish/smart money/target/should." Filter applies equally to Indian F&O narratives — no directional call, no buy/sell implication.
**Consequences:** ✅ Stays on the data side of the advice line under SEBI regulations; ⚠️ some safe phrasings over-blocked (acceptable).
**Alternatives:** Disclaimer-only (insufficient under SEBI IA Regulations); no narrative (loses differentiator).
**Status:** Accepted

---

## ADR-0003 — Append-only compliance tables + status gating
**Context:** Subscriber-status gating and tamper-evident audit trail are required regardless of jurisdiction. In the Indian context, free vs paid tier determines access to real-time vs EOD data. Audit trail supports SEBI compliance and future regulatory review.
**Decision:** `status_attestations` + `audit_log` are append-only (B-CMP-2); status gating at the data-access layer (B-CMP-3). Corrections are forward-only inserts.
**Consequences:** ✅ Tamper-evident, defensible audit trail; ⚠️ corrections are forward-only.
**Alternatives:** Mutable records (not defensible under any regulatory framework).
**Status:** Accepted

---

## ADR-0004 — Self-hosted, zero-cap dev stack
**Context:** Hosted free tiers meter build minutes/MAUs/rows. Indian market pivot does not change this; the infrastructure stack remains fully self-hosted. OPRA was the only component that could not be self-hosted — it no longer applies.
**Decision:** Dev stack is self-hosted in Docker (Gitea Actions, Authentik, MinIO, Postgres, ClickHouse, Valkey, Redpanda) — zero metered caps. NSE Bhavcopy and Zerodha Kite API are both free and can be fetched from any self-hosted environment.
**Consequences:** ✅ Predictable, uncapped; ✅ Indian data sources (Bhavcopy, Kite API) are compatible with self-hosted access; ⚠️ you operate the infra.
**Alternatives:** GitHub Actions/Vercel/Clerk free tiers (capped).
**Status:** Accepted

---

## ADR-0005 — Three-Layer Data Strategy — Dark Pool + Delayed Options as Interim Launch Path
**Date:** 2026-05-30
**Deciders:** Founder
**Context:** Adversarial research (2026-05-30, 108 agents, 25 sources, 67 claims) confirmed: (1) FINRA Rule 4552 free data is aggregate weekly only — useless for per-print alerts; (2) Per-print dark pool data requires a commercial vendor; (3) No confirmed OPRA-equivalent mandatory per-user licensing regime exists for TRF/dark pool print redistribution; (4) OPRA delayed data (15+ min) carries no per-user display fees; (5) The OPRA Vendor Agreement (PRB-001) takes 3–6 months and blocks real-time options delivery. The combination of dark pool prints + 15-min delayed OPRA options creates a viable paid product before the OPRA Vendor Agreement is active.
**Decision:** Adopt a three-layer product stack: Layer 1 — Dark Pool Prints: Source from Polygon.io / Intrinio / Databento. No confirmed OPRA-equivalent per-user license wall. Acquisition: weeks (vendor contract). Institutional block trade signals. Layer 2 — Delayed OPRA Options (15+ min): No per-user display fees confirmed. Acquisition: immediate. Options positioning context. Layer 3 — Real-Time OPRA Options: Requires OPRA Vendor Agreement (PRB-001, 3–6 months) OR a third-party vendor with verified redistribution rights. Full real-time institutional options flow. Layers 1+2 = interim paid product. Layer 3 = upgrade when OPRA license is active.
**Consequences:** ✅ Enables paying subscribers before OPRA Vendor Agreement is active; ✅ Differentiated signal: dark pool + options correlation = institutional positioning before price moves; ✅ Faster initial revenue path. ⚠️ Dark pool redistribution terms must be verified in vendor agreements before launch — absence of a confirmed licensing regime is not confirmed permission. ⚠️ OPRA Vendor Agreement (PRB-001) remains on the critical path for Layer 3. ⚠️ Empirical signal validation (dark pool + options correlation lead times) is still an open question requiring backtesting. Neutral: The OPRA Vendor Agreement process (S0.1) continues in parallel with dark pool vendor evaluation (S0.0); they are independent tracks.
**References:** docs/research/DARK_POOL_TRF_RESEARCH.md | PRB-001 (PROBLEM_LOG.md)
**Status:** ~~Accepted~~ SUPERSEDED by ADR-0009 (India pivot; US dark pool / OPRA three-layer model replaced by Indian two-layer EOD + real-time strategy)

---

## ADR-0006 — Vendor-agnostic market data abstraction + free stack composition
**Date:** 2026-05-30
**Deciders:** Founder
**Context:** The ingestion service requires US options + dark pool data. Three hard constraints: (1) During development and pre-revenue staging, vendor cost must be $0. (2) Switching to a licensed commercial feed for production must require zero application code changes — only a config change. (3) The free stack must cover enough capability that upgrading is a choice driven by hard constraints (real-time latency, real dark pool prints), never by capability gaps.

Research (2026-05-30, `docs/research/FREE_MARKET_DATA_SOURCES.md`) surveyed 10 candidate sources and identified the strongest free combination:
- **Options chains:** Polygon.io free tier (15-min delayed, includes greeks, free signup, 5 calls/min)
- **Equity quotes:** Polygon.io free (primary) -> Alpaca free (fallback)
- **Dark pool prints:** Replay simulation (log-normal size distribution, bimodal intraday timing) — no free per-print source exists; FINRA Rule 4552 is aggregate-weekly only
- **Form 4 enrichment:** SEC EDGAR official API (free, no auth, 10 req/s, production-quality — no upgrade ever needed)
- **Earnings calendar:** Alpha Vantage free (one bulk CSV call/day, cached in Valkey, 25-call/day limit is non-binding)
- **IV percentile:** Computed in-process from options chain (cross-sectional proxy, ±2–5 pct accuracy, zero cost)

**Decision:** Implement a `MarketDataProvider` abstract base (`services/ingestion/market_data/base.py`) that all vendor adapters implement. A factory in `registry.py` reads `DATA_VENDOR=` from the environment and returns the correct implementation. Application code depends only on the protocol. Free stack (`FreeStackProvider`) stacks free adapters with primary/fallback logic. Production swap: set `DATA_VENDOR=polygon_paid` or `databento` + the corresponding API key + restart the ingestion service.

**Consequences:**
✅ Zero vendor cost in dev and staging.
✅ Production cutover is a single env-var change with zero code edits.
✅ ~95% pipeline capability on the free stack (options chain, greeks, IV percentile, Form 4, earnings, full pipeline exercised via replay).
⚠️ Dark pool prints are simulated in dev (`is_simulated=True`) — real prints require a paid vendor (Polygon Advanced ~$199+/mo or Databento).
⚠️ Options data is 15-min delayed on free tier — acceptable for Layer 2, not Layer 3.
⚠️ Polygon.io free tier has 5 calls/min — requires Valkey caching and per-ticker staggered polling to stay within limit.

**Alternatives considered:** yfinance (ToS prohibits redistribution; unstable API); Intrinio sandbox (500 calls/day — too low for ingestion dev); Alpha Vantage as primary options source (25 calls/day limit — inadequate).

**References:** `docs/research/FREE_MARKET_DATA_SOURCES.md` | `services/ingestion/market_data/` | `config/data_vendors.yml`
**Status:** ~~Accepted~~ SUPERSEDED by ADR-0010 (India pivot; US Polygon/Alpaca abstraction replaced by Indian KiteAdapter + BhavCopyAdapter abstraction)

---

## ADR-0007 — flow.events ClickHouse schema + Redpanda topic contract
**Date:** 2026-05-31
**Deciders:** Founder
**Context:** P1/S1.1 requires a canonical event schema shared by three pipeline components: ingestion (produces raw events to a stream), classifier (Rust, consumes raw -> emits classified events), and the ClickHouse sink (persists classified events). Schema must be agreed before any component is implemented; mismatches discovered later are expensive. India pivot adds Indian F&O fields to the schema.
**Decision:**
- **ClickHouse table `flow.events`** — `MergeTree` engine (single-node; `ReplicatedMergeTree` deferred to P5/K3s), partitioned by `toYYYYMM(ts)` (monthly keeps part counts low for multi-year retention), ordered by `(underlying, ts)` (primary query pattern: per-ticker time-bounded scans). `LowCardinality(String)` on `underlying` (NSE symbols compress well). TTL 3 years. Companion `flow.daily_summary` materialized view (`SummingMergeTree`, `TO` target table) for fast per-ticker daily aggregates. `narrative` stored as empty `String` until the enrichment stage fills it.
- **Indian F&O fields added:** `lot_size UInt32` (NSE-defined lot size per contract), `expiry_series LowCardinality(String)` (e.g. `2024-01-25` — Thursday weekly for BankNifty/Nifty, monthly for stocks), `underlying_index LowCardinality(String)` (e.g. `NIFTY`, `BANKNIFTY`, `FINNIFTY`, `MIDCPNIFTY`, or `STOCK`), `exchange LowCardinality(String)` (NSE or BSE).
- **Redpanda topics:** `flow.raw` (ingestion -> classifier; raw NSE F&O events from Kite WebSocket or Bhavcopy; no consumer-group retention limit); `flow.events` (classifier -> ClickHouse sink + enrichment; classified `FlowEvent` proto batches; 7-day retention).
- **Schema contract is `proto/flow.proto`.** Protobuf selected over JSON: enforced schema evolution, backwards compatibility via field numbers, compact binary on the stream, and native Rust codegen for the classifier.
**Consequences:** ✅ Single source of truth for the event contract across all pipeline stages; ✅ `ORDER BY (underlying, ts)` aligns with dominant access pattern (per-symbol F&O queries); ✅ Proto field numbers enable forwards/backwards-compatible evolution; ✅ Indian F&O fields (lot_size, expiry_series, underlying_index) are first-class in the schema; ⚠️ Schema changes require proto version increment and coordinated deploy of classifier + sink; ⚠️ `right` is a ClickHouse reserved word — must be backtick-quoted in DDL and queries.
**Alternatives considered:** JSON on stream (no schema enforcement, expensive at volume); Avro + schema registry (additional infra not yet justified); `ReplicatedMergeTree` now (premature — single-node until P5).
**Status:** Accepted (updated for Indian F&O fields — lot_size, expiry_series, underlying_index, exchange)

---

## ADR-0008 — Indian market pivot — no redistribution license required
**Date:** 2026-06-04
**Deciders:** Founder
**Context:** The product was originally designed around US/OPRA options data, which requires a $1,500/mo OPRA Vendor Agreement plus per-user fees plus 3–6 months of lead time before any paying user could legally receive real-time options data (ADR-0001, now superseded). This cost floor made the product loss-making below ~150–200 subscribers and created an existential delay risk.

Indian NSE/BSE F&O data has a fundamentally different access model:
- NSE Bhavcopy (end-of-day F&O data including full OI, volume, delivery) is public domain — free, no license, no redistribution restriction.
- NSE Option Chain data is available via the NSE website (scrapable, rate-limited).
- NSE Bulk Deals and Block Deals are publicly disclosed by the exchange — the Indian regulatory equivalent of "dark pool" transparency; there is no hidden institutional venue equivalent to TRF dark pools.
- Zerodha Kite Connect API provides live tick data (WebSocket) and REST endpoints for F&O data, free for Zerodha account holders. Zerodha's ToS permits use for personal and commercial applications built on the API.
- Alternative broker APIs (Upstox, Dhan, Fyers, Angel One SmartAPI) are all free with account access.
- No OPRA-equivalent redistribution license exists or is required for Bhavcopy-based analysis products.

**Decision:** Pivot the entire product to Indian NSE/BSE F&O. Use Zerodha Kite Connect API (free for account holders) as the primary live data source. Use NSE Bhavcopy as the free EOD foundation powering the free tier. Target instruments: Nifty 50 index options/futures, Bank Nifty index options/futures, Nifty Financial Services, Nifty Midcap Select, and stock F&O. Weekly expiry options (Bank Nifty and Nifty every Thursday) are the Indian equivalent of US 0DTE. NSE Bulk/Block Deals are the Indian equivalent of US dark pool signals — publicly disclosed, free, no redistribution issue.

**Consequences:**
✅ Can generate and deliver signals immediately — no license wait, no $1,500/mo floor.
✅ Free tier uses 100% free data (Bhavcopy + NSE scrape + Bulk/Block deals).
✅ Real-time upgrade (paid tier) is also free — requires only a Zerodha account with Kite API access.
✅ Competitive landscape (Sensibull ₹499/mo, Opstra ₹999/mo, Quantsapp ₹999/mo) validates Indian F&O intelligence as a paid market.
⚠️ Must verify Zerodha Kite API ToS for commercial redistribution of derived signals (not raw ticks) — current reading permits it; confirm before launch.
⚠️ SEBI (Investment Advisers) Regulations 2013 and SEBI (Research Analysts) Regulations 2014 apply to AI narrative content — descriptive-only rule (ADR-0002) remains mandatory.
⚠️ NSE website scraping must be done responsibly (respect rate limits, monitor for ToS changes, implement exponential backoff).

**Alternatives considered:** Continue US market with OPRA license (eliminates the license cost floor but does not solve 3–6 month delay); India with paid data vendor (unnecessary — free sources are sufficient for the product thesis).
**References:** SEBI IA Regulations 2013; SEBI RA Regulations 2014; Zerodha Kite Connect API documentation; NSE Bhavcopy public download
**Status:** Accepted

---

## ADR-0009 — Indian two-layer data strategy — EOD Bhavcopy + Kite WebSocket
**Date:** 2026-06-04
**Deciders:** Founder
**Context:** The US product used a three-layer strategy (ADR-0005, superseded): dark pool prints (paid), delayed OPRA (delayed free), real-time OPRA (licensed). The Indian market has a simpler and more favourable access model:

- EOD data (NSE Bhavcopy) is rich, free, and publicly downloadable. It includes full F&O OI (open interest), volume, price, and delivery data across all NSE symbols. This is sufficient for daily digest signals, put/call ratio, unusual OI activity, and FII/DII flow — rivalling competitors' paid real-time products.
- Live data is available for free via broker APIs (Zerodha Kite WebSocket). No paid vendor is required.
- NSE Bulk Deals and Block Deals are publicly disclosed by the exchange on the same day. There is no hidden institutional trading venue in India equivalent to US TRF dark pools — Bulk/Block deals ARE the Indian institutional transparency mechanism.
- The Indian market has no analogue to the OPRA redistribution licensing wall. EOD signals can be delivered to free tier users without any licensing concern.

**Decision:** Adopt a two-layer product stack:

Layer 1 — EOD / Free (powers the free tier):
- NSE Bhavcopy: daily F&O OI, volume, price for all NSE symbols (free, public domain)
- NSE Option Chain scrape: intraday OI snapshots (free, rate-limited)
- NSE Bulk/Block Deals: institutional-size trade disclosures (free, public)
- FII/DII flow: SEBI FPI statistics and NSE FII data (free)
- India VIX: NSE published daily (free)
- Corporate announcements: NSE corporate action feed (free)
- Historical: yfinance .NS/.BO symbols, NSEpy (free for backtesting)

Layer 2 — Real-time / Account (powers the paid tier):
- Zerodha Kite Connect WebSocket: live tick data for F&O instruments
- Kite REST API: live option chain, live OI, live greeks
- Swap: DATA_VENDOR=kite for real-time; DATA_VENDOR=nse_free for EOD-only

The two layers are not a temporary workaround — both are permanent. Free tier users always use Layer 1. Paid tier users use Layer 2 (with Layer 1 as fallback/supplement).

**Consequences:**
✅ Free tier is fully functional with rich, high-quality signals at zero data cost.
✅ No license wait — free tier can launch immediately after P0 is complete.
✅ Real-time upgrade (paid tier) requires only a Zerodha account — zero additional cost to OptionPulse.
✅ Bulk/Block deals provide institutional flow signal without any dark pool vendor or licensing complexity.
⚠️ NSE website scraping for option chain must be done responsibly — implement rate limiting, cache aggressively in Valkey, monitor for ToS or robots.txt changes.
⚠️ Bhavcopy is published after market close (~6pm IST) — EOD signals have inherent day-lag; this is the free tier's accepted limitation.
⚠️ Kite WebSocket requires the Zerodha account to be active and logged in — session management and token refresh must be handled by the ingestion service.

**Alternatives considered:** Single-layer EOD-only product (loses real-time differentiation for paid tier); paid data vendor for real-time (unnecessary — Kite API is free and sufficient); NSE co-location feed (enterprise-grade, not relevant for this product).
**References:** NSE Bhavcopy download; NSE Bulk/Block Deals; Zerodha Kite Connect API docs; SEBI FPI statistics
**Status:** Accepted

---

## ADR-0010 — Indian data abstraction — KiteAdapter + BhavCopyAdapter
**Date:** 2026-06-04
**Deciders:** Founder
**Context:** ADR-0006 (superseded) established a `MarketDataProvider` abstract base with vendor adapters for the US stack (Polygon.io, Alpaca, EDGAR). The India pivot requires new adapters for Indian data sources. The same abstraction principle applies: application code depends only on the protocol; swapping data sources requires only an env var change. The Indian market has multiple free broker APIs (Kite, Upstox, Dhan, Fyers, Angel One SmartAPI) and multiple free official sources (Bhavcopy, NSE Option Chain, NSE Bulk/Block Deals). Abstracting them correctly means the product can switch from Kite to Upstox or Dhan with a single config change — useful if Zerodha changes API terms.

**Decision:** Extend the `MarketDataProvider` protocol (`services/ingestion/market_data/base.py`) for Indian instruments. Implement the following adapters:

- `KiteAdapter` — Zerodha Kite Connect WebSocket + REST. Primary live source. `DATA_VENDOR=kite`. Handles session/token lifecycle, instrument token mapping (NSE symbol -> Kite instrument token), WebSocket tick normalization to `FlowEvent`.
- `BhavCopyAdapter` — NSE Bhavcopy EOD CSV ingestion. Downloads and parses daily F&O Bhavcopy after market close. Normalized to `FlowEvent` with `is_eod=True` flag. `DATA_VENDOR=nse_free`.
- `NSEOptionChainAdapter` — Scrapes NSE option chain endpoint for intraday OI snapshots. Rate-limited (max 1 req/5s per symbol), cached in Valkey (TTL 5 min). Used by both free and paid tiers for OI data.
- `BulkBlockAdapter` — Downloads NSE and BSE Bulk/Block Deal CSV files (published intraday and EOD). Normalizes to institutional flow signal format. No rate limit concern — files are static downloads.
- `UpstoxAdapter`, `DhanAdapter` (deferred) — Alternate broker API adapters. Implemented only if Kite API terms change. Interface identical to `KiteAdapter`.

Factory in `registry.py` reads `DATA_VENDOR` env var. `DATA_VENDOR=kite` -> `KiteAdapter`. `DATA_VENDOR=nse_free` -> `BhavCopyAdapter` + `NSEOptionChainAdapter` + `BulkBlockAdapter`.

**Consequences:**
✅ Same single env-var swap principle as ADR-0006 — zero code changes to switch from Kite to Upstox/Dhan.
✅ `BhavCopyAdapter` and `BulkBlockAdapter` are zero-cost forever — no API key, no rate limit billing.
✅ `NSEOptionChainAdapter` is free but rate-limited — Valkey caching makes it viable for production.
✅ Indian instrument model (lot_size, expiry_series, underlying_index) is encapsulated in adapters — application code sees normalized `FlowEvent`.
⚠️ `KiteAdapter` requires Zerodha session token (daily login or API session). Token refresh automation is required before paid tier launch.
⚠️ NSE Option Chain scrape endpoint has changed in the past — the adapter must be resilient to response format changes; add a schema validation layer.
⚠️ `BhavCopyAdapter` is EOD-only — intraday OI snapshots require `NSEOptionChainAdapter` for free tier users who want intraday context.

**Alternatives considered:** Direct API calls without abstraction (makes broker switching expensive); single adapter for all sources (violates single-responsibility; makes testing harder); paid data vendor SDK (unnecessary given free alternatives).
**References:** `services/ingestion/market_data/` | `config/data_vendors.yml` | Zerodha Kite Connect API docs | NSE Bhavcopy download | NSE Bulk/Block Deals
**Status:** Accepted

---

## ADR-0011 — Frontend-last strategy — backend complete before any frontend work
**Date:** 2026-06-04
**Deciders:** Founder
**Context:** OptionPulse Part 1 is the backend: data ingestion, classification, enrichment, delivery (email-first via Listmonk), and billing. Part 2 is the frontend: web dashboard, PDF report generation, alert management UI. The temptation during backend development is to start building UI components in parallel — this creates several problems:

- Data model and API shape are not stable during P0–P3. Frontend code written against an unstable backend will require constant rework.
- Backend signal quality and delivery mechanics are not known until real users have interacted with the email product. Investing in UI before learning what users actually need wastes engineering effort.
- As a solo developer, context-switching between backend systems and frontend frameworks reduces depth of work and increases bug surface.
- Email delivery (Listmonk) and Telegram/Discord bots are sufficient for early paid subscribers. A web dashboard is a convenience, not a requirement, for the first 100 subscribers.

**Decision:** No frontend code (HTML/CSS/JS/React/Vue, PDF templates, web API endpoints for UI consumption) is written until the PAID phase exit gate is confirmed: at least one paying subscriber is using the email-based product and billing is operational. Part 2 (FE1: Web Dashboard, FE2: PDF Report Generation, FE3: Alert Management UI) begins only after Part 1 is complete. The CLI and admin scripts built during Part 1 are sufficient for operator use during the backend phase.

**Consequences:**
✅ Backend receives full engineering focus — no context-switching, no premature API stabilization pressure.
✅ Frontend requirements are derived from real user behavior observed via the email product — not assumptions.
✅ Data model, FlowEvent schema, and delivery contracts are stable before any frontend code is written.
⚠️ Longer time to a visual/interactive product — early subscribers receive email-only experience.
⚠️ PDF reports (Part 2) are not available during Part 1 — email digest is the only subscriber-facing output.
⚠️ Requires discipline to not start "just a simple dashboard" before the gate is confirmed.

**Alternatives considered:** Parallel backend + frontend development (wastes effort against unstable contracts); minimal frontend now (still creates the same stability problem at lower scope).
**Status:** Accepted

---

## ADR-0012 — Free-first strategy — EOD signals beat incumbents' paid tiers
**Date:** 2026-06-04
**Deciders:** Founder
**Context:** Indian F&O intelligence incumbents charge meaningful monthly fees: Sensibull ₹499/mo, Opstra free/₹999/mo, Quantsapp ₹999/mo, Chartink (screening, not F&O-specific). These products gate useful features (OI analysis, unusual options activity, put/call ratio, FII/DII flow, bulk/block alerts) behind their paid tiers. NSE Bhavcopy provides all of this data for free, end-of-day. A well-engineered EOD signal product can deliver more actionable daily intelligence than competitors' paid tiers — at zero cost to the user.

The standard free-tier strategy is to give a degraded version of the paid product and hope users upgrade. This creates weak free tiers that do not acquire users. The alternative — making the free tier genuinely excellent — drives organic growth through word-of-mouth and positions paid as a latency/convenience upgrade rather than a capability gate.

**Decision:** The free tier is the primary product, not a lead-generation afterthought. Free tier includes:
- Daily email digest with top 5 unusual F&O OI activity signals (from Bhavcopy)
- India VIX alerts (daily threshold-based)
- Put/call ratio (Nifty and BankNifty, daily)
- NSE Bulk Deal and Block Deal alerts (same-day, EOD)
- FII/DII net flow (daily)
- Insider trading digest (weekly, from BSE disclosures)
- Nifty 50 / BankNifty EOD summary

Paid tier adds latency and convenience, not new data categories:
- Real-time F&O alerts (Kite WebSocket — minutes/seconds latency vs. EOD)
- Unlimited custom filters and watchlists
- API access for programmatic consumption
- Historical signal data export

The paid tier monetizes the latency premium and power-user convenience. It does not withhold data categories that are available for free from public sources.

**Consequences:**
✅ Viral growth potential — free users who find the product genuinely useful recommend it; no payment friction at discovery.
✅ No sales process needed for free tier — signup and immediate value delivery.
✅ Paid conversion is driven by genuine latency need (active traders who cannot wait until EOD) and power-user convenience (API, unlimited filters).
✅ Free tier users are a large audience who generate feedback, bug reports, and word-of-mouth before a single rupee is paid.
⚠️ Monetization relies entirely on latency premium (real-time) and convenience (API, filters) — not data exclusivity. If a competitor replicates the EOD product for free, differentiation must come from signal quality and delivery reliability, not data access.
⚠️ Free tier email volume scales with signups — Listmonk must be configured for deliverability at scale (SPF/DKIM/DMARC, dedicated sending IP) before aggressive growth.
⚠️ Conversion rate from free to paid may be lower than a gated-feature model — acceptable if free tier volume is large enough.

**Alternatives considered:** Gated free tier (weak signals only, strong signals paywalled) — standard SaaS model but generates weak free-tier growth; paid-only from launch — eliminates viral growth vector; freemium with time-limited trial — adds complexity without the growth benefit of a permanent strong free tier.
**Status:** Accepted

---

## ADR-0013 — Jugaad Multi-Broker Stack (5 simultaneous broker APIs)
**Date:** 2026-06-05
**Deciders:** Founder
**Context:** Single broker API = single point of failure + limited rate limits. Each of the five major Indian retail broker APIs (Zerodha Kite Connect, Upstox API v2, Dhan API, Fyers API, Angel One SmartAPI) is free with a brokerage account. Running only one means: (a) if the broker has an outage or revokes API access, live data stops; (b) rate limits are per-account, so one account is capped at Kite's 3000-instrument WebSocket limit and REST throttle. Five accounts multiply effective throughput and provide automatic failover.
**Decision:** Run KiteAdapter (primary) + UpstoxAdapter + DhanAdapter + FyersAdapter + AngelOneAdapter simultaneously via MultiProviderRegistry. Round-robin for load distribution across instruments, automatic failover on disconnect. Each adapter implements the `MarketDataProvider` protocol (ADR-0010). The registry handles health-check, reconnect, and event deduplication (same tick arriving from two brokers is deduplicated by `(instrument_token, ts)` composite key before emission to the Redpanda topic).
**Consequences:** ✅ 5× effective rate limits across broker REST APIs; ✅ Zero downtime on single broker outage — failover in < 5 seconds; ✅ All five broker API accounts are free with a standard brokerage account; ✅ Redundant data cross-validation (tick sanity check across two providers flags data quality issues); ⚠️ Daily session refresh required for Kite Connect (Zerodha requires daily re-authentication outside API session flow); ⚠️ Five separate broker accounts to manage, each with their own token lifecycle; ⚠️ Deduplication logic adds latency (< 50 ms) and must be tested for edge cases (clock skew between broker systems).
**Alternatives considered:** Single broker (Kite only) with fallback to NSE hidden API on outage — simpler but loses 5× rate limit benefit and leaves a gap during broker maintenance windows; paid consolidated data feed — unnecessary cost given free broker APIs.
**Status:** Accepted

---

## ADR-0014 — NSE Hidden JSON API Integration
**Date:** 2026-06-05
**Deciders:** Founder
**Context:** The NSE website (nseindia.com) loads live data from undocumented but publicly accessible JSON endpoints — option chain, FII/DII net activity, put/call ratio, all indices including India VIX, and market status. These endpoints are widely used by open-source Indian market data libraries (nsepython, nsetools, nsepy, nse-data) and are consistently referenced in the Indian quant community. They provide real-time (intraday) data at zero cost with no API key required — only a valid session cookie obtained from an initial browser-like GET to nseindia.com. This is qualitatively different from Bhavcopy (EOD) and fills the gap between EOD data and broker WebSocket cost.
**Decision:** Implement `NSEHiddenAdapter` to access these endpoints: option chain (`/api/option-chain-indices?symbol=NIFTY`), FII/DII trade data (`/api/fiidiiTradeReact`), PCR (`/api/liveanalysis-pcr-allcombined`), all indices including India VIX (`/api/allIndices`), and market status (`/api/marketStatus`). The adapter maintains a session cookie (refreshed via a silent GET to `https://nseindia.com` every 30 minutes). Rate limit: 1 request per 3 minutes per endpoint (polite, avoids IP block). Document endpoint list and rate limit contract in `docs/JUGAAD.md`. Track ToS compliance status in PRB-002 (PROBLEM_LOG.md).
**Consequences:** ✅ Free real-time option chain OI + IV for all index options; ✅ Free intraday FII/DII net flow and PCR; ✅ Free India VIX real-time; ✅ Widely precedented in OSS community — substantial reverse-engineering work already done; ✅ No API key management — cookie-based session is self-renewing; ⚠️ PRB-002 remains open: NSE ToS does not explicitly permit or prohibit third-party programmatic access to these endpoints — use is tolerated by precedent, not contractually guaranteed; ⚠️ NSE has historically blocked cloud provider IP ranges (AWS, GCP, Azure) — deployment must use a residential ISP or a VPS with a non-datacenter IP for this adapter; ⚠️ Endpoint URLs and response schemas have changed in the past — the adapter must include schema validation and emit a health alert on parse failure.
**Alternatives considered:** NSE co-location data feed (enterprise, not relevant); paid option chain vendor (unnecessary given free source); polling Bhavcopy only (EOD latency not sufficient for intraday OI signals).
**References:** nsepython (GitHub); nsetools (GitHub); NSE website network traffic analysis; PRB-002 (PROBLEM_LOG.md); `docs/JUGAAD.md`
**Status:** Accepted

---

## ADR-0015 — Three-Tier User System (Founder / Paid / Trial)
**Date:** 2026-06-05
**Deciders:** Founder
**Context:** ADR-0012 established a "free-first" public tier that is permanently free. Canonical facts upgrade (2026-06-05) revised this: a permanent free public tier creates a free-rider problem, does not maximize conversion, and dilutes monetization from day one. The correct framing distinguishes the developer (Founder) from paying subscribers and traffic-funnel trial users. The Founder is the primary user of the product — a personal god-tier intelligence terminal. Public users either pay (Tier 1) or get a 7-day trial to decide (Tier 2). There is no permanent free public tier.
**Decision:** Three tiers:

Tier 0 — FOUNDER (developer only, hardcoded user ID list):
- Real-time everything (< 500 ms latency), all 5 broker APIs simultaneously
- All 25 signal types (see ADR-0016), no confidence threshold floor
- NSE hidden JSON APIs, YouTube transcript intelligence, Telegram public channel monitoring
- All delivery channels: personal WhatsApp + Telegram bot + desktop notifications + live CLI dashboard
- Zero restrictions, zero billing, zero delays — software owner mode

Tier 1 — PUBLIC PAID (₹499–999/month):
- Near-real-time (15-minute delay on live options data)
- Single broker API data (Kite)
- Core signals only: OI spike, PCR extreme, bulk/block, VIX alerts, FII/DII — confidence > 60
- Email + Telegram channel delivery
- Limited custom filters

Tier 2 — PUBLIC FREE TRIAL (7 days only, then hard paywall):
- EOD signals only (Bhavcopy-based, 6 pm IST digest)
- Nifty 50 + Bank Nifty only (no stock F&O)
- Top 3 signals per day, confidence > 80
- Email digest only, no Telegram
- No custom filters
- Hard paywall at day 8 — account locked until payment

Access control: tier is resolved at the data-access layer before any signal delivery. `user.tier` is stored in Postgres, gated on every delivery path. Tier 0 user IDs are hardcoded in the application config (not in the database) — they cannot be promoted or demoted via the billing system.

**Consequences:** ✅ Founder has permanently unrestricted access to the full product at no cost; ✅ Clear monetization from day 1 — no free-rider user base to support at infrastructure cost; ✅ 7-day trial is enough to demonstrate value to an active F&O trader; ✅ Conversion urgency is higher than permanent free tier; ⚠️ Higher conversion bar — must convince a user to pay within 7 days of signup; ⚠️ No viral free tier (ADR-0012 Accepted free-tier model is now superseded for public users — Founder tier replaces it for the developer only); ⚠️ Trial account hard-lock on day 8 requires robust billing integration and grace-period handling to avoid false positives.
**Alternatives considered:** Permanent free public tier (ADR-0012 model — creates free-rider problem, monetization is harder); paid-only from day 1 (no trial = lower conversion from cold traffic); freemium with limited signals permanent (worse than 7-day trial for conversion rate).
**Status:** Accepted

---

## ADR-0016 — All 25 Signal Types in Classifier
**Date:** 2026-06-05
**Deciders:** Founder
**Context:** The current Rust classifier (P1 implementation) supports 4 signal types: OI_SPIKE, SWEEP, BLOCK_DEAL, PCR_EXTREME. Full Indian F&O intelligence for the Founder tier requires 25 distinct signal types covering OI velocity, GEX, max pain, bulk/block, FII/DII, insider activity, delivery percentage, sector rotation, alternative data, and YouTube/Telegram-sourced intelligence. No free Indian platform computes all 25 signal types. This is the primary product differentiation.
**Decision:** Extend the Rust classifier to support all 25 signal types. Each signal type is defined by:
- Threshold formula (instrument-specific, configurable in `config/signals.toml`)
- Confidence score formula (0–100, deterministic)
- Tier routing: which tiers receive this signal type (Tier 0 receives all 25; Tier 1 receives core subset; Tier 2 receives no real-time signals)
- Delivery priority: URGENT (< 1 min delivery target), HIGH (< 5 min), NORMAL (< 15 min), DIGEST (EOD batch)

The 25 signal types are: OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT.

Signal types that require Python enrichment layer input (YOUTUBE_SENTIMENT, future TELEGRAM_MENTION) are emitted from the Python enrichment service as pre-classified `FlowEvent` records with the signal type already set — the Rust classifier passes them through after confidence validation without re-classifying. All other signal types are computed natively in the Rust classifier.

**Consequences:** ✅ Most comprehensive Indian F&O signal engine available; ✅ Founder tier receives all 25 signals — full intelligence terminal; ✅ Signal type taxonomy is stable and extensible (adding a 26th type is a config + code addition, not a schema change); ⚠️ Classifier complexity increases substantially — requires comprehensive unit tests per signal type with fixture data from real NSE sessions; ⚠️ YOUTUBE_SENTIMENT and TELEGRAM_MENTION require the Python enrichment layer to be running — classifier degrades gracefully (skips these signal types) if enrichment is unavailable; ⚠️ Some signal types (GEX_FLIP, GEX_EXTREME) require gamma data — available from Kite option chain API but not from Bhavcopy (Tier 0 and Tier 1 only).
**Alternatives considered:** Minimum viable classifier (4 signal types) for launch, expand later — acceptable for public tiers but inadequate for Founder tier personal use which is the primary motivation; external signal service (adds latency, cost, and dependency).
**Status:** Accepted

---

## ADR-0017 — GEX + Max Pain as First-Class Signals
**Date:** 2026-06-05
**Deciders:** Founder
**Context:** Gamma Exposure (GEX) and Max Pain are the most institutionally significant derived signals in Indian index options (Nifty, BankNifty). No free Indian platform computes them in real-time. GEX quantifies net dealer gamma positioning — when positive, dealers are long gamma and act as market stabilizers (buy dips, sell rips); when negative, dealers are short gamma and amplify moves (sell dips, buy rips). The GEX zero-cross (GEX_FLIP) is a regime change signal. Max Pain is the strike at which aggregate option seller losses are minimized — markets have a well-documented gravitational pull toward max pain as expiry approaches, strongest in the final 2 hours of expiry day. Computing these in real-time (every option chain snapshot) gives the Founder tier institutional-grade context that retail platforms do not offer.
**Decision:** Implement GEX calculator as part of the enrichment pipeline (Python enrichment service, not Rust classifier — requires floating-point gamma arithmetic). GEX formula: GEX = Σ(gamma_i × OI_i × lot_size_i × spot² / 100) summed over all active strikes for the front-month expiry, with calls contributing positively and puts contributing negatively. Update every option chain snapshot (every 3 minutes via NSEHiddenAdapter or Kite REST, whichever is active). Emit GEX_FLIP signal (ADR-0016 signal type) when GEX crosses zero. Emit GEX_EXTREME signal when GEX is at a 52-week high or low. Max Pain: for each snapshot, compute the strike that minimizes total option seller loss (sum of intrinsic value of all calls above the strike plus all puts below the strike). Emit MAX_PAIN_DIVERGENCE signal when spot is > 200 points from max pain for Nifty or > 150 points for BankNifty. GEX and Max Pain values are stored in ClickHouse `flow.gex_snapshots` table (append-only) and exposed via the Founder CLI dashboard.
**Consequences:** ✅ Unique differentiated signal — no free Indian platform offers real-time GEX or Max Pain; ✅ Institutional-grade analytics for Founder tier at zero additional data cost (derived from option chain data already being fetched); ✅ GEX_FLIP has strong empirical backing as a volatility regime signal in global index options literature; ✅ Max Pain is particularly powerful on expiry day (Thursday for BankNifty/Nifty weekly) — highest-value signal window is predictable; ⚠️ Accurate GEX requires gamma values from option chain — available via Kite Connect REST and NSE hidden API option chain response, but gamma may be absent for far OTM strikes (handle gracefully: skip strikes with missing gamma); ⚠️ GEX calculation is computationally light but runs every 3 minutes across ~200 active strikes per expiry — must be async and non-blocking in the enrichment service; ⚠️ 52-week GEX percentile requires storing historical GEX values — `flow.gex_snapshots` table must be retained for at least 52 weeks before GEX_EXTREME signals are reliable.
**Alternatives considered:** GEX as a display-only metric (no signal emission) — loses the regime-change alerting value; third-party GEX data vendor — no Indian vendor offers this; compute only on expiry day — misses regime-change signals mid-week.
**References:** GEX literature (Squeezemetrics, SpotGamma methodology); NSE lot size schedule; `services/enrichment/gex.py`; `flow.gex_snapshots` ClickHouse table definition
**Status:** Accepted
