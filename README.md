# OptionPulse

> Licensed options-flow & dark-pool intelligence. Real-time classified flow, 0DTE-first, Discord-native, descriptive-only AI context.

**Version:** `0.1.0` · **Phase:** P0 — Licensing & Validation · **Iteration:** `ITER-001`

We don't trade. Revenue is subscription.

---

## What it is

OptionPulse ingests US options data (OPRA, via a licensed vendor) and dark-pool prints, classifies order flow, enriches it with context and a descriptive-only AI narrative, and delivers alerts across Discord, Telegram, web, API, and SMS.

Target market: active retail traders who want institutional-grade options flow without the noise. Competing with Unusual Whales and FlowAlgo — faster, 0DTE-first, Discord-native.

---

## Key features

- **Real-time classified flow** — sweep/block detection, side scoring, open/close inference
- **Dark-pool prints** — TRF ingestion, dedup, classified alongside lit flow
- **0DTE analytics** — purpose-built for same-day expiry events
- **Descriptive AI narratives** — what happened, never what to do (enforced by filter)
- **Multi-channel delivery** — Discord, Telegram, web dashboard, REST API, SMS
- **Subscriber gating** — pro/nonpro classification at signup, enforced at access layer
- **Replay & backtest** — historical flow replay from ClickHouse cold store

---

## Architecture

Event-driven pipeline, partitioned by symbol:

```
OPRA / TRF
    └─► Ingestion (Python asyncio)
            └─► Stream (Redpanda)
                    └─► Classifier (Rust)
                            └─► ClickHouse  flow.events
                                    └─► Enrichment (Python)
                                            IV / earnings / Form4 / 0DTE context
                                            Descriptive AI narrative (non-blocking)
                                                    └─► Delivery (Python)
                                                            filter match → Discord / Telegram / web / API / SMS
```

**State stores:**

| Store | Role |
|---|---|
| PostgreSQL | Users, subscriptions, billing, append-only compliance tables |
| ClickHouse | Flow events — MergeTree, partitioned by month, ordered by (underlying, ts) |
| Valkey | Hot dedup cache, session state |
| MinIO | Cold object store (replay, audit archives) |

---

## Tech stack

| Layer | Technology |
|---|---|
| Ingestion | Python 3.12, asyncio |
| Classifier | Rust |
| Enrichment | Python 3.12 |
| Delivery | Python 3.12 |
| Stream | Redpanda |
| Flow store | ClickHouse |
| State | PostgreSQL 16 |
| Cache | Valkey |
| Object store | MinIO |
| Containers | Docker / Docker Compose |
| Infrastructure | Self-hosted (zero-cap) |

---

## Roadmap

| Phase | Theme | Exit gate |
|---|---|---|
| **P0** ← now | Licensing & Validation | OPRA application initiated + 1k newsletter signups |
| P1 | Ingestion & Classifier | Sub-second classified flow, zero drops |
| P2 | Enrichment & AI | Narratives 100% pass advice-filter |
| P3 | Delivery & Billing | Discord + Stripe + subscriber gating in staging |
| P4 | Launch | License ACTIVE; first paying subscribers |
| P5 | Scale | Break-even crossed; stable under 0DTE spikes |

Critical path: **OPRA Vendor Agreement** (3–6 month lead time — start on day 0).

---

## Getting started

### Prerequisites

- Docker and Docker Compose
- `.env` file (copy from `.env.example`)

### Dev setup

```bash
cp .env.example .env
docker compose up -d
```

All services spin up locally. No external dependencies required in dev.

### Running specific services

```bash
docker compose up -d ingestion classifier     # data pipeline only
docker compose up -d postgres clickhouse      # state stores only
docker compose logs -f enrichment             # tail a service
```

---

## CI/CD

This project uses **Docker-based CI/CD** (not GitHub Actions). The pipeline builds, tests, and deploys via Docker images and Docker Compose. Each environment (dev, staging, prod) runs the same images — no environment drift.

Build and test locally before pushing:

```bash
docker compose -f docker-compose.test.yml run --rm test
```

---

## Compliance & guardrails

These are hard limits enforced in code and audited monthly:

1. **Descriptive, never directive (B-AI-1)** — AI narratives describe what happened; never predict or advise. A deterministic filter enforces this on every generated narrative.
2. **No real-time OPRA data before license is ACTIVE (B-CMP-1)** — legal requirement, not optional.
3. **Append-only compliance tables (B-CMP-2)** — `status_attestations` and `audit_log` are never updated or deleted. Correct forward only.
4. **Subscriber-status gating (B-CMP-3)** — every user is classified (nonpro / pro) at signup; data access is gated at the API layer.
5. **No standing credentials (B-SEC-1)** — secrets come from a secret manager; never hardcoded.

Run `/compliance` in the agent shell to audit the current posture.

---

## Documentation

All operational docs live in [`docs/`](./docs/):

| Doc | Purpose |
|---|---|
| [`docs/FLOW.md`](./docs/FLOW.md) | **Start here** — drives all lifecycle actions |
| [`docs/BOUNDARIES.md`](./docs/BOUNDARIES.md) | Enforceable hard limits |
| [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) | System design |
| [`docs/ROADMAP.md`](./docs/ROADMAP.md) | Phases and milestones |
| [`docs/PLAYBOOK.md`](./docs/PLAYBOOK.md) | Step-by-step execution guide |
| [`docs/DECISIONS.md`](./docs/DECISIONS.md) | Architecture Decision Records |
| [`docs/RUNBOOK.md`](./docs/RUNBOOK.md) | Ops runbook |
| [`docs/CHANGELOG.md`](./docs/CHANGELOG.md) | Release history |
| [`CLAUDE.md`](./CLAUDE.md) | Agent operating manual |

---

## Economics (at a glance)

- OPRA data cost: ~$1,700–2,000/mo flat + per-user fees
- Pro/nonpro OPRA per-user fee gap: 25×
- Break-even target: ~150–200 subscribers
- Churn target: < 8%

---

## Author

**Kamlesh** · [teamone@infotech.works](mailto:teamone@infotech.works)

---

*OptionPulse is a data product. We do not provide financial advice, trade on behalf of users, or manage portfolios.*
