# 🧠 MEMORY — Current State + Durable Learnings

> Owns the current-state snapshot and key learnings. Refreshed on every phase action.

**Iteration:** `ITER-001`

## Current State Snapshot
| Field | Value |
|---|---|
| Phase | IL — Interim Launch (Layers 1+2) |
| Current Step | IL-1 — Implement IBKR dark pool adapter 🔲 Pending |
| Version | 0.1.0 |
| Open S1/S2 | PRB-001 (S1 — OPRA Vendor Agreement not active; blocks P4 Launch only — does NOT block IL) |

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
- **L14:** OPRA 15-min delayed data confirmed: NO per-user display fee, NO Vendor Agreement required. Layer 2 (delayed options + dark pool prints) is a saleable product today. Only Layer 3 (real-time OPRA) requires the Vendor Agreement (PRB-001).
- **L15:** IBKR TWS API (ib_insync, open source) gives real consolidated tape data free for any account holder. Off-exchange trades (dark pool TRF prints) appear on the tape as exchange="D" (FINRA). This provides real print data (price/size/ts) at $0 ongoing cost — the only gap vs paid is venue attribution (MPID). Needs ib_insync pip install + TWS/IB Gateway running locally.
- **L16:** Free stack v2 sources (no cost, no redistribution agreements): CBOE official (put/call ratios, VIX term structure), FINRA (short interest bi-monthly, ATS volume weekly), FRED API (macro: risk-free rate, yields, VIX history), Congressional trades via Quiver free (100 calls/day), Alpaca News API (same Alpaca key), EDGAR extended (13F institutional, 8-K RSS). Enhanced stack reaches ~98% of paid capability.
- **L17:** OSS-first principle: default all AI to Ollama (self-hosted Llama3/Mistral/Qwen) at zero API cost. Claude API is an optional upgrade, not the default. AI_MODE=ollama in .env.example.
- **L18:** Newsletter validation funnel (S0.4) uses Listmonk (self-hosted, MIT license) for subscriber management and campaign delivery. Listmonk runs alongside Gitea in the Docker stack, backed by the same Postgres instance using a `listmonk` database. No SaaS email vendor required at validation stage.
- **L19:** Flow-of-the-day scoring: the best signal combination for a daily digest is notional × vol/OI ratio boost × IV percentile boost × earnings-proximity boost. Minimum thresholds (100 contracts, $50K notional, $0.10 premium, ≥1 DTE) filter noise. The formatter generates deterministic descriptive templates — no LLM until P2/S2.2.
- **L21:** IL phase (Interim Launch) exists between P3 and P4. It uses IBKR TWS ($0) for real dark pool prints + Polygon 15-min delayed OPRA options (Layer 2). No OPRA Vendor Agreement needed. B-CMP-1 does not block IL. The combined dark pool × delayed options correlation signal is the differentiated free-tier product.
- **L22:** IBKRAdapter.dark_pool_stream() in `services/ingestion/market_data/adapters/ibkr.py` is a documented stub raising NotImplementedError — implement in IL-1. Steps: `ib = IB(); connectAsync(); reqMktData(contract, 'AllLast'); filter tick.exchange in ('D','N'); yield DarkPoolPrint(is_simulated=False)`.
- **L23:** Strategic direction (2026-06-04): free tier (Layers 1+2) is the PRIMARY product. OPRA real-time (Layer 3) is deferred until free tier is strong. PRB-001 does not block free-tier work.
- **L20:** Gitea CI container checkout fix (macOS Docker Desktop): when Gitea's ROOT_URL domain (`localhost`) differs from the act-runner's GITEA_INSTANCE_URL hostname (`gitea`), CI containers fail with `remote: domain not found: gitea`. Fix: set both `GITEA__server__ROOT_URL` and `GITEA_INSTANCE_URL` in `docker-compose.yml` to `http://host.docker.internal:3002`. Docker Desktop injects `host.docker.internal` into every container, routing it to the Mac host gateway and through the port-3002 mapping to Gitea.
