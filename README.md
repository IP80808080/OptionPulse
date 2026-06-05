# OptionPulse

> Indian F&O intelligence. Real-time classified flow, weekly-expiry-first, email-native, descriptive-only AI context.

**Version:** `0.2.0` · **Phase:** P0 — Foundation & Jugaad Stack · **Iteration:** `ITER-002`

We don't trade. Revenue is subscription.

---

## What it is

OptionPulse ingests NSE/BSE options and futures data (Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, and stock F&O), classifies order flow across 25 signal types, enriches it with Indian market context (FII/DII flows, India VIX, GEX, Max Pain, insider activity), and delivers alerts via WhatsApp, email, and Telegram. The pipeline is weekly-expiry-first — Bank Nifty and Nifty expire every Thursday, making them the Indian equivalent of 0DTE. Bulk and block deals (publicly disclosed on NSE/BSE) replace the dark-pool prints used in US-market products.

Competing with Sensibull (₹499/mo), Opstra (₹999/mo), and Quantsapp (₹999/mo) — OptionPulse is faster, signal-richer, email-native, and free-first. The jugaad data stack runs on seven broker APIs simultaneously (Zerodha Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) plus NSE hidden JSON APIs and BSE hidden APIs, giving redundancy and depth that no single-vendor product can match. No paid data license required. A Zerodha account is the only ongoing external dependency.

---

## Three tiers

| Tier | Who | Signals | Delivery | Delay | Price |
|---|---|---|---|---|---|
| **FOUNDER** | You (Kamlesh) | All 25 signals, real-time | WhatsApp + Telegram bot + email | None | Free (forever) |
| **PUBLIC PAID** | Paying subscribers | 15 curated signals | Email (Listmonk) + Telegram channel | 15-min | ₹499–999/mo |
| **FREE TRIAL** | New signups | EOD signals only | Email digest | EOD | Free, 7 days only |

After 7 days, TRIAL converts or hits a hard paywall. No open free tier.

---

## Key features

- **25 signal types** — OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT
- **Jugaad data stack** — seven broker APIs simultaneously (Zerodha Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue), NSE hidden JSON APIs, BSE hidden APIs, MCX commodity F&O (Gold, Silver, Crude, Natural Gas), YouTube transcript intel, Telegram public channel monitoring, Reddit/Twitter sentiment, alternative data (POSOCO, IMD, NPCI, MarineTraffic)
- **GEX + Max Pain live** — computed intraday from live option chain, not just at close
- **Bulk & block deal monitoring** — NSE/BSE public disclosures, real-time parsed and classified
- **FII/DII flow tracking** — daily and intraday net positions, capitulation/accumulation signals
- **Insider trading alerts** — SEBI/BSE insider and promoter trade disclosures
- **AI narrative (SEBI-safe)** — descriptive-only context on every alert, enforced by a deterministic filter (B-AI-1); never advice, never prediction
- **Email-native delivery** — Listmonk self-hosted, full HTML alerts, no dependency on Discord/Slack
- **Personal WhatsApp alerts** — founder tier gets every signal to WhatsApp in real time
- **Weekly-expiry-first design** — Bank Nifty/Nifty Thursday expiry is the primary lens, not monthly
- **Self-hosted, zero vendor lock-in** — every component runs in Docker on your own infra

---

## Architecture

Event-driven pipeline, partitioned by underlying symbol:

```
Kite WebSocket + NSE Bhavcopy + NSE hidden APIs + YouTube/Telegram/Reddit Intel
    |
    └─► Multi-Provider Registry (7 broker APIs + jugaad fallback stack)
            |
            └─► Redpanda (flow.raw)
                    |
                    └─► Rust Classifier (25 signal types)
                            |
                            └─► ClickHouse (flow.events)
                                    |
                                    └─► Enrichment (Indian context + GEX + Max Pain + AI narrative)
                                            |
                                            └─► Delivery Router
                                                    |
                                                    ├─► FOUNDER: WhatsApp + Telegram bot + Desktop CLI
                                                    ├─► PAID: Email (Listmonk) + Telegram channel
                                                    └─► TRIAL: Email digest only (7 days, hard paywall)
```

**State stores:**

| Store | Role |
|---|---|
| PostgreSQL | Users, subscriptions, billing, tier status, append-only compliance tables |
| ClickHouse | Flow events — MergeTree, partitioned by month, ordered by (underlying, ts) |
| Valkey | Hot dedup cache, session state, rate-limit counters |
| MinIO | Cold object store (replay archives, audit exports) |

---

## Tech stack

| Layer | Technology | Notes |
|---|---|---|
| Ingestion | Python 3.12, asyncio | Multi-broker abstraction; Kite WebSocket primary |
| Classifier | Rust | 25 signal types; sub-second latency |
| Enrichment | Python 3.12 | GEX, Max Pain, FII/DII, VIX context, AI narrative |
| Delivery | Python 3.12 | Listmonk (email), Telegram Bot API, WhatsApp |
| Stream | Redpanda | Kafka-compatible; self-hosted |
| Flow store | ClickHouse | Time-series events, cold replay |
| State | PostgreSQL 16 | Users, billing, compliance audit tables |
| Cache | Valkey | Redis-compatible; self-hosted |
| Object store | MinIO | S3-compatible; self-hosted |
| Billing | Razorpay | Indian payment gateway; ₹ subscriptions |
| Auth | Authentik | SSO, Discord OAuth linking |
| Containers | Docker / Docker Compose | No Kubernetes until forced |
| Infrastructure | Self-hosted | Zero vendor lock-in; zero-cap infra |

---

## Roadmap

### Part 1 — Backend (current focus)

| Phase | Theme | Exit gate |
|---|---|---|
| **P0** ← now | Foundation & Jugaad Stack | All 7 broker APIs + NSE/BSE hidden APIs live; personal founder WhatsApp alerts working |
| P1 | Ingestion & Classifier | All 25 signal types firing on real NSE/BSE data; sub-second classified flow |
| P2 | Enrichment & AI | Full Indian context (GEX, Max Pain, FII/DII, VIX, Insider); SEBI-safe AI narratives 100% pass advice-filter |
| P3 | Delivery & Billing | 3-tier routing operational; Razorpay billing + subscriber gating in staging |
| FOUNDER | Personal Terminal | CLI dashboard live; backtest engine running on ClickHouse cold store |
| PAID | Public Paid Launch | First paying subscribers at ₹499–999/mo; Razorpay live |
| TRIAL | Free Trial Launch | 7-day trial funnel + hard paywall + conversion tracking |

### Part 2 — Frontend (starts only after backend complete, B-PLAN-1)

| Phase | Theme | Exit gate |
|---|---|---|
| FE1 | Web Dashboard | Live F&O visualization: option chain heatmap, GEX surface, OI charts |
| FE2 | PDF Reports | Automated daily/weekly signal reports, branded, emailed automatically |
| FE3 | Alert UI | Subscriber filter/preference management; custom signal subscriptions |

---

## Getting started

### Prerequisites

- Docker and Docker Compose
- `.env` file (copy from `.env.example`)
- Zerodha Kite Connect account (free — primary live feed)

### Dev setup

```bash
cp .env.example .env
# Fill in your broker API credentials
docker compose up -d
```

All services spin up locally. No paid external dependencies required in dev. NSE Bhavcopy (EOD) works without any API key.

### Key environment variables

```bash
# Primary broker (required for live feed)
KITE_API_KEY=
KITE_API_SECRET=
KITE_ACCESS_TOKEN=

# Fallback brokers (optional but recommended for redundancy)
UPSTOX_API_KEY=
UPSTOX_API_SECRET=
DHAN_CLIENT_ID=
DHAN_TOKEN=
FYERS_APP_ID=
FYERS_SECRET=
ANGEL_CLIENT_ID=
ANGEL_API_KEY=
SHOONYA_USER_ID=
SHOONYA_API_KEY=
ALICEBLUE_USER_ID=
ALICEBLUE_API_KEY=

# Delivery
LISTMONK_URL=
LISTMONK_USERNAME=
LISTMONK_PASSWORD=
TELEGRAM_BOT_TOKEN=
TELEGRAM_FOUNDER_CHAT_ID=
WHATSAPP_API_KEY=

# Billing
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=

# Infrastructure
DATABASE_URL=postgresql://...
CLICKHOUSE_URL=http://...
REDIS_URL=redis://...
```

### Running specific services

```bash
docker compose up -d ingestion classifier       # data pipeline only
docker compose up -d postgres clickhouse        # state stores only
docker compose logs -f enrichment               # tail a service
docker compose -f docker-compose.test.yml run --rm test  # run test suite
```

---

## CI/CD

This project uses **Docker-based CI/CD on Gitea Actions** — not GitHub Actions, not `.github/workflows/`. The pipeline builds, tests, and deploys via Docker images and Docker Compose. Each environment (dev, staging, prod) runs the same images — no environment drift.

Build and test locally before pushing:

```bash
docker compose -f docker-compose.test.yml run --rm test
```

---

## Compliance & guardrails

Hard limits enforced in code and audited monthly via `/compliance`:

1. **Descriptive, never directive (B-AI-1)** — AI narratives describe what happened; never predict, never advise. No "bullish/bearish/smart money/target/should." A deterministic filter enforces this on every generated narrative. Required by SEBI (Investment Advisers) Regulations 2013 — legal, not optional.
2. **No SEBI IA/RA registration crossing (B-CMP-1)** — OptionPulse is a data and research product. We do not cross into investment advice or research analyst territory. All content is classified as market data intelligence.
3. **Verify broker API ToS before commercial redistribution (B-DATA-1)** — Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, and Alice Blue each have per-subscriber constraints on live data redistribution. NSE Bhavcopy is public domain. PRB-002 and PRB-003 track ToS confirmation status — do not redistribute live data commercially until confirmed.
4. **Append-only compliance tables (B-CMP-2)** — `status_attestations` and `audit_log` are never UPDATE/DELETE/TRUNCATE'd. Correct forward only.
5. **Tier gating mandatory (B-CMP-3)** — every user is classified (FOUNDER/PAID/TRIAL) at signup; real-time data and custom filters are gated at the access layer. TRIAL gets EOD only. PAID gets 15-min delay. FOUNDER gets real-time.
6. **No standing credentials (B-SEC-1)** — secrets come from a secret manager; never hardcoded, never echoed in logs.
7. **Backend complete before any frontend (B-PLAN-1)** — Part 2 (FE1/FE2/FE3) starts only after the PAID phase backend exit gate is passed. No frontend scaffolding before that gate.

---

## Documentation

All operational docs live in [`docs/`](./docs/):

| Doc | Purpose |
|---|---|
| [`docs/FLOW.md`](./docs/FLOW.md) | **Start here** — drives all lifecycle actions |
| [`docs/BOUNDARIES.md`](./docs/BOUNDARIES.md) | Enforceable hard limits (B-* rules) |
| [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) | System design and component diagram |
| [`docs/ROADMAP.md`](./docs/ROADMAP.md) | Phases, milestones, exit gates |
| [`docs/PLAYBOOK.md`](./docs/PLAYBOOK.md) | Step-by-step execution guide |
| [`docs/DECISIONS.md`](./docs/DECISIONS.md) | Architecture Decision Records (ADRs) |
| [`docs/JUGAAD.md`](./docs/JUGAAD.md) | Jugaad data stack — all non-obvious data sources |
| [`docs/FOUNDER_TIER.md`](./docs/FOUNDER_TIER.md) | Founder tier spec — WhatsApp, CLI, all 25 signals |
| [`docs/RUNBOOK.md`](./docs/RUNBOOK.md) | Ops runbook — incident response, recovery |
| [`docs/CHANGELOG.md`](./docs/CHANGELOG.md) | Release history |
| [`docs/PROBLEM_LOG.md`](./docs/PROBLEM_LOG.md) | Open bugs and blockers |
| [`CLAUDE.md`](./CLAUDE.md) | Agent operating manual |

---

## Economics

- **Data cost:** ₹0 — NSE Bhavcopy is public domain; all seven broker APIs have free tiers sufficient for this use case
- **Infra cost:** ₹5,000–15,000/month (self-hosted VPS or bare metal)
- **Billing:** Razorpay, ₹499–999/mo per subscriber
- **Break-even:** ~100–130 paid subscribers at ₹499/month
- **Gross margin at scale:** ~97% (data cost stays near zero)
- **TAM:** 50 lakh active F&O traders on NSE (SEBI data, FY2024)
- **Incumbents:** Sensibull (₹499/mo), Opstra (₹999/mo), Quantsapp (₹999/mo) — all single-exchange, none email-native, none jugaad-stack

---

## Author

**Kamlesh** · [teamone@infotech.works](mailto:teamone@infotech.works)

---

*OptionPulse is a data product. We do not provide financial advice, trade on behalf of users, or manage portfolios. SEBI (Investment Advisers) Regulations 2013 and SEBI (Research Analysts) Regulations 2014 apply — we are neither. All signals are descriptive market data.*
