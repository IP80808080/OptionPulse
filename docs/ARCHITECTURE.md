# 🏗 ARCHITECTURE — System Design (What & Why)

> Owns system design. Links ADRs (INV-3).

## Overview
Event-driven pipeline, partitioned by symbol: Ingestion → Classifier → Enrichment → Delivery,
on a durable stream, with ClickHouse (flow) + Postgres (state) + Valkey (hot) + MinIO (cold).

```text
OPRA/TRF → ingestion (py/asyncio) → stream (Redpanda) → classifier (Rust)
  → ClickHouse (flow.events) → enrichment (IV/earnings/Form4/0DTE + AI narrative)
  → delivery (filter match → Discord/Telegram/web/API/SMS)
Postgres holds users/subscriptions/attestations/audit (never on the hot path).
```

## Key decisions
- Licensed OPRA redistribution — see ADR-0001.
- Descriptive-only AI — see ADR-0002.
- Append-only compliance + status gating — see ADR-0003.
- Self-hosted zero-cap stack — see ADR-0004.
- Three-layer data strategy (dark pool + delayed options) — see ADR-0005.
- Vendor-agnostic market data abstraction + free stack — see ADR-0006.
- flow.events ClickHouse schema + Redpanda topic contract — see ADR-0007.

## Stream Topics (Redpanda)

| Topic | Producer | Consumer(s) | Retention | Format |
|---|---|---|---|---|
| `flow.raw` | Ingestion service (Python) | Classifier (Rust) | No limit | JSON `RawEvent` (proto-compatible shape) |
| `flow.events` | Classifier (Rust) | ClickHouse sink, Enrichment | 7 days | JSON `FlowEvent` (proto-compatible shape) |

Schema contract: `proto/flow.proto`. JSON used in lieu of generated protoc code until codegen is wired in (see `services/ingestion/transform.py`). See ADR-0007 for engine/partition/ordering rationale.

## Classifier Service (`services/classifier/`)

Rust binary (`op-classifier`) that consumes `flow.raw`, scores and classifies each event, and publishes to `flow.events`. Pure-Rust Kafka client (`rskafka`) — no C/cmake dependencies.

**Classification logic (sweep/block/single):**
- **BLOCK:** `premium_usd ≥ $500k` (absolute) OR normalizer score ≥ 5× ticker EMA
- **SWEEP:** contracts ≥ 50 AND side_confidence ≥ 0.35 AND normalizer score ≥ 1.5×
- **SINGLE:** everything else

**Side detection:** inferred from mid-market price vs. trade price at bid/ask spread time.

**Per-ticker normalisation:** exponential moving average (α=0.1) of `premium_usd` per ticker. Warm-up requires 5 samples; returns neutral score (1.0) until then. Makes block/sweep thresholds scale with ticker liquidity — a $100k trade is routine on SPY but significant on a small-cap.

**Downstream stubs:** `iv_percentile = 0.0` and `narrative = ""` are placeholders filled by enrichment (S2.1 and S2.2 respectively). `open_close = "unknown"` until open-interest data is available.

## Market Data Abstraction Layer

```text
DATA_VENDOR env var
     │
     ▼
services/ingestion/market_data/registry.py  ← single swap point
     │  get_provider() → MarketDataProvider (protocol)
     │
     ├── free_stack (default)
     │     ├── options:    Polygon.io free (15-min delayed) → Tradier sandbox fallback
     │     ├── equities:   Polygon.io free → Alpaca free fallback
     │     ├── dark_pool:  Replay simulation (is_simulated=True — no free per-print source)
     │     ├── form4:      SEC EDGAR (free, official, production-quality)
     │     ├── earnings:   Alpha Vantage free (1 bulk CSV call/day, cached)
     │     └── iv_pct:     Computed in-process from options chain
     │
     ├── polygon_paid  (DATA_VENDOR=polygon_paid)   ← real-time; dark pool on Adv plan
     ├── databento     (DATA_VENDOR=databento)       ← real-time + TRF dark pool
     └── intrinio      (DATA_VENDOR=intrinio)        ← production alternative
```

**OPRA 15-min delay (Layer 2) — confirmed:** Polygon.io free tier delivers 15-minute delayed
OPRA options data with no per-user display fee. Layer 2 can be sold to paying subscribers
today without the OPRA Vendor Agreement. The Vendor Agreement is only required for real-time
options (Layer 3).

**Swap to production:** set `DATA_VENDOR=polygon_paid` (or `databento`) + the corresponding
API key in the secret manager + restart the ingestion service. Zero application code changes.

**Free stack v2 — enhanced enrichment (14 sources total, ~98% of paid):**

| Source | Data | Free path |
|---|---|---|
| Polygon.io free | Options chains + greeks + equity quotes (15-min delay) | Free signup |
| Tradier sandbox | Options chain fallback + SSE streaming | Free signup |
| Alpaca free | Equity quote fallback + news | Free signup |
| IBKR TWS | Real consolidated tape (real dark pool prints, no venue) | Free IBKR account |
| SEC EDGAR | Form 4 insider trades + 13F holdings + 8-K alerts | No auth ever |
| Alpha Vantage free | Earnings calendar | Free signup |
| CBOE official | Put/call ratios, VIX term structure | No auth, public CSV |
| FINRA | Short interest (bi-monthly) + ATS off-exchange volume (weekly) | No auth, public |
| FRED API | Risk-free rate, 10Y yield, VIX historical | Free signup |
| Quiver Quantitative | Congressional trade disclosures | Free signup, 100/day |
| Alpaca News | Real-time financial headlines | Same key as equity |
| Replay sim | Dark pool fallback when IBKR not connected | Local, no cost |

**Hard gaps (2, both fundamental):**
1. Dark pool venue attribution (MPID) — IBKR gives real prints but not which dark pool
2. Real-time OPRA (Layer 3) — legal gate, OPRA Vendor Agreement required regardless of vendor

See `config/data_vendors.yml` for the full feature matrix and `docs/research/FREE_MARKET_DATA_SOURCES.md`.

## Delivery Service (`services/delivery/`)

Python asyncio service that consumes `EnrichedEvent` JSON from `flow.enriched`,
runs each event through a `FilterEngine`, and fans out matches to configured channels.

**Filter model (`AlertFilter`):**
- `tickers` — allowlist of underlying symbols (empty = all tickers)
- `classifications` — allowlist of `sweep`/`block`/`single` (empty = all)
- `sides` — allowlist of `bid`/`ask`/`mid` (empty = all)
- `min_premium_usd` — minimum notional threshold (default 0)
- `zero_dte_only` — restrict to same-day expiry events

All criteria are AND-ed. A filter with all fields empty is a pass-all.
Multiple filters are evaluated independently; one event can match many filters.

**Channel fan-out (`FanOut`):**
- `DiscordChannel` — webhook embed with classification emoji, premium, narrative
- `TelegramChannel` — MarkdownV2 bot message to a specified chat_id
- Non-blocking: a failing channel send is logged and skipped (mirrors B-AI-2 pattern)

**Filter configuration:**
Filters are loaded from `DELIVERY_FILTERS_JSON` (JSON array of `AlertFilter` dicts) or
the single-filter shorthand env vars (`DISCORD_WEBHOOK_URL`, `TELEGRAM_CHAT_ID`,
`DEFAULT_MIN_PREMIUM_USD`). Full per-user filter persistence lands in S3.2.

**Stream topics (delivery):**

| Topic | Role |
|---|---|
| `flow.enriched` | Source — consumed by delivery, produced by enrichment |

## Components
| Component | Tech | Notes |
|---|---|---|
| Ingestion | Python asyncio | validate + dedup (Valkey) |
| Classifier | Rust | sweep/block (per-ticker normalized)/side (scored)/open-close |
| Enrichment | Python | context + descriptive AI narrative (non-blocking, B-AI-2) |
| Delivery | Python | filter-match + idempotent multi-channel fan-out, <1s p95 |
| State | PostgreSQL | users, billing, append-only compliance tables |
| Flow store | ClickHouse | MergeTree partitioned by month, ordered by (underlying, ts) |

## Auth Service (`services/api/auth/`)

Authentik is the primary identity provider (docker-compose: `authentik` + `authentik-worker`,
port 9100). The auth service implements the OIDC authorization code flow against Authentik and
a Discord OAuth2 identity-linking layer.

**Components:**
- `AuthentikClient` — builds authorization URLs, exchanges codes for tokens, fetches user claims
  via the `/application/o/userinfo/` endpoint, and introspects tokens. All network calls use
  `httpx` with explicit timeouts; introspection returns `False` on any error (fail-closed).
- `DiscordOAuth` — OAuth2 flow for linking a Discord account to an already-authenticated user.
  Discord is not the primary IdP — a valid Authentik session is required before linking.
  Resolves Discord's new unique-username format (`discriminator="0"`) and legacy `user#1234` tags.
- `SessionStore` — Postgres persistence for `users` and `linked_identities` tables.
  `get_user_by_discord_id()` lets the delivery service resolve a Discord snowflake to an internal
  user without a second round-trip.

**Postgres tables (S3.3):**
- `users` — keyed on Authentik subject (`user_id`); stores email + username.
- `linked_identities` — one row per `(user_id, provider)` pair; UNIQUE constraint prevents
  duplicate links; `idx_li_external` on `(provider, external_id)` for inbound Discord lookups.

**State parameter:** both `AuthentikClient.generate_state()` and `DiscordOAuth.generate_state()`
use `secrets.token_urlsafe(32)` — the caller must verify this round-trip to prevent CSRF.

## Dev Stack (docker-compose.yml)
All services self-hosted in Docker — zero metered caps (ADR-0004).

| Service | Image | Purpose |
|---|---|---|
| postgres | postgres:16-alpine | Relational state (users, compliance, billing) |
| clickhouse | clickhouse-server:24-alpine | Flow event time-series store |
| valkey | valkey:8-alpine | Hot cache, dedup windows, rate limits |
| redpanda | redpandadata/redpanda | Kafka-compatible event stream |
| minio | minio/minio | S3-compatible cold storage (raw-feed archive, replay) |
| prometheus | prom/prometheus | Metrics scrape + storage |
| grafana | grafana-oss | Dashboards (flow volume, latency, classifier confidence) |
| loki | grafana/loki | Log aggregation |
| authentik | goauthentik/server | Identity provider / SSO (server + worker) |
| gitea | gitea/gitea | Self-hosted Git + Gitea Actions CI (unlimited minutes) |

Port note: MinIO S3 API exposed on `9002` (not 9000) to avoid collision with ClickHouse native TCP.
