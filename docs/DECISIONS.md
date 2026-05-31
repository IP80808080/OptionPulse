# 🧱 DECISIONS — Architecture Decision Records

> Owns ADRs. Immutable once Accepted — supersede, never edit (enforced by guard-edit).

## ADR Index
| ID | Title | Status |
|---|---|---|
| ADR-0001 | Licensed OPRA redistribution model | ✅ Accepted |
| ADR-0002 | Descriptive-only AI narratives | ✅ Accepted |
| ADR-0003 | Append-only compliance tables + status gating | ✅ Accepted |
| ADR-0004 | Self-hosted, zero-cap dev stack | ✅ Accepted |
| ADR-0005 | Three-Layer Data Strategy — Dark Pool + Delayed Options as Interim Launch Path | ✅ Accepted |
| ADR-0006 | Vendor-agnostic market data abstraction + free stack composition | ✅ Accepted |
| ADR-0007 | flow.events ClickHouse schema + Redpanda topic contract | ✅ Accepted |

---

## ADR-0001 — Licensed OPRA redistribution model
**Context:** Showing US options data to paying users is redistribution; retail data tiers forbid it.
**Decision:** Obtain a direct OPRA Vendor Agreement (flat $1,500/mo + per-user fees) before launch; treat it as the critical path.
**Consequences:** ✅ Legal redistribution; ⚠️ ~$1,700–2,000/mo cost floor + 3–6mo lead time; loss-making below ~150–200 subs.
**Alternatives:** Retail tier (illegal for resale); derived-only product (different thesis).
**Status:** ✅ Accepted

## ADR-0002 — Descriptive-only AI narratives
**Context:** The narrative feature is the differentiator and the biggest regulatory risk.
**Decision:** Narratives are descriptive only; enforced by system prompt + deterministic filter + CI battery (B-AI-1).
**Consequences:** ✅ Stays on the research side of the advice line; ⚠️ some safe phrasings over-blocked (acceptable).
**Alternatives:** Disclaimer-only (insufficient); no narrative (loses differentiator).
**Status:** ✅ Accepted

## ADR-0003 — Append-only compliance tables + status gating
**Context:** 25× pro/nonpro fee gap; OPRA reconciliation must be defensible.
**Decision:** `status_attestations` + `audit_log` are append-only (B-CMP-2); status gating at the data-access layer (B-CMP-3).
**Consequences:** ✅ Tamper-evident, defensible reconciliation; ⚠️ corrections are forward-only.
**Alternatives:** Mutable records (not defensible).
**Status:** ✅ Accepted

## ADR-0004 — Self-hosted, zero-cap dev stack
**Context:** Hosted free tiers meter build minutes/MAUs/rows.
**Decision:** Dev stack is self-hosted in Docker (Gitea Actions, Authentik, MinIO, Postgres, ClickHouse, Valkey, Redpanda) — zero metered caps. Only OPRA data cannot be self-hosted away.
**Consequences:** ✅ Predictable, uncapped; ⚠️ you operate the infra.
**Alternatives:** GitHub Actions/Vercel/Clerk free tiers (capped).
**Status:** ✅ Accepted

## ADR-0005 — Three-Layer Data Strategy — Dark Pool + Delayed Options as Interim Launch Path
**Date:** 2026-05-30
**Deciders:** Founder
**Context:** Adversarial research (2026-05-30, 108 agents, 25 sources, 67 claims) confirmed: (1) FINRA Rule 4552 free data is aggregate weekly only — useless for per-print alerts; (2) Per-print dark pool data requires a commercial vendor; (3) No confirmed OPRA-equivalent mandatory per-user licensing regime exists for TRF/dark pool print redistribution; (4) OPRA delayed data (15+ min) carries no per-user display fees; (5) The OPRA Vendor Agreement (PRB-001) takes 3–6 months and blocks real-time options delivery. The combination of dark pool prints + 15-min delayed OPRA options creates a viable paid product before the OPRA Vendor Agreement is active.
**Decision:** Adopt a three-layer product stack: Layer 1 — Dark Pool Prints: Source from Polygon.io / Intrinio / Databento. No confirmed OPRA-equivalent per-user license wall. Acquisition: weeks (vendor contract). Institutional block trade signals. Layer 2 — Delayed OPRA Options (15+ min): No per-user display fees confirmed. Acquisition: immediate. Options positioning context. Layer 3 — Real-Time OPRA Options: Requires OPRA Vendor Agreement (PRB-001, 3–6 months) OR a third-party vendor with verified redistribution rights. Full real-time institutional options flow. Layers 1+2 = interim paid product. Layer 3 = upgrade when OPRA license is active.
**Consequences:** ✅ Enables paying subscribers before OPRA Vendor Agreement is active; ✅ Differentiated signal: dark pool + options correlation = institutional positioning before price moves; ✅ Faster initial revenue path. ⚠️ Dark pool redistribution terms must be verified in vendor agreements before launch — absence of a confirmed licensing regime is not confirmed permission. ⚠️ OPRA Vendor Agreement (PRB-001) remains on the critical path for Layer 3. ⚠️ Empirical signal validation (dark pool + options correlation lead times) is still an open question requiring backtesting. Neutral: The OPRA Vendor Agreement process (S0.1) continues in parallel with dark pool vendor evaluation (S0.0); they are independent tracks.
**References:** docs/research/DARK_POOL_TRF_RESEARCH.md | PRB-001 (PROBLEM_LOG.md)
**Status:** ✅ Accepted

## ADR-0006 — Vendor-agnostic market data abstraction + free stack composition
**Date:** 2026-05-30
**Deciders:** Founder
**Context:** The ingestion service requires US options + dark pool data. Three hard constraints: (1) During development and pre-revenue staging, vendor cost must be $0. (2) Switching to a licensed commercial feed for production must require zero application code changes — only a config change. (3) The free stack must cover enough capability that upgrading is a choice driven by hard constraints (real-time latency, real dark pool prints), never by capability gaps.

Research (2026-05-30, `docs/research/FREE_MARKET_DATA_SOURCES.md`) surveyed 10 candidate sources and identified the strongest free combination:
- **Options chains:** Polygon.io free tier (15-min delayed, includes greeks, free signup, 5 calls/min)
- **Equity quotes:** Polygon.io free (primary) → Alpaca free (fallback)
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
**Status:** ✅ Accepted

## ADR-0007 — flow.events ClickHouse schema + Redpanda topic contract
**Date:** 2026-05-31
**Deciders:** Founder
**Context:** P1/S1.1 requires a canonical event schema shared by three pipeline components: ingestion (produces raw events to a stream), classifier (Rust, consumes raw → emits classified events), and the ClickHouse sink (persists classified events). Schema must be agreed before any component is implemented; mismatches discovered later are expensive.
**Decision:**
- **ClickHouse table `flow.events`** — `MergeTree` engine (single-node; `ReplicatedMergeTree` deferred to P5/K3s), partitioned by `toYYYYMM(ts)` (monthly keeps part counts low for multi-year retention), ordered by `(underlying, ts)` (primary query pattern: per-ticker time-bounded scans). `LowCardinality(String)` on `underlying` (thousands of tickers compress well). TTL 3 years. Companion `flow.daily_summary` materialized view (`SummingMergeTree`, `TO` target table) for fast per-ticker daily aggregates. `narrative` stored as empty `String` until the enrichment stage fills it.
- **Redpanda topics:** `flow.raw` (ingestion → classifier; raw OPRA/TRF events; no consumer-group retention limit); `flow.events` (classifier → ClickHouse sink + enrichment; classified `FlowEvent` proto batches; 7-day retention).
- **Schema contract is `proto/flow.proto`.** Protobuf selected over JSON: enforced schema evolution, backwards compatibility via field numbers, compact binary on the stream, and native Rust codegen for the classifier.
**Consequences:** ✅ Single source of truth for the event contract across all pipeline stages; ✅ `ORDER BY (underlying, ts)` aligns with dominant access pattern; ✅ Proto field numbers enable forwards/backwards-compatible evolution; ⚠️ Schema changes require proto version increment and coordinated deploy of classifier + sink; ⚠️ `right` is a ClickHouse reserved word — must be backtick-quoted in DDL and queries.
**Alternatives considered:** JSON on stream (no schema enforcement, expensive at volume); Avro + schema registry (additional infra not yet justified); `ReplicatedMergeTree` now (premature — single-node until P5).
**Status:** ✅ Accepted
