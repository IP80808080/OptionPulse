# 📖 GLOSSARY — Ubiquitous Language

> Owns domain terms. Every **BOLD-CAPS** domain term used anywhere must be defined here (INV-8).

| Term | Definition |
|---|---|
| **OPRA** | Options Price Reporting Authority — the exclusive SIP consolidating US options data. Redistribution requires a Vendor Agreement. |
| **SIP** | Securities Information Processor — consolidates exchange data into one feed. |
| **TRF** | Trade Reporting Facility (FINRA) — source of off-exchange / dark-pool prints. |
| **0DTE** | Zero Days To Expiry — options expiring the same trading day. |
| **NBBO** | National Best Bid and Offer. |
| **ADR** | Architecture Decision Record (lives in DECISIONS.md). |
| **PRB** | Problem record (lives in PROBLEM_LOG.md). |
| **ITER** | Iteration id (owned by CONTROLLER.md). |
| **SWEEP** | An order filled across multiple exchanges near-simultaneously. |
| **BLOCK** | A large single-fill trade, flagged relative to the ticker's own volume/OI. |
| **FLOW** | The orchestrator doc — the one file you talk to (when/sequence). |
| **CONTROLLER** | The doc that keeps all docs consistent (one fact, one home). |
| **BOUNDARIES** | The enforceable constitution — hard/soft limits FLOW checks. |
| **PLAYBOOK** | The step catalog + current-step pointer that drives `/flow next`. |
| **ACTIVE** | Status of the OPRA Vendor Agreement once approved; gates real-time data (B-CMP-1). |
| **Redpanda** | Kafka-compatible event stream broker; used for the flow.events pipeline. |
| **Valkey** | Redis-compatible in-memory store (open-source Redis fork); used for hot cache and dedup. |
| **Authentik** | Self-hosted identity provider / SSO; governs service-to-service and user auth. |
| **Databento** | Licensed market-data vendor providing the OPRA feed. |
| **ClickHouse** | Column-oriented OLAP database; stores flow.events (MergeTree, partitioned by month). |
| **MinIO** | S3-compatible self-hosted object storage; cold archive for replay and backfill. |
| **Gitea** | Self-hosted Git service + CI (Actions runner); zero metered CI minutes. |
| **MarketDataProvider** | The vendor-agnostic abstract base class in `services/ingestion/market_data/base.py`. All application code depends on this protocol; no code depends on a concrete adapter. |
| **free_stack** | The default `DATA_VENDOR` configuration: stacked free-tier sources (Polygon.io free, Tradier sandbox, SEC EDGAR, Alpha Vantage free, replay simulation). ~95% pipeline capability at $0 vendor cost. |
| **DATA_VENDOR** | Environment variable controlling which `MarketDataProvider` implementation is active. Valid values: `free_stack`, `polygon_paid`, `databento`, `intrinio`. The single swap point — changing this + the API key is all production cutover requires. |
| **Replay adapter** | Synthetic dark pool print generator used in `free_stack` development. Emits statistically realistic prints (log-normal size distribution, bimodal intraday timing) tagged `is_simulated=True`. Not a substitute for real per-print data in production. |
| **is_simulated** | Boolean flag on `DarkPoolPrint`. Always `True` in `free_stack`; must be `False` in production. A `True` flag in production indicates `DATA_VENDOR` is misconfigured. |
| **Polygon.io** | Primary free-tier data source: 15-min delayed US options chains (includes greeks) + equity quotes. Free signup, 5 calls/min limit on free tier. Also the primary paid-tier upgrade path (Starter $29/mo, Advanced $199+/mo). |
| **IV percentile** | Implied volatility percentile (0–100) for a given underlying. In `free_stack`, derived in-process by ranking the ATM IV against all IVs across the current options chain. Accuracy: ±2–5 percentile points vs a dedicated rolling-baseline feed. |
