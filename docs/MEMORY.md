# 🧠 MEMORY — Current State + Durable Learnings

> Owns the current-state snapshot and key learnings. Refreshed on every phase action.

**Iteration:** `ITER-001`

## Current State Snapshot
| Field | Value |
|---|---|
| Phase | P0 — Licensing & Validation |
| Current Step | S0.4 — Newsletter Validation Funnel 🔲 Pending |
| Version | 0.1.0 |
| Open S1/S2 | PRB-001 (S1 — OPRA Vendor Agreement not active; blocks P4 Launch) |

## Key Learnings
- **L1:** OPRA data is not the $550/mo retail tier — redistribution needs a Vendor Agreement ($1,500/mo flat + per-user). Retail tiers forbid resale.
- **L2:** Pro vs nonpro per-user fee is a 25× gap — status gating is existential, not cosmetic.
- **L3:** AI advice-line risk lives in the narrative feature itself; enforce descriptive-only at the output layer, not via disclaimer.
- **L4:** "Free for dev" = self-hosted in Docker, zero metered caps — not hosted free tiers.
- **L5:** Dark pool/TRF print redistribution has no confirmed OPRA-equivalent per-user licensing regime — significantly lower friction than real-time options data. This is inferred from absence of primary-source evidence; verify in vendor agreements + legal counsel before launch. (Research: 2026-05-30, 108 agents, 7/25 claims confirmed)
- **L6:** Per-print dark pool data (price, size, time, ticker) requires a commercial vendor — Polygon.io, Intrinio, Databento. FINRA's free Rule 4552 data is aggregate weekly volume per ATS only; it cannot power individual trade alerts.
- **L7:** Three-layer product stack enables a paid launch before the OPRA Vendor Agreement is active: Layer 1 = dark pool prints (commercial vendor), Layer 2 = 15-min delayed OPRA options (no per-user display fee), Layer 3 = real-time OPRA (post-vendor-agreement). Layers 1+2 are the interim launch path.
- **L8:** Core differentiated signal: large off-exchange (dark pool) prints + unusual options activity in the same ticker within the same session = institutional positioning before lit-market price movement. Neither signal alone is as actionable as the two combined.
- **L9:** Free market data achieves ~95% pipeline capability at $0 vendor cost. The only hard gaps: (1) dark pool per-print data — no free source exists, use replay simulation; (2) real-time options — only possible after OPRA Vendor Agreement. All other capabilities (options chains + greeks, IV percentile, Form 4, earnings) are fully satisfied on the free stack.
- **L10:** The market data abstraction single swap point is `DATA_VENDOR=` env var in `services/ingestion/market_data/registry.py`. Changing from `free_stack` to `polygon_paid` or `databento` requires zero application code edits — just the env var + API key + service restart.
- **L11:** Polygon.io free tier includes greeks (IV, delta, gamma, theta) in the options snapshot endpoint — unusual for a free tier. 5 calls/minute rate limit is workable with Valkey caching (14-min TTL per ticker chain) and staggered per-ticker polling. Upgrade to Starter ($29/mo) only when monitoring more than ~2 tickers/minute.
- **L12:** SEC EDGAR for Form 4 enrichment is production-quality on the free tier. Official government API, no auth, 10 req/sec limit, T+2 filing availability. This source does not need to be replaced at any production tier.
- **L13:** MinIO S3 API must be mapped to port 9002 (not 9000) in docker-compose to avoid collision with ClickHouse native TCP. Internal service-to-service traffic uses Docker network names, so only the host-side port mapping is affected.
