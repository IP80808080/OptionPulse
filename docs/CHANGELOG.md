# 📋 CHANGELOG

> Owns the project **version** (SemVer). All notable changes, per version.

## [Unreleased]

### Infrastructure
- `docker-compose.yml`: full self-hosted dev stack — Postgres 16, ClickHouse 24, Valkey 8, Redpanda, MinIO, Prometheus, Grafana, Loki, Authentik (server + worker), Gitea. Zero metered caps. MinIO S3 API on port 9002 (avoids ClickHouse native TCP collision).
- `.gitea/workflows/ci.yml`: multi-job CI pipeline — docs invariants (INV-1..12), docker compose validation, ingestion lint (ruff), classifier lint (cargo clippy stub), advice-filter adversarial battery stub.

### Architecture
- Added vendor-agnostic market data abstraction layer (ADR-0006): `MarketDataProvider` protocol in `services/ingestion/market_data/`. Application code depends only on the protocol; vendor is selected by `DATA_VENDOR=` env var with zero code changes required to swap.
- Implemented `free_stack` provider: stacked free sources (Polygon.io free → Tradier sandbox → Alpaca free; SEC EDGAR for Form 4; Alpha Vantage free for earnings calendar; in-process IV percentile computation; replay simulation for dark pool prints).
- Added `polygon_paid`, `databento`, and `intrinio` provider stubs (production targets; full implementation in P1/S1.2).
- Added `config/data_vendors.yml`: vendor configuration file with capability matrix for all four vendors.

### Strategy
- Adopted three-layer data strategy (ADR-0005) based on adversarially-verified dark pool/TRF research (2026-05-30, 108 agents): Layer 1 = dark pool prints via commercial vendor, Layer 2 = 15-min delayed OPRA options (no per-user fee), Layer 3 = real-time OPRA (post-vendor-agreement). Layers 1+2 are the interim paid product launch path.
- Added PLAYBOOK step S0.0: evaluate dark pool data vendors (Polygon.io, Intrinio, Databento) for redistribution rights — prerequisite for Layer 1 build.
- Research finding: TRF/dark pool print redistribution has no confirmed OPRA-equivalent per-user licensing regime, enabling significantly faster path to paying subscribers.

### Documentation
- Added `docs/research/FREE_MARKET_DATA_SOURCES.md`: survey of 10 free US market data sources with capability gap analysis, forced-upgrade assessment, and vendor selection justification.
- Added `docs/research/DARK_POOL_TRF_RESEARCH.md`: comprehensive adversarially-verified research report on dark pool/TRF data (108 agents, 25 sources, 67 claims, 7 confirmed, 18 killed).
- Updated `docs/ARCHITECTURE.md`: market data abstraction layer section + swap point documentation.
- Updated `docs/MEMORY.md`: added learnings L5–L12.
- Updated `docs/PLAYBOOK.md`: added S0.5 (market data abstraction + free stack).
- Added ADR-0005, ADR-0006 to `docs/DECISIONS.md`.
- Updated `docs/ROADMAP.md`: interim launch path and Layer 3 activation milestone.
- Updated `.env.example`: DATA_VENDOR + all free vendor keys documented.

### ✨ Added
- Documentation operating system (.claude orchestration: FLOW, CONTROLLER, BOUNDARIES, PLAYBOOK).
- Compliance guard hooks + compliance-auditor agent.

## [0.1.0] — 2026-05-30
### ✨ Added
- Initial project charter, roadmap, and governance docs.
