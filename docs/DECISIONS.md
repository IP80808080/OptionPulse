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
| ADR-0013 | Jugaad Multi-Broker Stack (5 simultaneous broker APIs) | ~~Accepted~~ SUPERSEDED by ADR-0018 |
| ADR-0014 | NSE Hidden JSON API Integration | Accepted |
| ADR-0015 | Three-Tier User System (Founder / Paid / Trial) | Accepted |
| ADR-0016 | All 25 Signal Types in Classifier | ~~Accepted~~ SUPERSEDED by ADR-0019 |
| ADR-0017 | GEX + Max Pain as First-Class Signals | Accepted |
| ADR-0018 | 7-Broker Jugaad Stack (Shoonya + Alice Blue; supersedes ADR-0013) | Accepted |
| ADR-0019 | 28 Signal Types — 3 Tier-0 Bonus Signals (supersedes ADR-0016) | Accepted |
| ADR-0020 | Plan Depth Upgrade — God-Tier ITER-002 Overhaul | Accepted |
| ADR-0021 | Broker ToS + SEBI Compliance Audit — Derived-Signals-Only Delivery | Accepted |
| ADR-0022 | Qwen2.5:14b primary narrative model + deterministic template fallback (builds on ADR-0002) | Accepted |
| ADR-0023 | PAID-Tier Source Allowlist — clears PRB-002/004/005/006 by restricting paid delivery to Kite + Bhavcopy (builds on ADR-0021) | Accepted |
| ADR-0024 | Phase exit gates = build-complete, not launched — commercial go-live is a separate non-blocking checklist | Accepted |
| ADR-0034 | Multi-broker manual-confirm execution hand-off (Tier-0 founder-only; crosses B-SCOPE-1, never B-CMP-1) | Accepted |
| ADR-0035 | Multi-provider AI narrative backend — switchable registry, no single-vendor lock-in (builds on ADR-0002/0022) | Accepted |
| ADR-0036 | Backend observability stack — structlog + Prometheus + OpenTelemetry, OSS self-hosted | Accepted |
| ADR-0037 | Internal-only self-tuning confidence calibration — win-rate calibrates thresholds, never surfaces | Accepted |
| ADR-0038 | P5.G "god-tier" scaffolds upgraded to production grade, executed money-core-first (refines the P5 sub-ordering) | Accepted |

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

**Amendment (P3.4 — 2026-06-14):** Razorpay replaces Stripe (S3.2) as the Paid-tier billing processor for the India product. `services/api/billing/razorpay.py` (`RazorpayBillingService`) handles four webhook lifecycle events — `payment.captured` (→ `subscriptions.status='active'`, `users.tier='paid'`, mint paid Telegram invite via B-CMP-3 DB-checked manager), `subscription.charged.failed` (→ `status='grace_period'`, 3-day grace), `subscription.cancelled` (→ `status='cancelled'`, `users.tier='trial'`, soft-remove from paid Telegram), and `subscription.completed`. Every transition is written through `ComplianceStore.audit()` — INSERT-only into `audit_log` (B-CMP-2 preserved; `subscriptions`/`users` are not append-only tables, so their UPDATEs are legitimate). Webhook authenticity is verified with a native HMAC-SHA256 check of the raw body against `/run/secrets/razorpay_webhook_secret` (B-SEC-1); an invalid signature raises `InvalidWebhookSignature` → HTTP 401. `services/api/routers/billing.py` exposes `/billing/subscribe/{plan}`, `/billing/webhooks/razorpay`, `/billing/subscription/status`. No `telegram_user_id` column exists, so the cancel path reads it from the Razorpay subscription `notes` (schema-free); the `razorpay` SDK is lazy-imported (absent from the billing CI image).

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

**Amendment (P0.3 — 2026-06-10):** `db/clickhouse/migrations/002_indian_fo_schema.sql` is the canonical DDL. `flow.events` extended with 18 additional columns (underlying_index, lot_size, expiry_series, expiry_date, strike, option_type, is_index, oi_change, oi_5d_avg, pcr, iv_rank, signal_type, confidence, india_vix, fii_net_today, max_pain, gex_total, days_to_expiry). `proto/flow.proto` updated: `RawEvent` (8 fields), `FlowEvent` (24 fields, tier_min for 3-tier routing), `EnrichedEvent` (15 fields). Rollback path: `002_indian_fo_schema_down.sql`.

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
**Status:** Superseded by ADR-0018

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
**Status:** Superseded by ADR-0019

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

---

## ADR-0018 — 7-Broker Jugaad Stack (Shoonya + Alice Blue added; supersedes ADR-0013)
**Date:** 2026-06-05
**Deciders:** Founder

**Context:** ADR-0013 established a 5-broker simultaneous stack (Kite + Upstox + Dhan + Fyers + Angel One). Two additional free Indian broker APIs have been identified that add material value: (1) Shoonya (Finvasia) — zero brokerage on F&O (unique in the market), 500+ WebSocket instrument cap, 30-day persistent token (no daily re-login), and MCX commodity F&O segment support; (2) Alice Blue ANT API — unlimited WebSocket instrument subscriptions (no published cap), MCX segment support, and active community maintenance. Adding these two fills the MCX commodity F&O gap in the data stack (previously only Kite supported MCX segment), adds instrument breadth beyond 3,000 instruments, and provides a 7th failover layer with a persistent-token advantage for unattended deployment. Both accounts are free to open (instant Aadhaar e-KYC). Both broker APIs are subject to the same derived-signal-only redistribution constraint as the existing five brokers (PRB-004, PRB-005 track the ToS review). B-DATA-2 (soft boundary) requires this ADR to expand the primary ingestion source mix.

**Decision:** Expand MultiProviderRegistry to include ShoonyaAdapter (failover #5) and AliceBlueAdapter (failover #6). Priority chain: kite → upstox → dhan → fyers → angel → shoonya → alice. Shoonya is promoted to MCX primary due to zero brokerage (allows test executions at zero cost) and persistent token. Alice Blue serves as the broadest-coverage fallback (unlimited instrument cap). Combined effective WebSocket capacity: 5,000+ simultaneous instruments. MCX commodity F&O (CRUDEOIL, GOLD, GOLDM, SILVER, NATURALGAS, COPPER) streams through a dedicated `MCXCommodityAdapter` backed by Kite MCX segment (primary) and Shoonya MCX segment (failover). COMMODITY_CORRELATION signals derived from MCX OI changes are Tier 0 only pending PRB-004/PRB-005 resolution. ToS for Shoonya and Alice Blue must be reviewed before Tier 1 paid delivery of signals derived from their feeds (PRB-004, PRB-005). Tier 0 (founder internal use, no redistribution) is unblocked immediately.

**Consequences:** ✅ 7× effective rate limits across broker REST APIs; ✅ MCX commodity F&O now fully covered (crude oil, gold, silver, natural gas — market closes 11:55 PM IST, provides overnight context for next-day equity options); ✅ Zero brokerage on Shoonya enables cost-free trade testing; ✅ Persistent tokens on Dhan and Shoonya provide unattended deployment without daily re-auth complexity; ✅ Unlimited WebSocket cap on Alice Blue removes instrument subscription ceiling; ⚠️ PRB-004 (Shoonya) and PRB-005 (Alice Blue) are open — Tier 1 paid signals derived from these feeds are blocked until both are resolved; ⚠️ MCX segment adds extended-hours data (9 AM–11:55 PM IST) — ingestion service must handle commodity market hours separately from equity market hours (9:15 AM–3:30 PM IST).

**Carries forward from ADR-0013:** Round-robin load distribution, automatic failover on disconnect, deduplication by `(instrument_token, ts)` composite key, health-check interval 30 seconds, Prometheus metrics per adapter.

**Alternatives considered:** Keep 5-broker stack, add MCX data via a separate paid commodity vendor — unnecessary cost given Kite already has MCX segment; add only Shoonya (not Alice Blue) — Alice Blue's unlimited instrument cap is a meaningful differentiator worth the minimal setup cost.

**References:** `services/ingestion/market_data/adapters/shoonya.py`; `services/ingestion/market_data/adapters/alice.py`; `services/ingestion/market_data/adapters/mcx.py`; ADR-0013 (Superseded); PRB-004; PRB-005; `docs/JUGAAD.md` §Section 12

**Status:** Accepted

---

## ADR-0019 — 28 Signal Types (3 Tier-0 Bonus Signals; supersedes ADR-0016)
**Date:** 2026-06-05
**Deciders:** Founder

**Context:** ADR-0016 established 25 signal types as the complete classifier taxonomy. Three additional Tier-0-only signal types have been identified that materially expand Founder intelligence without affecting any public tier: (1) COMMODITY_CORRELATION — MCX commodity OI spike cross-referenced with equity sector options positioning (crude oil OI surge → ONGC/BPCL equity alert); (2) GAMMA_SQUEEZE — real-time Black-Scholes Greek computation identifies strikes where gamma_per_lot exceeds 2× average, indicating a potential gamma squeeze scenario; (3) PRE_EARNINGS_IV — 5-day pre-results IV expansion tracking with implied move computation (ATM straddle / stock price), flagging when IV is below historical pre-earnings percentile. All three are descriptive signals (observe and report, never advise), Tier 0 only, and are computed in the Python enrichment service (not the Rust classifier). They do not change the Paid or Trial signal set. They do not alter any subscriber-facing contracts.

**Decision:** Add COMMODITY_CORRELATION, GAMMA_SQUEEZE, and PRE_EARNINGS_IV as Tier-0-exclusive signal types. All three are emitted from the Python enrichment service as pre-classified `FlowEvent` records with `tier_min=0` (FOUNDER only). The Rust classifier receives and passes through these events without reprocessing (same pattern as YOUTUBE_SENTIMENT). COMMODITY_CORRELATION requires MCX adapter (ADR-0018) to be running. GAMMA_SQUEEZE requires the real-time Greeks calculator to be running (FOUNDER phase). PRE_EARNINGS_IV requires the earnings_iv_tracker module (FOUNDER phase) and `flow.earnings_iv_history` ClickHouse table. All three signals pass through the SEBI advice filter before delivery — signals describe observed data patterns only (B-AI-1 enforced). The advice filter CI battery is extended to cover descriptions of all three new signal types.

**Consequences:** ✅ Founder intelligence expands from 25 to 28 signals — includes unique signals no public platform provides; ✅ COMMODITY_CORRELATION creates cross-asset signal correlation unavailable on any Indian retail platform; ✅ GAMMA_SQUEEZE is a precursor alert to rapid options market moves; ✅ PRE_EARNINGS_IV quantifies whether options are cheap or expensive ahead of results season (descriptive framing only); ✅ Public tiers are unaffected — no Paid or Trial subscriber receives these signals; ⚠️ COMMODITY_CORRELATION depends on MCX data feed being healthy — if MCX adapter fails, signal is suppressed (not emitted) rather than erroring; ⚠️ GAMMA_SQUEEZE requires Greeks computation — only available when option chain greeks are present (Kite or NSE option chain with gamma field); ⚠️ PRE_EARNINGS_IV requires 2+ historical results cycles per stock before percentile becomes meaningful — new stocks in the universe will have low confidence until they have accumulated history.

**Alternatives considered:** Keep 25 signals and add the new types later — defers founder-tier value with no benefit; publish all 3 signals to Tier 1 (paid) — PRE_EARNINGS_IV and GAMMA_SQUEEZE have ToS implications from the broker feeds they rely on; pre-earnings signal as paid-tier feature — increases PRB-004/005 urgency without meaningful monetization benefit at current subscriber count.

**References:** `services/enrichment/commodity_correlation.py`; `services/enrichment/gamma_squeeze.py`; `services/enrichment/earnings_iv_tracker.py`; ADR-0016 (Superseded); ADR-0017; ADR-0018; `docs/FOUNDER_TIER.md` §Pre-Earnings IV Analysis Engine; `docs/FOUNDER_TIER.md` §Real-Time Options Greeks Dashboard

**Status:** Accepted

---

## ADR-0020 — Plan Depth Upgrade (God-Tier ITER-002 Overhaul)
**Date:** 2026-06-05
**Deciders:** Founder

**Context:** The ITER-002 plan (India pivot, established via ADR-0008 through ADR-0017) had correct strategic direction but insufficient depth in several dimensions: (1) broker stack was 5-broker, missing two high-value free additions (Shoonya zero-brokerage + Alice Blue unlimited instruments); (2) MCX commodity F&O was referenced in alt-data but not integrated as a first-class data stream; (3) BSE hidden JSON APIs (bulk deals, insider trading, corporate announcements via api.bseindia.com) were undocumented alongside their NSE equivalents; (4) PLAYBOOK steps for FOUNDER phase lacked full technical specs for three distinct god-tier capabilities (real-time Greeks, pre-earnings IV, Thursday expiry automation); (5) ROADMAP.md was a 51-line stub vs the depth of other planning docs. The founder's principle — build the most powerful personal system first, monetize it second — requires the plan to be elaborated at the depth level that makes each implementation step unambiguous. This /flow-begin resets the PLAYBOOK pointer and re-establishes the full plan with maximum depth.

**Decision:** This ADR formalizes the god-tier depth upgrade applied on 2026-06-05:
1. 7-broker stack (ADR-0018 supersedes ADR-0013)
2. 28 signal types — 25 core + 3 Tier-0 bonus (ADR-0019 supersedes ADR-0016)
3. MCX commodity F&O as first-class data stream (CRUDEOIL, GOLD, SILVER, NATURALGAS, COPPER) via KiteAdapter + ShoonyaAdapter MCX segment
4. BSE hidden JSON APIs integrated alongside NSE hidden APIs (PRB-006 tracks ToS review)
5. ROADMAP.md: full 588-line rewrite with all phases, workstreams, exit gates, signal matrix, cost table, financial model
6. PLAYBOOK.md P0.1 expanded: ShoonyaAdapter + AliceBlueAdapter full technical specs added
7. FOUNDER phase expanded: real-time Greeks calculator, pre-earnings IV analysis engine, Thursday expiry 15-step automation protocol
8. JUGAAD.md expanded: MCX section, BSE hidden APIs, Playwright Kite login automation, 7-broker comparison table
9. FOUNDER_TIER.md expanded: MCX intelligence layer, competitive advantage table (vs Sensibull/Opstra/Quantsapp)
10. PLAYBOOK position confirmed at P0.1 (unchanged — step not yet started)
11. Open PRB-004 (Shoonya ToS), PRB-005 (Alice Blue ToS), PRB-006 (BSE hidden API ToS)
12. No phase shift — still P0, still ITER-002, version stays 0.2.0

**Consequences:**
**Carries forward:** All 16 Done steps from ITER-001 history (S0.0–S3.3); all step definitions from P0.1 through TRIAL.3; all existing Accepted ADRs (ADR-0001–ADR-0012, ADR-0014, ADR-0015, ADR-0017); all key learnings L1–L35 in MEMORY.md.
**New work added:** ShoonyaAdapter, AliceBlueAdapter, MCXCommodityAdapter implementations; BSE hidden JSON API integration; COMMODITY_CORRELATION, GAMMA_SQUEEZE, PRE_EARNINGS_IV enrichment services; real-time Greeks calculator; earnings_iv_tracker; Thursday expiry automation in FOUNDER phase; PRB-004/005/006 open for ToS review before Paid Tier launch.
**Phase shift:** None — P0, ITER-002, version 0.2.0.
**Risk items:** PRB-004/005/006 block Tier 1 paid delivery from new broker feeds and BSE APIs until resolved. Tier 0 founder use proceeds without restriction.

**References:** ADR-0013 (Superseded), ADR-0016 (Superseded), ADR-0018, ADR-0019; `docs/ROADMAP.md`; `docs/PLAYBOOK.md`; `docs/JUGAAD.md`; `docs/FOUNDER_TIER.md`; PRB-004, PRB-005, PRB-006

**Status:** Accepted

---

## ADR-0021 — Broker ToS + SEBI Compliance Audit — Derived-Signals-Only Delivery
**Date:** 2026-06-12
**Deciders:** Founder
**Context:** PRB-002 (NSE hidden API ToS) and PRB-003 (Zerodha Kite ToS for commercial redistribution) were opened at the start of ITER-002 as S1 blockers requiring resolution before Paid Tier delivery. P0.8 mandated a formal ToS review across all 9 data sources (7 broker APIs + NSE + BSE hidden APIs) and a SEBI regulatory framing audit. The core question: does delivering signals DERIVED from broker WebSocket data constitute "redistribution of market data" under each broker's ToS?

**Decision:** Delivering OptionPulse signals (structured FlowEvent objects describing observed order-flow patterns — e.g., "NIFTY 18000CE OI added 45L in 10 min, 5-day avg 8L, ratio 5.6×") is NOT redistribution of raw market data. The architecture enforces this at the ingestion layer: raw ticks flow to `flow.raw` (internal only), enriched FlowEvents flow to `flow.enriched` (delivery layer reads this), and no delivery service has access to raw broker data. This "derived analytics" approach satisfies every reviewed broker ToS.

**SEBI regulatory position:** OptionPulse is a data analytics product, not an Investment Adviser (SEBI IA Regs 2013) or Research Analyst (SEBI RA Regs 2014). AI narratives are descriptive only (B-AI-1, enforced by advice_filter.py + 30-case CI battery including Indian F&O-specific patterns).

**PRB-003 (Kite ToS):** CLOSED. Zerodha Kite ToS §3.2 prohibits reselling raw Market Data. Delivering derived signals (not raw ticks) complies. Decision: Kite WebSocket for internal computation only; no raw tick data in any delivery channel.

**PRB-002 (NSE hidden API ToS):** Scope narrowed — Tier 0 (Founder internal use) unblocked. NSE hidden APIs used for internal signal computation only; raw JSON never delivered to any subscriber. Paid Tier delivery gated pending formal NSE ToS review (PRB-002 remains open for Paid Tier; not a blocker for Founder use).

**Consequences:**
✅ PRB-003 (Kite ToS) formally closed — Paid Tier delivery from Kite-derived signals is architecturally compliant.
✅ PRB-002 (NSE hidden API) narrowed — Tier 0 unblocked; Paid Tier scope clarified (derived signals from NSE data = lower risk than raw redistribution).
✅ Architecture enforces derived-signals-only: raw data never reaches delivery layer by design, not just policy.
✅ 30-case Indian F&O advice-filter battery added to CI (P0.8) — SEBI IA/RA boundary enforced in code.
⚠️ PRB-004 (Shoonya), PRB-005 (Alice Blue), PRB-006 (BSE hidden APIs) remain open for Paid Tier delivery gating.
⚠️ legal/TOS.md should be reviewed by a qualified Indian securities law practitioner before Paid Tier launch.

**References:** `legal/BROKER_TOS_REVIEW.md`; `legal/SEBI_COMPLIANCE_NOTES.md`; `legal/TOS.md`; ADR-0008; ADR-0010; PRB-002 (narrowed); PRB-003 (closed); B-AI-1; B-DATA-1; B-CMP-1

**Status:** Accepted

---

## ADR-0022 — Qwen2.5:14b primary narrative model + deterministic template fallback

**Context:** ADR-0002 fixed AI narratives as descriptive-only, enforced by system prompt + deterministic filter + CI battery. P2.4 must choose the concrete local model and a degradation path that (a) never holds an alert on the LLM (B-AI-2) and (b) never ships directive text (B-AI-1). OSS-first: no paid or cloud LLM.

**Decision:** Ollama runs locally with Qwen2.5:14b as the primary narrative model and Llama3:8b as fallback. For every signal a deterministic, numbers-only per-signal template (covering all 25 signal types) is generated first. The LLM output is used only when it passes the live advice-filter; otherwise — and on any Ollama timeout (8 s) or transport error — the template ships. The filled template is itself re-checked by the filter, with a minimal factual fallback if it ever trips. Narratives are built only from real classified-event fields (B-AI-3). This builds on ADR-0002, which remains the governing descriptive-only decision; it does not supersede it.

**Consequences:**
✅ Zero-cost, self-hosted (OSS-first); no data egress to a third-party LLM.
✅ Alerts never block on the LLM — the template is always available (B-AI-2).
✅ Two independent layers of B-AI-1 enforcement: filtered LLM output plus an always-safe deterministic template.
⚠️ Template narratives are terse (numbers only) when Ollama is unavailable.

**Alternatives:** Cloud LLM (cost + data egress — rejected, OSS-first); LLM-only with no template (violates B-AI-2 graceful degradation); template-only (loses narrative richness).

**References:** ADR-0002 (governing descriptive-only decision); `services/enrichment/narrative.py`; `services/enrichment/advice_filter.py`; B-AI-1; B-AI-2; B-AI-3

**Status:** Accepted

---

## ADR-0023 — PAID-Tier Source Allowlist (clears PRB-002/004/005/006)
**Date:** 2026-06-15
**Deciders:** Founder

**Context:** The FOUNDER→PAID phase advance was held (phase-gatekeeper HOLD) on four open redistribution-ToS problems: PRB-002 (NSE hidden JSON APIs, S1), PRB-004 (Shoonya, S1), PRB-005 (Alice Blue, S1), PRB-006 (BSE hidden JSON APIs, S2). ADR-0021 cleared the broker stack on a "derived signals ≠ raw market-data redistribution" basis, and PRB-003 (Kite) resolved on the same basis. A 2026-06-15 review of NSE's published **Data Usage and Data Sharing Policy** surfaced a material limit on that thesis for NSE specifically: NSE's policy states that redistributing **derived** data *externally* requires a separate NSE arrangement/fee — i.e. the derived-vs-raw distinction does **not** by itself authorise pushing NSE-hidden-API-derived signals to paying subscribers. (Sources: NSE Data Usage & Sharing Policy PDF; NSE market-data policy page. Shoonya/Alice Blue/BSE clause text was not machine-retrievable — their pages are JS-rendered or relocated — but the resolution below does not depend on that text.)

**Decision:** PAID-tier (Tier 1) delivery is restricted to signals whose ingestion `source ∈ {kite, bhavcopy, nse_bhavcopy}` — the cleared sources only. This is the **already-implemented** `PAID_CLEARED_SOURCES` allowlist enforced at *both* paid delivery layers: `services/delivery/email/paid_alert_emailer.py:53` (definition + check at :86) and `services/delivery/telegram/channel_manager.py:85` (imported, not duplicated). Every source carrying an open ToS question — NSE hidden JSON APIs, Shoonya, Alice Blue, BSE hidden JSON APIs — is **excluded from paid delivery by this allowlist** and is used for **Tier 0 (founder, internal, no redistribution) only**. Cleared paid sources: **Kite** (Zerodha is an NSE member operating under its own NSE data arrangement; Kite ToS §3.2 permits derived-signal delivery — PRB-003) and **NSE Bhavcopy** (public-domain EOD CSV). Consequently the commercial-redistribution question for paying subscribers **never arises** for the four gated sources, satisfying B-DATA-1 by sourcing rather than by the derived-data argument.

This resolves PRB-002/004/005/006 to the extent they gate the PAID phase. It does **not** supersede ADR-0021; it narrows the operative basis for NSE/BSE/Shoonya/Alice Blue from "derived is fine" to "not a paid source at all," which is strictly more conservative.

**Consequences:**
✅ FOUNDER→PAID advance unblocked — no source feeding paid delivery has an unresolved ToS question.
✅ Control is architectural and pre-existing (allowlist at both delivery layers), not policy-only.
✅ NSE's "derived external redistribution needs a separate arrangement" is honoured by not redistributing NSE-hidden-derived signals to paid at all.
⚠️ PAID signal breadth is bounded to Kite + Bhavcopy-derived signals. Bulk/Block/Insider signals sourced from BSE hidden JSON or NSE hidden APIs do **not** reach paid under this allowlist; to deliver those to paid later, source them from the official **public** NSE/BSE bulk-block download (statutory public disclosures) under a cleared source tag — a documented forward action, not a launch blocker.
⚠️ **Ingestion source-tagging must be verified**: NSE-hidden-API-derived events must be tagged with a source NOT in the allowlist (e.g. `nse_hidden`/`nse`), never `nse_bhavcopy`. A verification of the classifier/ingestion source tags is recommended before first paid send.
⚠️ For NSE, a formal review by qualified Indian securities counsel remains advisable before scale; the sourcing constraint removes the launch-blocking risk but is not a substitute for counsel sign-off if NSE-hidden-derived delivery is ever extended to paid.

**Alternatives:** (a) Obtain a paid NSE data-redistribution arrangement/fee — deferred, unnecessary while paid uses Kite + Bhavcopy. (b) Resolve on ADR-0021's derived-vs-raw thesis alone — rejected for NSE given the Data Usage Policy finding. (c) Keep the phase blocked pending external counsel — rejected as disproportionate given the architectural exclusion already in place.

**References:** ADR-0021 (broker ToS audit — governing); PRB-002/003/004/005/006; `legal/BROKER_TOS_REVIEW.md`; `services/delivery/email/paid_alert_emailer.py`; `services/delivery/telegram/channel_manager.py`; B-DATA-1; B-CMP-3

**Status:** Accepted

---

## ADR-0024 — Phase exit gates = build-complete, not launched
**Date:** 2026-06-15
**Deciders:** Founder

**Context:** The FLOW PAID and TRIAL exit gates were written as *commercial-launch* gates — PAID required "first 3 real paying subscribers + Razorpay confirmed in production"; TRIAL required a measurable trial-to-paid funnel. For a solo founder still **building** the backend, that is a deadlock: you cannot get paying subscribers before the product exists and is marketed, yet the gate blocks you from building the next phase until subscribers exist. It also conflated two different things — *is the phase built?* vs *has the business launched?* — into one gate, and contradicted the actual hard boundary: B-PLAN-1 in `BOUNDARIES.md` requires Part 1 backend to be **"functionally complete"** before frontend, not "earning revenue." The launch wording was an over-specification in FLOW.md, not a boundary.

**Decision:** A phase **exit gate verifies BUILD completeness only**: the phase's steps are Done, code is shipped, tests/CI are green, docs are synced (INV-1..INV-12), and no open S1/S2 problem is owned by the phase. Commercial **go-live** — real paying subscribers, live delivery monitoring, email open-rate, Razorpay in production — is a **separate, non-blocking milestone** tracked in `LAUNCH_CHECKLIST.md`. Go-live never blocks advancing a phase or building the next one. The PAID and TRIAL lifecycle exit gates in `FLOW.md` are reworded accordingly, and the B-PLAN-1 operational wording is aligned to BOUNDARIES' "functionally complete" (built + tested through TRIAL) rather than "3 paying subscribers."

This does **not** weaken any hard boundary: B-PLAN-1 (frontend after backend), B-AI-1 (descriptive-only), B-CMP-2/3 (append-only / tier gating), and B-DATA-1 (source clearance) are unchanged. Frontend (FE1/FE2/FE3) still starts only after the backend is functionally complete through TRIAL. The 7-day TRIAL hard gate (DB-enforced) is unchanged.

**Consequences:**
✅ The founder builds the whole backend (P0 → TRIAL) without a chicken-and-egg launch deadlock; launch happens once, when ready, not between phases.
✅ "Built" and "launched" are tracked separately and honestly — `LAUNCH_CHECKLIST.md` remains the real go-live sign-off; faking it is neither required nor possible.
✅ The phase-gatekeeper now advances on objective, automatable criteria (steps Done + CI green + no S1/S2), removing the manual real-world hold for build progress.
⚠️ A phase being "complete" no longer implies it is live in production — every consumer of phase status must read `LAUNCH_CHECKLIST.md` for go-live state. Documented in ROADMAP and the checklist.

**Alternatives:** (a) Keep launch-gates and force the founder to market mid-build — rejected (deadlock, and it pressures faking the checklist). (b) Delete the launch criteria entirely — rejected (go-live validation is still required before real customers; it just shouldn't block building). (c) Drop the phase system — rejected (sequencing/ordering value remains).

**References:** ADR-0011 (frontend-last); B-PLAN-1; `docs/FLOW.md` (lifecycle exit gates + Gate Rules); `docs/LAUNCH_CHECKLIST.md`; `docs/ROADMAP.md`

**Status:** Accepted

---

## ADR-0025 — Frontend stack: Next.js (App Router) SSR dashboard, Authentik BFF SSO, SSE real-time feed
**Date:** 2026-06-16
**Deciders:** Founder

**Context:** FE1 is the first-ever frontend phase (B-PLAN-1 unlocked 2026-06-16; Part 1 backend P0→TRIAL build-complete). The dashboard must be fast (SSR, sub-second TTFB), SEO/AEO/GEO-discoverable (server-rendered marketing + content, JSON-LD, OpenGraph, `sitemap.xml`, `robots.txt`, `llms.txt`), authenticate via the **existing** Authentik OIDC IdP, stream a tier-gated real-time signal feed, and present tier-aware locked views **without leaking tier-restricted numeric data to a lower tier** (B-CMP-3). A research pass (4 analysts) surfaced a scope reality: the backend "API" the dashboard is meant to read is **not yet assembled** — `services/api/` holds only unmounted router *factories* (`create_*_router`), with **no `FastAPI()` app, no Authentik `/login`+`/callback` session routes, no SSE endpoint, and no concrete `query_live`/`query_eod` readers**. So FE1 cannot "read existing API only" literally; the API-assembly + read/stream/session glue is a backend prerequisite that FE1 must stand up first. No existing ADR specifies the frontend stack (ADR-0011 governs only *when* frontend may start; ADR-0024 reframed the gate as build-complete).

**Decision:** Build the dashboard as a **Next.js (App Router) application** under a top-level `web/` directory, on Node, **self-hosted** in the existing Docker/Gitea stack (OSS-first; no Vercel), reading **only** the OptionPulse backend over HTTP.
1. **Rendering — Next.js App Router (RSC + streaming SSR).** Server Components let tier gating happen at the render boundary, so lower-tier numeric values are **never serialized into the SSR HTML or hydration JSON** (`__NEXT_DATA__`). First-class `metadata`/`sitemap.ts`/`robots.ts` cover SEO/AEO/GEO. (Rejected: Pages Router — weaker server-gating story; client-only SPA — poor SEO and forces client-side fetch of gated values, risking B-CMP-3 leak.)
2. **SSO — BFF (Backend-for-Frontend).** Next.js server route handlers drive the **existing** `AuthentikClient` OIDC Authorization-Code + PKCE flow, hold the session **server-side**, and proxy to FastAPI carrying the session identity. The browser holds only a short-lived `httpOnly`/`Secure`/`SameSite` session cookie; **no client_secret, API key, or token ever reaches the client bundle** (B-SEC-1, no `NEXT_PUBLIC_*` secret). Tier is **re-derived server-side from the DB via `TierGuard`** (authoritative, fail-closed) — the Authentik claim is treated only as a hint, never trusted for gating.
3. **Real-time — Server-Sent Events (EventSource), not WebSocket.** The feed is unidirectional server→client; SSE auto-reconnects natively (`Last-Event-ID`), traverses proxies/HTTP cleanly, and is gated on the existing request-auth layer. Every event is filtered through `TierGuard.can_access_signal` **before serialization**, and the connection re-checks tier on reconnect / has a bounded TTL so a lapsed paid or day-7-expired trial stops receiving paid data mid-stream. (WebSocket reserved only if bidirectional interactivity is later needed.)
4. **Backend glue is part of FE1, not a frontend concession.** FE1 first assembles the FastAPI app (mount the existing router factories + CORS locked to the dashboard origin), adds the Authentik session routes + a concrete `get_session_user`, concrete `query_live`/`query_eod` readers, the SSE `/api/v1/signals/stream` endpoint, and tier-gated read endpoints for the OI-heatmap/VIX/PCR/GEX/max-pain/option-chain views (reading existing derived state: Valkey `live:vix`/`gex:*`, ClickHouse `flow.enriched`/`flow.oi_snapshots`, the option-chain scraper's `max_pain`). Views with no backing endpoint yet ship as tier-aware "coming soon" shells — **never** scraping internal stores or inventing data.
5. **Copy is descriptive-only (B-AI-1) and CI-gated.** All frontend-authored strings (UI chrome, SEO meta, JSON-LD, OG, `llms.txt`) are a **new** content surface the runtime advice-filter does not cover; FE1 adds a frontend copy check (mirroring the advice-filter battery) so "bullish/bearish/buy/sell/target/should/smart-money" cannot enter via UI text.
6. **CI — a separate Node/Next.js Gitea job** (`.gitea/workflows/frontend.yml`): `npm ci` → lint → typecheck → `next build` → unit tests, scoped to `web/`, **independent** of the Python/Rust jobs (Gitea Actions only — never `.github/workflows`).

**Consequences:**
✅ One fast, crawlable web surface delivers tier-appropriate signals; SSR/RSC makes B-CMP-3 no-leak enforceable at the render boundary instead of via fragile CSS-hiding.
✅ BFF keeps every secret and token server-side (B-SEC-1); tier stays single-sourced in the DB via `TierGuard` (no split-brain with an Authentik claim).
✅ SSE gives native auto-reconnect with minimal new protocol surface; the existing `TierGuard` gates the stream.
⚠️ FE1 carries real **backend** work (app assembly, session routes, SSE, read endpoints) that P3 left as unmounted factories — sequenced as the first FE1 sub-steps; this is glue, not new business logic, and adds no DB migration or data source (B-DATA-1 untouched; the existing ADR-0023 source allowlist still gates what reaches paid).
⚠️ A new Node toolchain lengthens the serial self-hosted CI; the green-CI baseline becomes the existing distinct job-names **plus** the new frontend job.
⚠️ New public web surface = new attack surface (CORS lockdown, cookie flags, SSE rate-limit, no client-side secrets) — hardened per B-SEC-1 in the scaffold.

**Alternatives:** (a) Client-only SPA (Vite+React) — rejected: poor SEO/AEO/GEO and client-side fetch of gated values risks B-CMP-3 leak. (b) WebSocket transport — rejected: bidirectional overhead unneeded for a server→client feed. (c) Managed Vercel hosting — rejected: conflicts with the OSS-first self-hosted Docker/Gitea principle. (d) Defer all backend glue to a separate backend phase — rejected: it is thin read/stream/session glue over existing contracts, and splitting it would strand FE1 with nothing to call.

**References:** ADR-0011 (frontend-last sequencing); ADR-0024 (build-complete gates); ADR-0023 (PAID source allowlist the dashboard's API enforces); B-PLAN-1, B-CMP-3, B-AI-1, B-SEC-1, B-DATA-1; `docs/PLAYBOOK.md` FE1.1–FE1.6; `feedback_cicd_docker_only`, `feedback_oss_first`

**Status:** Accepted

---

## ADR-0026 — PDF report engine: WeasyPrint (Python, HTML+CSS→PDF) for the FE2 weekly digest
**Date:** 2026-06-16
**Deciders:** Founder

**Context:** FE2 requires generating a weekly F&O intelligence PDF (top signals, FII/DII summary, expiry analysis) every Sunday evening, emailing it to active Tier 1 (paid) subscribers via the existing Listmonk client. Three engine options were evaluated: WeasyPrint (Python, HTML+CSS→PDF via libpango/Cairo), reportlab (Python, programmatic canvas API), and Puppeteer/Playwright (Node, headless Chromium). The decision must satisfy: OSS-first / self-hosted (ADR-0025 philosophy), solo-founder maintainability, no new Docker service or toolchain, SEBI-safe copy (B-AI-1 — all dynamic text must pass `FILTER.is_safe()`), and source filtering (ADR-0023 `PAID_CLEARED_SOURCES` — all data queried for the PDF must be filtered to `{'kite','bhavcopy','nse_bhavcopy'}`).

**Decision:** Use **WeasyPrint** (Python) as the PDF rendering engine. The weekly report HTML template lives at `templates/pdf/weekly_report.html` (Jinja2; same root as the existing `templates/email/` templates). `WeeklyReportGenerator` is a Python service under `services/reports/`, scheduled via APScheduler Sunday 19:00 IST inside the existing delivery service (same pattern as `TrialFunnelAnalytics.schedule_daily`). Delivery uses the existing `ListmonkClient.create_campaign` with the PDF bytes attached, Tier 1 only (B-CMP-3, TierGuard at send time). No new Docker image, no headless browser process, no new Python microservice container.

Reasoning for each option:
1. **WeasyPrint (chosen):** Pure Python install (`pip install weasyprint`); system lib dependency (pango/cairo via `apt-get`) added to the delivery Docker image only. Jinja2 HTML+CSS templates are maintainable without code changes. No browser process overhead on self-hosted infra. CSS support is HTML4-era (no flexbox/grid Level-3) — sufficient for a data digest table layout. Aligns with OSS-first, no new toolchain.
2. **reportlab (rejected):** Imperative canvas API; template changes require code edits, not HTML/CSS edits. Disproportionately complex for a weekly digest format. No benefit over WeasyPrint for this use case.
3. **Puppeteer/Playwright (rejected):** Adds a headless Chromium process (~150 MB binary) and a new Node Docker service for a feature that does not require pixel-perfect browser rendering. The PDF is a data digest, not a dashboard screenshot. Increases self-hosted infra resource cost and CI complexity for no functional gain.

**Scheduling:** APScheduler `CronTrigger(day_of_week='sun', hour=19, minute=0, timezone='Asia/Kolkata')` inside `services/reports/delivery.py` (lazy-imported inside `schedule_weekly()` — same pattern as `TrialFunnelAnalytics` at 19:00 IST).

**Consequences:**
✅ No new Docker image or toolchain — WeasyPrint runs in the existing Python delivery service container (add pango/cairo to apt-get, weasyprint to pip).
✅ Jinja2 HTML template at `templates/pdf/` is maintainable without code changes; same authoring pattern as `templates/email/`.
✅ Scheduling reuses the APScheduler pattern already established in P2, P3, FOUNDER, TRIAL phases.
⚠️ WeasyPrint does not support modern CSS (flexbox/grid Level-3, CSS variables via `var()`). Template must use table-based layout and inline styles. Dollar signs in CSS must be escaped as `$$` if using string.Template; use Jinja2's `{{ }}` instead (no `$` collision).
⚠️ pango/cairo must be added to the delivery Docker image (`apt-get install libpango-1.0-0 libcairo2 libgdk-pixbuf2.0-0 libffi-dev`). This is a one-time Docker image change.
⚠️ WeasyPrint PDF generation is synchronous and CPU-bound; if invoked from a FastAPI route handler it must run in `asyncio.run_in_executor` (thread pool). The APScheduler path is fire-and-forget and has no event-loop concern.

**References:** ADR-0023 (PAID_CLEARED_SOURCES gate on all paid deliverables); ADR-0022 (advice-filter on all AI narrative copy in the PDF); ADR-0025 (OSS-first, no Vercel, self-hosted philosophy); B-AI-1, B-CMP-2, B-CMP-3, B-DATA-1, B-SEC-1; `services/reports/generator.py`; `services/reports/delivery.py`; `templates/pdf/weekly_report.html`; `docs/PLAYBOOK.md` FE2.1–FE2.3

**Status:** Accepted

---

## ADR-0027 — BFF-proxied authenticated mutation pattern for subscriber-owned state (FE3 alert management)
**Date:** 2026-06-17
**Deciders:** Founder

**Context:** FE3 (Alert Management UI) is the first frontend surface that lets the **browser mutate persisted subscriber records** — a Tier 1 (paid) subscriber creates / edits / deletes their **own** alert filters (`user_filters`) and views delivery preferences. FE1 (read dashboard) and FE2 (outbound PDF email) were both read-only / outbound; ADR-0025 (the governing frontend-stack ADR — Next.js App Router SSR + Authentik BFF SSO + server-side tier re-derivation + `bffFetch` cookie-forwarding + the `advice_copy_check` copy gate) fits FE3's stack, rendering, SSO, and gating **unchanged**, but its decision item #4 explicitly scoped only **read / stream / session** endpoints — it never authorized browser-originated **writes**. A 4-analyst research pass surfaced the backend reality: the PAID.2 filter API (`services/api/routers/filters.py`) exposes `POST` (create) / `GET` (list) / `DELETE` (soft, owner-scoped) under `require_tier('paid')` — but has **no edit (PUT/PATCH)** endpoint and is **not mounted** in `services/api/app.py` `build_app()`. New browser writes through the BFF are a significant decision with a security/compliance surface (CSRF, owner-scoping, no client-trusted tier on writes) that ADR-0025 does not address — exactly as ADR-0026 added a narrow engine ADR on top of ADR-0025 for FE2. This is a **narrow companion** to ADR-0025, not a supersession.

**Decision:** Subscriber-state mutations flow **exclusively through Next.js server route handlers (the BFF)** that re-derive tier server-side via `getSession()`/`TierGuard` and proxy to FastAPI carrying the server-held session identity (httpOnly `op_session` cookie via `bffFetch` — never a client-held token, B-SEC-1). The **FastAPI** endpoints remain authoritative for:
1. **Tier gating** — `require_tier('paid')` (paid/founder only; trial/anon → 403, never a client-supplied tier).
2. **Owner-scoping (IDOR defense)** — the target `user_id` is taken from the **verified session subject server-side, never from a client-supplied field**; every mutation carries the existing `WHERE id = %s AND user_id = %s` predicate (404 on no rowcount).
3. **Input validation** — instruments re-validated against the paid universe and `signal_types` against the paid `ALLOWED_SIGNAL_TYPES` allowlist (reuse, not duplicate, the PAID.2 validators), so an edit cannot smuggle in a founder-only signal or out-of-universe instrument.

The one missing backend endpoint — **`PUT /api/v1/filters/{id}`** (owner-scoped edit, mirroring the existing create/delete guards) — is added in FE3, and the `filters` router is **mounted** in `build_app()`. Delivery-preference **writes are out of scope** for FE3 (no backing store exists) — preferences are surfaced **read-only**; a future writable-prefs surface follows this same owner-scoped, tier-gated, allowlist-validated pattern. All mutating BFF routes use SameSite cookies; trial/anon never reach a client mutation component (SSR gate short-circuits to the locked teaser **before** any fetch or hydration — B-CMP-3). All static and dynamic copy passes `web/lib/advice_copy_check.ts` (B-AI-1). No new auth, no new data source, no broker work, no append-only-table writes from the UI (B-CMP-2 untouched — `user_filters` is subscriber-owned config, not a compliance table).

**Options considered:**
1. Stretch ADR-0025 to cover mutation implicitly, no new ADR — **rejected**: leaves the write-path security model (CSRF, server-only owner-scoping, no client-trusted tier) undocumented and un-auditable.
2. A narrow mutation-pattern ADR on top of ADR-0025 — **chosen**.
3. Let the browser call FastAPI mutation endpoints directly (skip the BFF for writes) — **rejected**: breaks B-SEC-1 (needs a client-held token) and the single server-side tier-derivation guarantee of ADR-0025.
4. A separate mutation microservice — **rejected**: disproportionate; the endpoints are thin owner-scoped CRUD over the existing `user_filters` table and belong in `services/api` beside the PAID.2 router.

**Consequences:**
✅ FE3 reuses the FE1 BFF wholesale — no new auth, no client secret, OP_API_BASE stays server-only.
✅ The edit endpoint inherits the exact owner-scoping + tier-gate + allowlist-validation already proven on create/delete; IDOR is closed at the backend, not the UI.
✅ No DB migration — `user_filters` (migration 003: `id, user_id, filter_name, instruments[], signal_types[], min_confidence, min_notional, is_index_only, is_active, created_at`) is edited in place (no `updated_at` column ⇒ no DDL).
⚠️ The `filters` router was never mounted in `build_app()` — FE3.1 must wire it in or every filter endpoint 404s with no obvious cause.
⚠️ A legacy `services/api/billing/filter_store.py` (JSONB `config` blob over the pre-003 schema) is a **separate** code path — FE3 must drive only the structured `routers/filters.py`; do not bind both to `user_filters`.
⚠️ Signal-history "search" has no backend params (`/signals/live?limit`, `/signals/eod` only) — FE3 scopes history to client-free controls over the **entitled window**, not a server-side query; a richer history search is a future backend addition.

**References:** ADR-0025 (governing frontend stack — this builds on it, does not supersede); ADR-0024 (build-complete exit gate); ADR-0023 (PAID source allowlist gating what signal-history data reaches paid); ADR-0011 / B-PLAN-1 (frontend-last, gate unlocked 2026-06-16); B-CMP-3, B-AI-1, B-SEC-1, B-CMP-2; `services/api/routers/filters.py`; `services/api/app.py`; `web/lib/api.ts`; `web/lib/session.ts`; `docs/PLAYBOOK.md` FE3.1–FE3.4

**Status:** Accepted

## ADR-0028 — Jugaad broker-token auto-manager: minimum-credential, data-only, tiered

**Context:** OptionPulse reads 7 brokers' tokens from `/run/secrets/<broker>_*`. Only Kite auto-refreshed (and brokenly — from a single-use `request_token` file that dies in minutes); Upstox/Dhan/Fyers had no refresh and silently went stale, killing the failover stack; Angel/Shoonya/Alice self-authenticate in memory on `connect()` and hold no token file. There was no central expiry tracker and the `/jugaad` command promised in CLAUDE.md was never built. A first design ("store every password + TOTP seed, full headless mint for all 7") was put through a 4-reviewer adversarial panel (boundaries, SRE, broker-API reality, security) and **rejected**: it assumed a `/run/secrets` write path that doesn't exist (real Docker secrets mount read-only → `os.replace` EROFS), used `mtime` as expiry truth (silently lied), treated all 7 as file-token brokers (3 aren't), had no lockout protection (one bug → all-broker blackout), and collapsed 2FA→1FA on the founder's real money accounts (TOTP seed beside password).

**Decision:** Build `services/jugaad/` as a standalone daemon + `op jugaad` CLI on the **hardened minimum-credential** posture:
1. **Store the fewest credentials.** Only Angel + Shoonya hold a TOTP seed at rest (physically unavoidable for their login). Kite/Upstox/Dhan/Fyers/Alice run on tokens with no stored password/seed. All credential-bearing logins are **data-only / read-only** so a breach yields market-data access, never trading/withdrawal (B-SEC-1, R1/R2).
2. **Tiered scope.** AUTO-refresh only the safe few — **Upstox** (1-yr read-only extended token: no daily login, no static IP, free, can't trade — the always-on standby), **Angel + Shoonya** (headless TOTP validate-by-login, reusing the adapters' own `_login`). MONITOR + push-to-paste for **Kite/Dhan/Fyers/Alice**; manual paste is the guaranteed floor for every broker.
3. **Expiry from a signed sidecar, never mtime.** Each token write emits an atomic `<token>.meta.json` (issued_at / absolute-wall-clock expires_at / sha256[:12] fingerprint); a fingerprint cross-check flags a hand-pasted token as `UNVERIFIED` rather than trusting a silently-stale mtime.
4. **Two writable surfaces.** Read-only static creds at `/run/secrets`; refreshable session tokens at a writable `/run/tokens` (atomic `os.replace` stays on one filesystem). No DB migration — refresh history goes to an **ops log, never `audit_log`** (B-CMP-2; the append-only compliance ledger stays operational-noise-free).
5. **Reliability.** Per-broker circuit breaker (bounded backoff → open; credential errors never retried; state persisted so a crash-loop can't reset it); per-broker-isolated `refresh_due`; trading-day calendar gate (don't burn logins on holidays; fail loud on a stale calendar); APScheduler with misfire-grace + coalesce + startup reconciliation; orphan-temp sweep; a process-wide redaction filter on every log/ops/CLI/alert sink.
6. **Kite headless is gated OFF (PRB-008).** The unofficial requests+pyotp mint is a *new* ToS risk distinct from PRB-003 (which closed redistribution, not auth automation). A Kite ban cascades to the PAID product (Kite is its sole cleared source), so the mint is disabled by default behind `KITE_HEADLESS_LOGIN_ENABLED`; default path is monitor + push-to-paste.

**Options considered:**
1. Full-auto, store every password + seed, headless all 7 — **rejected** (2FA collapse on money accounts; Kite-ban-kills-PAID; unrecoverable seed leak).
2. `mtime` + per-broker TTL for expiry, no sidecar — **rejected** (mtime lies → silent stale token → dead feed at open while the digest reads green).
3. Log refresh events to `audit_log` — **rejected** (append-only compliance ledger; a leak there is permanent; operational chatter pollutes a regulated table).
4. Fold the refresher into the ingestion service — **rejected** (token refresh must run even when ingestion is down; distinct lifecycle + failure domain).
5. Hardened minimum-credential, data-only, tiered, sidecar-meta, ops-log, Kite-gated — **chosen**.

**Consequences:**
✅ Zero-babysit standby (Upstox extended token) with no daily login, no static IP, no new paid dependency.
✅ Seed-at-rest blast radius shrunk from 4+ brokers to 2 (Angel, Shoonya); data-only logins cap a breach to market data.
✅ No DB migration; `audit_log` untouched; adapters unchanged for this step.
⚠️ **Deploy prerequisite (not yet wired):** docker-compose must add a read-only `/run/secrets` + writable `/run/tokens` mount shared by `jugaad` and the ingestion adapters, and the adapters' default token paths move to `/run/tokens`. Until then the manager runs CLI-only against env-pointed dirs.
⚠️ **Live-reload (follow-up):** a refreshed token file does not reconnect a running WebSocket — adapters need a file-watch / `flow.control.reauth` consumer + post-connect tick-liveness probe, and Kite's embedded 07:00 scheduler should be removed so jugaad is the single writer.
⚠️ Alice stays monitor-only until its adapter SDK is fixed (`alice_blue` → `ant-pya3`).

**References:** PRB-008 (Kite headless ToS); PRB-003 (redistribution — distinct); B-SEC-1, B-CMP-2, B-DATA-1; `services/jugaad/*`; `tests/jugaad/*`; `services/delivery/founder/router.py`; `services/ingestion/market_data/adapters/{kite,angel,shoonya}.py`; `config/nse_holidays.yml`; `API_KEYS_SETUP.local.md` §1.

**Status:** Accepted

---

## ADR-0029 — Founder Cockpit: complete web UI (app shell + charts + founder-ops + admin), extends ADR-0025
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** The founder will use OptionPulse **primarily through the web UI** (the `op term` CLI is the fallback, not the daily driver), with the product opening to the public later. The FE1–FE3 dashboard (ADR-0025) is a security-correct MVP — 7 tier-gated pages (feed/heatmap/indicators/option-chain/filters/history/preferences), SSE live feed, server-side fail-closed tier gating — but it is **not a complete cockpit**: only a 3-link top bar (no app shell / sidebar / overview home / user menu / command palette), **no charting library at all** (indicators are scalars, heatmap + option-chain are HTML tables), **no founder-only operational surfaces** (broker/jugaad token status, ingestion/system health), and **no admin surfaces** (subscriber list, tier control, billing view) needed before going public. This is a P5 (Scale) DX/usability build, not a new launch gate (ADR-0024). It also depends on the P5.1–P5.4 *local run path* (the dashboard must actually run + log in first). No existing ADR governs a charting dependency or founder/admin operational surfaces — ADR-0025 scoped only the read/stream/session dashboard, and ADR-0027 only subscriber-owned filter mutations. This is a **narrow companion** to ADR-0025, not a supersession.

**Decision:** Build a complete **Founder Cockpit** on the established stack (Next.js App Router SSR + Authentik BFF + server-side fail-closed `TierGuard`), in the **Swiss / International light theme with a single red accent** (`#E4002B`) — the saved FE1 UI direction (ADR-0025), extended into a full design-token system. Six sequenced PLAYBOOK steps (P5.5–P5.10):
1. **App shell + overview home (P5.5).** A real shell — left sidebar (market views + a Tier-0 "Founder" group), top bar (symbol switcher, command palette, user menu, tier badge), responsive drawer — plus a `/dashboard` **overview home** unifying a market snapshot, the live-feed widget, and key indicator tiles. Pure navigation/chrome; every route stays **independently** SSR tier-gated (the shell grants no access — B-CMP-3).
2. **Charts + data-viz (P5.6).** Add **Recharts** (MIT, React-native — OSS-first, no managed/paid viz) for time-series (VIX/PCR/GEX trend, max-pain evolution) and upgrade OI-heatmap + option-chain to real visualizations. New tier-gated **read-only** history endpoints over existing ClickHouse derived state (no new data source — B-DATA-1; ADR-0023 allowlist still gates paid).
3. **Founder ops panel (P5.7).** **Tier-0-only** surfaces: 7-broker/jugaad token status (live/expiring, reusing the jugaad status surface — redacted, B-SEC-1) and ingestion/system health (data freshness, queue depth, last-signal age, ClickHouse/Valkey up). New `require_tier('founder')` read endpoints; **read-only** (no broker mint/trading from the UI — PRB-008 mint stays env-gated).
4. **Subscriber/admin (P5.8).** **Founder-only** subscriber list + tier view, manual tier upgrade/downgrade, subscription/billing overview, and an audit-log viewer. **Every tier change writes through `ComplianceStore.audit()` INSERT-only** (B-CMP-2 — never UPDATE/DELETE `audit_log`); tier stays server-authoritative and fail-closed (B-CMP-3); founder-gated server-side, no client-trusted tier on writes.
5. **Settings + account (P5.9).** Profile, API keys (reuse the P3.6 `api_keys` router), **writable** alert/delivery preferences, and data export (CSV/JSON). A writable-prefs store may need a small table — if so it ships as a reversible migration reviewed by `migration-reviewer` (B-OPS-1); `status_attestations`/`audit_log` stay append-only (B-CMP-2).
6. **Validation + exit (P5.10).** e2e + a11y + responsive + the `advice_copy_check` vitest battery on all new copy (B-AI-1 — descriptive-only chrome/labels), docs sync, INV-1..INV-12 green.

**Consequences:**
✅ One complete, polished surface the founder lives in daily; admin surfaces make "open to the public" a config step, not a rebuild.
✅ Reuses the ADR-0025 security model end-to-end — SSR render-boundary gating, BFF (no client secrets, B-SEC-1), server-authoritative `TierGuard` — so new surfaces inherit fail-closed gating.
✅ OSS-first viz (Recharts), self-hosted; no managed hosting/vendor (`feedback_oss_first`).
⚠️ **New admin write surface** (tier control) is the highest-risk addition — every mutation is founder-gated server-side, owner/actor from the verified session, and audited INSERT-only; no client-supplied tier is ever trusted (B-CMP-3, B-CMP-2).
⚠️ Founder-ops surfaces expose operational/broker state — must run through the existing redaction filter (no token/secret in the UI or its JSON — B-SEC-1).
⚠️ Depends on P5.1–P5.4 (run path) landing first; a charting dependency lengthens the frontend CI. Possible small prefs migration (P5.9) → `migration-reviewer` before it lands.

**Alternatives:** (a) Dark "trading terminal" theme — rejected by the founder in favour of the existing Swiss light + red direction (consistency with the public site). (b) Keep the CLI as the primary founder surface — rejected: the founder will work majority through the UI. (c) A heavyweight charting lib (TradingView/Highcharts) — rejected: licensing/weight vs. Recharts (MIT) for the needed time-series/heatmaps. (d) Defer admin to a later phase — folded in now because going-public readiness was an explicit requirement.

**References:** ADR-0025 (frontend stack — this extends it, does not supersede); ADR-0027 (BFF mutation pattern — admin writes follow it); ADR-0024 (build-complete, not launched); ADR-0023 (PAID source allowlist the read endpoints enforce); PRB-009/PRB-010 (run-path prerequisite); B-CMP-2, B-CMP-3, B-SEC-1, B-AI-1, B-DATA-1; `project_fe1_ui_direction` (saved Swiss/light/red direction); `feedback_oss_first`; `docs/PLAYBOOK.md` P5.5–P5.10.

**Status:** Accepted

---

## ADR-0030 — Production-hardening standards (correctness, compliance-path, CI trust)
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** A 2026-06-18 review-board forensic sweep (8 deep agents + direct source verification) found
**confirmed S1 bugs in already-"done" code**, an **unreliable CI signal**, and gaps on the existential
SEBI/advice path and tier routing (see `RISK_REGISTER.md`, PRB-011…PRB-017). The bugs cluster into
recurring *standards violations* — string-interpolated SQL, the advice filter not seeing the exact
shipped string, silent-zero on data-fetch failure, non-idempotent webhooks, and tests/lint that don't
actually run. This ADR fixes the **standards**, not just the instances, so the same class can't recur.
The founder chose *harden first* (remediation before the cockpit) and *targeted docs*.

**Decision:** These are binding engineering standards, enforced by the P5.H* remediation steps and CI:
1. **No string-built queries.** All DB access (Postgres + ClickHouse) is parameterized, or — where the
   driver can't bind an identifier — validated against a server-side allowlist (e.g. the paid universe)
   before use. (Fixes the `readers.py` ClickHouse injection.)
2. **Filter the exact final shipped string (B-AI-1).** The advice filter runs on the byte-for-byte text
   that reaches a user — *after* truncation, *before* HTML render — on **NFKC-normalized, zero-width-
   stripped** input, with a **single source of truth** banned-list shared by backend `_PROHIBITED` and
   the frontend `advice_copy_check` (drift test in CI). The deterministic-template fallback (B-AI-2) stays.
3. **Fail loud, never silent-zero.** A data-fetch failure (NSE/broker/scraper) must be distinguishable
   from a real zero — raise/sentinel, never return `{}`/`0` that poisons downstream signals.
4. **Idempotent + atomic state transitions.** External callbacks (Razorpay webhooks) dedup by event id;
   multi-row state changes (subscription + `users.tier`) run in one transaction; tier is always
   server-authoritative and fail-closed (B-CMP-3); audit writes stay INSERT-only (B-CMP-2).
5. **CI must mean what it says.** Every `tests/*` directory runs (with `pytest-asyncio` where needed),
   every service is ruff-linted, the FastAPI app is started + probed in a smoke test, and a cross-service
   schema-contract check guards the Rust↔Python↔ClickHouse FlowEvent shape. "Green" ⇒ actually covered.
6. **Reversible migrations.** Every DDL ships a rollback and passes `migration-reviewer` (B-OPS-1).

**Consequences:**
✅ The confirmed S1/S2 classes are closed at the standard level; regressions are caught by the drift /
schema-contract / coverage gates rather than in production.
✅ The existential B-AI-1 surface is enforced on the real shipped string across every delivery path.
⚠️ Wider CI (all dirs + lint + smoke + contract) lengthens the serial self-hosted runner — accepted.
⚠️ SUSPECTED findings (tier-routing semantics, Telegram-consumer flow) are **verified first**, not
blindly "fixed" — verification is the first task of their step (board discipline; three earlier agent
over-claims were already downgraded with counter-evidence in `PROBLEM_LOG.md`).

**Alternatives:** (a) Fix instances only — rejected: the class recurs. (b) Build the cockpit first, fix
later — rejected by the founder: ships S1 bugs longer. (c) Full rewrite of all docs — rejected: targeted.

**References:** PRB-011…PRB-016; `RISK_REGISTER.md`; B-AI-1, B-AI-2, B-CMP-2, B-CMP-3, B-SEC-1, B-DATA-1,
B-OPS-1; ADR-0024 (build-complete); `docs/PLAYBOOK.md` P5.H1–P5.H6.

**Status:** Accepted

---

## ADR-0032 — Frontend Excellence stack + standards (TanStack Query, RHF+zod, Storybook, Playwright, axe)
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** The founder will use OptionPulse **primarily through the web UI** and open it to the public
later, so the frontend must reach professional, public-grade quality. The current `web/` is a security-
correct MVP (tier-gating, BFF, static-copy gate **verified solid**) but lacks the foundations a daily-
driver product needs — no design-system primitives, ad-hoc `fetch`+`useState` (no caching/retry/states),
no error boundary / loading / empty states, uncontrolled forms, weak a11y/responsive, UTC (non-IST)
formatting, unit-only tests. The deep audit logged 15 confirmed + 3 suspected frontend issues
(`PROBLEM_LOG.md` PRB-017, BUG-F1…BUG-F18). Design stays the saved **Swiss/International light + red**
direction (ADR-0025, `project_fe1_ui_direction`).

**Decision:** Add an OSS-first Frontend Excellence layer (extends ADR-0025/0029; no supersession),
delivered as PLAYBOOK steps **P5.F1–P5.F8** *before* the cockpit feature pages:
1. **Design system + Storybook** — token system + primitive library with all interaction states.
2. **TanStack Query** (MIT) data layer — caching, dedup, retry/backoff, invalidation, correct optimistic
   updates; **loading (skeleton) / error (retry) / empty (CTA) states on every data surface**; toasts.
3. **Resilience** — root `error.tsx` + per-segment boundaries, `not-found.tsx`, SSE-callback guards, offline.
4. **react-hook-form + zod** (MIT) — controlled inputs, inline a11y errors, destructive-action confirms;
   the zod schema is shared with the BFF.
5. **Accessibility (WCAG 2.1 AA) + responsive** — focus mgmt, keyboard nav, focus-trap, contrast,
   reduced-motion; mobile nav drawer + responsive tables.
6. **Performance + India formatting** — code-split, virtualized long lists, web-vitals/bundle budget in
   CI; **IST timestamps, ₹, lakh/crore, `NaN`→`—`** everywhere.
7. **Testing** — Testing Library + **Playwright** E2E (login→bootstrap→feed→filter CRUD→admin→settings) +
   **axe-core** a11y, wired into `frontend.yml`.
8. **Observability + security** — client error tracking + web-vitals, **CSP/security headers**,
   **CSRF/Origin check on BFF mutations**, explicit `SameSite=Strict`, dependency audit.

**Consequences:**
✅ A consistent, accessible, resilient, fast UI fit for daily founder use and a public launch; the BUG-F*
set is closed at the foundation level and guarded by E2E/a11y/visual CI.
✅ Reuses the ADR-0025 security model (SSR gating, BFF, fail-closed `TierGuard`) end-to-end; OSS-first,
self-hosted (`feedback_oss_first`).
⚠️ New deps + Playwright/Storybook lengthen the frontend CI; cockpit feature pages (P5.5–P5.10) depend on
these foundations landing first.
⚠️ All new copy passes `advice_copy_check` (B-AI-1); no client secrets (B-SEC-1); gating stays server-side
(B-CMP-3).

**Alternatives:** (a) Keep ad-hoc fetch/styles — rejected: inconsistency + missing states are the bugs.
(b) A component-kit (MUI/Chakra/shadcn) — deferred: a thin token-driven primitive set matches the Swiss
minimal direction with less weight; revisit if velocity demands. (c) Dark theme — rejected by founder.

**References:** ADR-0025 (frontend stack), ADR-0029 (cockpit), ADR-0030 (hardening standards); PRB-017;
`RISK_REGISTER.md`; B-AI-1, B-SEC-1, B-CMP-3; `project_fe1_ui_direction`; `feedback_oss_first`;
`docs/PLAYBOOK.md` P5.F1–P5.F8.

**Status:** Accepted

---

## ADR-0033 — Definition of Done includes an end-user Usage Manual (+ reusable `/usage-manual` skill)
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** A built product is not usable until someone knows *how to use it* — the Photoshop problem:
install ≠ knowing the tool, so you reach for tutorials. OptionPulse has setup docs (`TUTORIAL.md`,
`ONBOARDING.md`) and ops docs (`RUNBOOK.md`), but no single **how-to-use** manual spanning all surfaces
(web UI, the `op` CLI, the `op term` founder terminal, the `op jugaad` shortcuts). The founder also wants
this to be a **standard for any future project**, not a one-off — so completing a build with AI always
yields a usage manual.

**Decision:** **A project or phase is not "done" until it ships a `docs/USER_MANUAL.md`** — a professional,
descriptive-only (B-AI-1) end-user manual covering *how to use every surface* with task recipes,
per-tier/role capabilities, and troubleshooting (distinct from setup/ops docs). It is generated and kept
fresh by a **portable, project-agnostic Claude Code skill** (`/usage-manual`,
`.claude/skills/usage-manual/`) that inspects a repo's real entrypoints (CLI scripts, `package.json`
scripts, web routes, background tools) and writes the manual — drop the skill folder into any repo to get
the same capability. For OptionPulse this is the **P5.11 capstone** (runs last, after the cockpit, so the
manual matches the finished product); the `CLAUDE.md` Conventions section records the Definition-of-Done
rule. The manual is registered in the CONTROLLER doc registry (INV-9) and kept doc-sync green.

**Consequences:**
✅ Every completed build (this project and future ones) ships a real "how to use it" manual; new users
(and the founder after a gap) have one authoritative reference per surface.
✅ The `/usage-manual` skill makes the manual cheap to regenerate when the UI/CLI changes, and portable
across projects (the any-project requirement).
✅ Cleanly separated from setup (`TUTORIAL`) and ops (`RUNBOOK`) — no duplication, one-fact-one-home.
⚠️ The manual must be regenerated when surfaces change or it drifts; the DoD rule + the skill mitigate this.
⚠️ Descriptive-only (B-AI-1) and synthetic-credential (B-SEC-1) constraints apply to the manual's prose.

**Alternatives:** (a) Rely on `TUTORIAL.md` alone — rejected: setup ≠ how-to-use; the cockpit needs a
full operating reference. (b) Hand-author each time with no skill — rejected: not reusable, drifts. (c) A
docs-site generator (Docusaurus) — deferred: a single Markdown manual fits the current docs OS and stays
invariant-checked.

**References:** ADR-0029 (cockpit — what the manual documents); ADR-0030/0032 (the hardened/excellent
product being documented); B-AI-1, B-SEC-1; `docs/USER_MANUAL.md`; `.claude/skills/usage-manual/`;
`docs/TUTORIAL.md` (setup), `docs/RUNBOOK.md` (ops); `docs/PLAYBOOK.md` P5.11; `CLAUDE.md` Conventions.

**Status:** Accepted

---

## ADR-0034 — Multi-broker manual-confirm execution hand-off (Tier-0 founder-only; crosses B-SCOPE-1, never B-CMP-1)
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** OptionPulse fires 25 signal types but ends at the alert — the founder then re-types the order by hand into a broker app, a slow, error-prone step on a fast F&O move. He wants the system to *help him act* on his own signals without OptionPulse ever becoming a broker or an adviser. Two hard limits frame this: **B-SCOPE-1** ("no trade execution" — OptionPulse is a data/research product) and **B-CMP-1 / the SEBI line** (deciding or placing an order for someone is brokerage / investment-advisory activity, which we are not registered for). Auto-routing an order, or offering *any* execution path to a subscriber, would cross both. A hand-off that only **pre-fills** a ticket the founder himself confirms inside his own broker app — for his own account, on his own signals — assists action without OptionPulse ever deciding or placing the order.

**Decision:** Build a **Tier-0 founder-only, manual-confirm execution hand-off**, defaulting to paper-trade:
1. **No auto-execution, ever.** OptionPulse never submits an order programmatically. It produces an `OrderIntent` and pre-fills the order ticket of a live broker session; the **founder confirms the order inside the broker app**. The decision and the placement are always a human action in the broker's own surface.
2. **Paper-trade is the default mode.** The default path is a simulator that records hypothetical fills + running P&L (no real order); the live manual-confirm hand-off is an explicit, founder-gated opt-in.
3. **Multi-broker with failover, never Kite-only.** The hand-off targets whichever of the 7 broker sessions (Kite/Upstox/Dhan/Fyers/Angel/Shoonya/Alice Blue) is live, with failover — it is never hardcoded to a single broker.
4. **Tier-0 founder-only; no subscriber path exists.** There is **no execution code path for any paying or trial subscriber** — offering one would be brokerage/adviser activity (B-CMP-1, SEBI). The capability is gated to `FOUNDER_USER_IDS` and refuses non-founder callers, fail-closed.
5. **Descriptive-only carry (B-AI-1).** The `OrderIntent` and hand-off carry no predictive/directive copy — they restate a fired signal's facts, never "buy / target / should".

**Consequences:**
✅ The founder acts on his own signals in one confirm, across whichever broker is up, without re-typing.
✅ Crosses **B-SCOPE-1** ("no trade execution") **deliberately and narrowly** — recorded here as the exception — while **never crossing B-CMP-1**: OptionPulse never decides or places the order, so it remains a data/research product, not a broker or adviser, under SEBI (IA/RA) Regulations.
⚠️ The manual-confirm + paper-default + founder-only + no-subscriber-path invariants are **load-bearing compliance constraints** — any future "one-click" or subscriber execution would re-open B-CMP-1 and requires a new ADR + counsel.
⚠️ Live hand-off depends on a healthy jugaad session (ADR-0028); when no session is live it must fail loud, never silently drop to a single broker.

**Alternatives:** (a) Auto-route orders from signals — **rejected**: crosses B-CMP-1 (OptionPulse would decide/place), brokerage/adviser activity. (b) Offer execution to subscribers — **rejected**: registered-broker/adviser activity under SEBI; no subscriber path will exist. (c) Kite-only hand-off — **rejected**: single-broker fragility; the jugaad thesis is multi-broker failover. (d) Stay alert-only — **rejected** by the founder: the re-typing step is the pain.

**References:** B-SCOPE-1 (no trade execution — crossed narrowly, founder-only), B-CMP-1 (SEBI adviser/broker line — never crossed), B-AI-1, B-CMP-3, B-SEC-1; ADR-0015 (three-tier system — Tier-0 founder), ADR-0028 (jugaad broker sessions the hand-off targets); `services/execution/*`; `docs/PLAYBOOK.md` P5.G1–P5.G2.

**Status:** Accepted

---

## ADR-0035 — Multi-provider AI narrative backend — switchable registry, no single-vendor lock-in
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** The AI narrative path currently runs a single local model (Qwen2.5 via Ollama, ADR-0022) behind the descriptive-only filter (ADR-0002, B-AI-1). The founder wants to switch between a **local** model (offline, free, private) and an **online** provider (latest hosted Claude models, higher quality) without a code change, and — explicitly — distrusts being locked to any single vendor: whatever backend is wired today, the design must accept new providers tomorrow. The non-negotiable is that the existential **B-AI-1** guarantee (descriptive-only, SEBI IA/RA line) cannot weaken regardless of which backend produced the text, and provider API keys must never leak (B-SEC-1).

**Decision:** Introduce a **narrative-backend registry** selected by a single environment variable, with the filter applied uniformly to every backend's output:
1. **`NARRATIVE_BACKEND=stub | ollama | anthropic`**, switchable by **one env var, no code change**: `ollama` = local 2B/3B via Ollama (offline/private), `anthropic` = online via the latest Claude models, `stub` = the deterministic-template fallback (B-AI-2). Local↔online is a config flip.
2. **No single-vendor lock-in.** The registry is the contract; no provider is hardcoded as the sole option. Adding a new provider is implementing the backend interface and registering it — the founder's "distrust single vendors" requirement is structural, not a comment.
3. **B-AI-1 `FILTER.check()` is mandatory on EVERY backend output.** The descriptive-only filter runs on the exact final string from *any* backend (per ADR-0030: normalized, post-truncation, single-source banned list). A backend that fails the filter, errors, or times out **falls back to the `stub` deterministic template** — the safe path is always reachable.
4. **Secret-manager keys only (B-SEC-1).** Online-provider API keys come from the secret manager; they never appear client-side, in logs, or in telemetry.

**Consequences:**
✅ The founder flips local↔online (or to a future provider) with one env var; quality vs. cost/privacy is an operational dial, not a rebuild.
✅ The existential B-AI-1 guarantee is enforced **after** generation on every backend identically, so no provider can route around the SEBI descriptive-only line; stub fallback keeps narratives flowing under failure.
✅ No single-vendor lock-in — registry accepts new providers; OSS-first local path stays the zero-cost default.
⚠️ Each backend must be filter-tested in CI (a new provider is not "wired" until its output passes B-AI-1 + falls back correctly); online use adds a network/latency/cost surface gated behind the env var.
⚠️ Online-provider keys are a new secret to manage (B-SEC-1) and must never reach the browser.

**Alternatives:** (a) Stay Qwen-only (ADR-0022) — **rejected**: no online-quality option, single-vendor on the local side. (b) Hardcode one hosted vendor — **rejected**: founder distrusts single-vendor lock-in; no offline/private path. (c) Per-call provider in the request — **rejected**: an env-selected registry is simpler and keeps the filter contract uniform.

**References:** ADR-0002 (descriptive-only narratives — B-AI-1, unchanged), ADR-0022 (Qwen2.5 + deterministic-template fallback — now one registry entry), ADR-0030 (filter on the exact normalized final string + single-source banned list); B-AI-1, B-AI-2, B-SEC-1; `feedback_oss_first`; `services/enrichment/narrative_backends/*`; `docs/PLAYBOOK.md` P5.G3.

**Status:** Accepted

---

## ADR-0036 — Backend observability stack — structlog + Prometheus + OpenTelemetry, OSS self-hosted
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** The backend spans ingestion → classifier → enrichment → delivery across multiple services, but failures today surface only as missing alerts or stale feeds — there is no structured log stream, no latency/throughput metrics, and no way to trace a single signal across service boundaries (the silent-stale-token and silent-zero classes in PRB-008/PRB-011 were hard to see for exactly this reason). The founder wants production-grade visibility while honoring the standing constraints: **OSS-first / self-hosted** (`feedback_oss_first`, ADR-0004 — no metered/paid vendor) and **no secrets in telemetry** (B-SEC-1).

**Decision:** Add an OSS, self-hosted observability stack:
1. **Structured JSON logging via `structlog`** through a shared logging helper every service uses, so all logs are machine-parseable and correlate by request/trace id.
2. **Prometheus `/metrics` endpoint** exposing counters/histograms for the pipeline — ingest → classify → enrich → deliver latency and throughput.
3. **OpenTelemetry tracing** with a single trace id propagated across the ingestion → classifier → enrichment → delivery span, so one signal's path is followable end-to-end.
4. **Self-hosted OSS backends** — Grafana / Loki / Tempo shipped as a `docker-compose.observability.yml`; no managed/paid telemetry vendor.
5. **No secrets in telemetry (B-SEC-1).** The existing process-wide redaction filter applies to every log/metric/trace sink; tokens, API keys, and PII never enter telemetry.

**Consequences:**
✅ Failures (stale feeds, silent-zero, queue backups) are visible in logs/metrics/traces instead of inferred from missing alerts; per-stage latency is measurable for the < 500ms Tier-0 target.
✅ Fully OSS / self-hosted — no metered vendor, consistent with the zero-cap dev stack (ADR-0004, `feedback_oss_first`).
⚠️ Operating Grafana/Loki/Tempo is more infra for the solo founder; it runs as an **optional** compose stack, not a hard runtime dependency of the pipeline.
⚠️ Instrumentation must route through the redaction filter — a careless log of a token would breach B-SEC-1; CI/review guards this.

**Alternatives:** (a) A hosted APM (Datadog/New Relic/Honeycomb) — **rejected**: metered/paid, against OSS-first. (b) Plain `print`/text logs — **rejected**: not parseable, no correlation, no metrics/traces. (c) Metrics only, no tracing — **rejected**: can't follow one signal across services, the actual debugging need.

**References:** ADR-0004 (self-hosted zero-cap stack), ADR-0030 (CI-must-mean-it / fail-loud — observability makes failures visible); B-SEC-1; `feedback_oss_first`, `feedback_cicd_docker_only`; `services/observability/*`, `deploy/observability/docker-compose.observability.yml`; `docs/PLAYBOOK.md` P5.G4.

**Status:** Accepted

---

## ADR-0037 — Internal-only self-tuning confidence calibration — win-rate calibrates thresholds, never surfaces
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** Signal detection thresholds are hand-tuned constants (e.g. OI_SPIKE fires at 5× the 5-day average) scattered across the classifier; the founder wants them to **self-tune** from backtest performance so noisy detectors tighten and reliable ones stay sensitive. The performance input is a **win-rate** (how often a detector's signal preceded a favorable move in backtest). This is a compliance minefield: a per-signal win-rate or "confidence" number reaching a user reads as a **prediction / accuracy claim**, which crosses **B-AI-1** (descriptive-only) and the **B-CMP-1** SEBI adviser/research-analyst line — we describe what happened, we do not forecast or rate our own forecasts. Separately, ADR-0030/P5.H2 is externalizing the hardcoded multipliers into a shared `thresholds.toml`; calibration must write *there*, not invent a parallel config.

**Decision:** Build an **internal-only, self-tuning calibration layer** with a hard containment boundary:
1. **Win-rate calibrates detection THRESHOLDS only.** Backtest win-rate adjusts the trigger thresholds of detectors (e.g. OI_SPIKE 5× → 6× when noisy) — it does **not** create or adjust any user-facing "confidence score".
2. **The win-rate NEVER leaves the calibration layer.** The number is consumed only inside the calibrator and is **never serialized into any alert, narrative, API response, CLI output, or UI** — not as a field, not in copy, not in a debug dump. This is a hard B-AI-1 + B-CMP-1 boundary, asserted by tests.
3. **Externalize multipliers into the shared `thresholds.toml` (coordinate with P5.H2).** Calibration writes the existing hardcoded confidence/threshold multipliers into the **same** `thresholds.toml` ADR-0030/P5.H2 introduces — one source of truth, no duplicate config.
4. **Append-only calibration history (B-CMP-2).** Calibration runs persist to an append-only `confidence_calibration_history` table; corrections are forward-only inserts, never UPDATE/DELETE.

**Consequences:**
✅ Detectors self-tune from real backtest performance; the founder gets quieter false-positive streams without hand-editing constants.
✅ The existential lines hold: no win-rate / accuracy / "confidence %" number ever reaches a user surface, so OptionPulse stays descriptive-only (B-AI-1) and off the SEBI adviser/research line (B-CMP-1).
✅ One config source — multipliers live in the shared `thresholds.toml` (P5.H2), not Python constants or a parallel file.
⚠️ The "never surfaces" invariant is **load-bearing compliance** — a future feature that exposes per-signal win-rate/confidence re-opens B-AI-1/B-CMP-1 and needs a new ADR + counsel; a CI test asserts the number is unreachable from any user-facing serializer.
⚠️ Calibration must coordinate with P5.H2 so the two don't fork `thresholds.toml`; sequencing puts H2 first.

**Alternatives:** (a) Surface a per-signal confidence/win-rate to users — **rejected**: prediction/accuracy claim, crosses B-AI-1 + the SEBI line. (b) Keep hand-tuned constants — **rejected**: doesn't self-tune; the founder's ask. (c) A separate calibration config file — **rejected**: forks the P5.H2 `thresholds.toml` source of truth.

**References:** B-AI-1 (descriptive-only — win-rate never surfaces), B-CMP-1 (SEBI adviser/RA line), B-CMP-2 (append-only history); ADR-0002 (descriptive-only narratives), ADR-0030 + `docs/PLAYBOOK.md` P5.H2 (shared `thresholds.toml`); `services/signals/calibration/*`; `docs/PLAYBOOK.md` P5.G5.

## ADR-0038 — P5.G god-tier scaffolds upgraded to production grade, executed money-core-first
**Date:** 2026-06-18
**Deciders:** Founder

**Context:** The first P5.G pass (`/flow-forge`, ADR-0034/0035/0036/0037) produced the right *structure* but landed every module as a `NotImplementedError` scaffold (execution, AI router, observability, perf, god-mode) and left the existing backtest engine incomplete (5/25 signals, no cost model, no feedback loop). The founder — sole Tier-0 user of a revenue product — rejected the scaffolds as non-production and asked for real, tested code, sequenced so the parts that prove and compound trading edge come first. A deep audit also confirmed correctness bugs that corrupt the edge numbers (BUG-24 universal ~15% confidence damping, BUG-25 hardcoded PCR band, BUG-28 silent NSE data poisoning, BUG-43 ClickHouse full-scan) and that CI never runs five test directories (BUG-41), so the scaffolds' "acceptance criteria" were unenforced.

**Decision:** Replace the P5.G scaffolds with production implementations, executed **money-core-first** in dependency order, each step implemented → tested → committed:
1. **Prerequisites:** A1 = P5.H5 (CI runs all test dirs + lints all services + asyncio + `build_app()` smoke) so guards enforce; A2 = P5.H2 (versioned `[confidence]` `thresholds.toml` single source + BUG-24/25/23/26/27).
2. **Edge core (B1–B5):** production backtest (`FnoCostModel` with India F&O STT/GST/lot-size, ~11 replayable signals, parameterized queries, reproducibility, walk-forward) → paper-trade (`OrderIntent` + `PaperBook`) → multi-broker manual-confirm hand-off → founder god-mode → internal self-tuning calibration.
3. **Platform (C1–C4):** multi-provider AI swap + filter NFKC fix → observability → caching/perf + BUG-28/BUG-43 → frontend F1–F8.
This **refines** the P5 sub-ordering recorded in ADR-0030 (harden-first); it does not change scope. The hard guardrails are unchanged and reaffirmed: **no "make money"/guaranteed-return copy** (B-CMP-1 + B-AI-1), **no automated order placement** (B-CMP-1 — manual-confirm only), **win-rate never surfaces** (ADR-0037), **god-mode never bypasses `PAID_CLEARED_SOURCES`** and **no ToS-immunity claim** (B-DATA-1), and **no single-vendor lock-in** (execution = all 7 brokers, AI = multi-provider).

**Consequences:**
✅ Each P5.G capability ships as production code with passing cargo/pytest, not a stub — the founder can trust the edge numbers and run the system.
✅ Doing the minimum hardening prerequisites (H5 CI, H2 config + BUG-24/25) first means every later acceptance test actually enforces, and the edge-corrupting damping bug is fixed before any backtest is trusted.
⚠️ The P5.G PLAYBOOK step **bodies** are being rewritten in place from scaffold specs to these production specs; the branch names (`feat/p5-g*`) and ADR-0034/35/36/37 references are retained.
⚠️ This is a sequencing/quality decision, not a new product capability — no boundary is relaxed; the SEBI and ToS lines hold exactly as before.

**Alternatives:** (a) Keep the scaffolds and "fill them later" — **rejected**: the founder needs working, trustworthy code now, and unenforced acceptance criteria hide regressions. (b) Build platform/frontend first — **rejected**: the founder's priority is proving/compounding edge (money-core). (c) Relax compliance to add real-money auto-execution / "make money" framing — **rejected**: hard B-CMP-1/B-AI-1 violations that would end the product, not grow it.

**References:** ADR-0030 (harden-first P5 ordering — refined here), ADR-0034/0035/0036/0037 (the P5.G capabilities, retained), ADR-0024 (build-complete ≠ launched); B-CMP-1, B-AI-1, B-DATA-1, B-CMP-2; `docs/PLAYBOOK.md` P5.H2/P5.H5/P5.G1–G8; approved plan `~/.claude/plans/this-what-you-was-precious-seahorse.md`.

**Status:** Accepted
