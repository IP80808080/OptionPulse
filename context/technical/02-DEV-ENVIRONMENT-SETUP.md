# OptionPulse — Development Environment Setup

> One box, one `docker compose up`. Every service self-hosted in Docker, zero metered caps. No paid vendor required at free tier — a Zerodha account is the only ongoing dependency for real-time data, and even that is optional for local dev (use `DATA_VENDOR=nse_free` for EOD-only mode with no broker account).

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Repository Layout](#repository-layout)
- [Environment Variables](#environment-variables)
- [docker-compose.yml](#docker-composeyml)
- [Bringing the Stack Up](#bringing-the-stack-up)
- [Service Ports and Access](#service-ports-and-access)
- [Smoke Test](#smoke-test)
- [Common Operations](#common-operations)

---

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Docker Engine | 24+ | The only hard dependency |
| Docker Compose | v2 | Bundled with modern Docker |
| Make | any | Convenience targets (optional) |
| A dev box | 8+ vCPU, 16GB+ RAM | The whole stack runs on one machine |

Everything below runs locally with no external accounts. Set `DATA_VENDOR=nse_free` to use NSE Bhavcopy (public domain EOD data) with zero broker dependencies. Switch to `DATA_VENDOR=kite` for real-time Kite WebSocket data once you have a Zerodha account.

---

## Repository Layout

```text
optionpulse/
├── docker-compose.yml
├── .env.example
├── Makefile
├── config/
│   └── data_vendors.yml           # vendor selection + feature matrix (read by market_data/config.py)
├── services/
│   ├── ingestion/
│   │   └── market_data/           # vendor-agnostic abstraction layer (ADR-0006)
│   │       ├── __init__.py        # re-exports MarketDataProvider + get_provider()
│   │       ├── base.py            # MarketDataProvider protocol (depend on this, not adapters)
│   │       ├── models.py          # OptionChain, OISnapshot, BulkDealPrint, BlockDealPrint, FIIDIIFlow
│   │       ├── config.py          # reads DATA_VENDOR env var
│   │       ├── registry.py        # factory — single swap point for all broker adapters
│   │       ├── nse_free.py        # NseFreeProvider (default for dev — Bhavcopy + NSE JSON)
│   │       └── adapters/
│   │           ├── kite.py             # Zerodha Kite Connect (primary real-time)
│   │           ├── upstox.py           # Upstox API (failover #1)
│   │           ├── dhan.py             # Dhan API (failover #2)
│   │           ├── fyers.py            # Fyers API (failover #3)
│   │           ├── angel.py            # Angel One SmartAPI (failover #4)
│   │           ├── shoonya.py          # Shoonya/Finvasia API (failover #5; MCX commodity F&O)
│   │           ├── alice_blue.py       # Alice Blue ANT API (failover #6)
│   │           ├── nse_scraper.py      # NSE hidden JSON APIs (option chain, bulk/block deals)
│   │           └── bse_scraper.py      # BSE hidden APIs (indices, bulk deals, announcements)
│   ├── classifier/       # Python asyncio — OI/flow classification (25 signal types)
│   ├── enrichment/       # Python — India VIX, FII/DII, SEBI-framed AI narrative
│   ├── delivery/         # Python — tier-gated filter match + multi-channel fan-out
│   ├── billing/          # Python — Razorpay webhook handler, subscriber status
│   └── advice-filter/    # Python — deterministic SEBI-compliance text gate (B-AI-1)
├── db/
│   ├── postgres/init.sql
│   └── clickhouse/init.sql
├── infra/
│   ├── prometheus.yml
│   ├── loki-config.yml
│   └── grafana/
└── docs/                 # governed docs (FLOW, PLAYBOOK, BOUNDARIES, etc.)
```

---

## Environment Variables

`.env.example` (copy to `.env`):

```bash
# --- Postgres ---
POSTGRES_USER=optionpulse
POSTGRES_PASSWORD=change_me_in_prod
POSTGRES_DB=optionpulse

# --- ClickHouse ---
CLICKHOUSE_USER=optionpulse
CLICKHOUSE_PASSWORD=change_me_in_prod
CLICKHOUSE_DB=flow

# --- Valkey (Redis-compatible) ---
VALKEY_PASSWORD=change_me_in_prod

# --- MinIO (S3-compatible) ---
MINIO_ROOT_USER=optionpulse
MINIO_ROOT_PASSWORD=change_me_in_prod

# --- Market Data Vendor ---
# kite        = Zerodha Kite Connect WebSocket + REST (real-time; requires Zerodha account)
# nse_free    = NSE Bhavcopy + NSE hidden JSON APIs (EOD only; no broker account needed)
DATA_VENDOR=nse_free

# --- MCX Commodity F&O ---
# MCX data is sourced via Shoonya adapter (SHOONYA_* credentials above).
# Instruments: Crude Oil, Gold, Silver, Natural Gas.
# Set MCX_ENABLED=true to activate MCX commodity signal classifiers (Tier 0 / Founder only).
# MCX trading hours: 09:00–23:30 IST (after NSE closes — separate market session).
MCX_ENABLED=false

# --- Broker APIs (fill the ones you have; others left blank) ---

# Zerodha Kite Connect (primary real-time feed)
# Free with Zerodha demat account. WebSocket: 3 connections, 3000 instruments/connection.
# Daily session refresh required — cron at 07:00 IST handles this.
KITE_API_KEY=
KITE_API_SECRET=

# Upstox API (failover #1)
UPSTOX_API_KEY=

# Dhan API (failover #2)
DHAN_CLIENT_ID=
DHAN_TOKEN=

# Fyers API (failover #3)
FYERS_CLIENT_ID=
FYERS_SECRET=

# Angel One SmartAPI (failover #4)
ANGEL_API_KEY=
ANGEL_CLIENT_ID=
ANGEL_TOTP_SECRET=

# Shoonya / Finvasia API (failover #5)
# Zero-brokerage broker. Also used as primary MCX commodity F&O feed.
# pip install shoonya-api
# Session token is long-lived (no daily re-login required for paper trading mode).
SHOONYA_USER_ID=
SHOONYA_PASSWORD=
SHOONYA_VENDOR_CODE=
SHOONYA_API_SECRET=
SHOONYA_IMEI=

# Alice Blue ANT API (failover #6)
# pip install alice-blue
ALICE_BLUE_USER_ID=
ALICE_BLUE_API_KEY=

# --- Jugaad Intelligence Sources ---

# Telegram MTProto (for public channel monitoring + sentiment)
# Get from my.telegram.org
TELEGRAM_API_ID=
TELEGRAM_API_HASH=

# YouTube transcript intelligence (comma-separated channel IDs)
# e.g. Rachana Ranade, CA Manish, Neeraj Marathe etc.
YOUTUBE_CHANNEL_IDS=

# --- Personal Alerts (Founder tier) ---

# WhatsApp via Twilio (founder real-time alerts)
WHATSAPP_ACCOUNT_SID=
WHATSAPP_AUTH_TOKEN=

# Pushover (founder mobile push notifications)
PUSHOVER_USER_KEY=
PUSHOVER_APP_TOKEN=

# --- Billing ---

# Razorpay (INR subscriptions — ₹499/mo PAID tier)
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=

# --- Founder Config ---

# Comma-separated email list of founder accounts (all 25 signals, real-time, free forever)
FOUNDER_USER_IDS=

# --- AI Narrative ---
# ollama  = local Ollama instance (default for dev — no API cost)
# claude  = Anthropic Claude API (production enrichment)
# stub    = fixed template, no LLM (fastest for tests)
AI_MODE=ollama
OLLAMA_MODEL=qwen2.5:14b
ANTHROPIC_API_KEY=          # blank in dev when AI_MODE=ollama or stub

# --- Auth (Authentik) ---
AUTHENTIK_SECRET_KEY=change_me_in_prod

# --- Listmonk (email delivery) ---
LISTMONK_DB_PASSWORD=change_me_in_prod
```

**Getting started (zero broker account needed):**
1. Copy `.env.example` to `.env`.
2. Leave `DATA_VENDOR=nse_free`. NSE Bhavcopy is public domain — no signup, no API key.
3. `docker compose up -d` — stack comes up fully.
4. EOD signals work immediately. Switch to `DATA_VENDOR=kite` + fill `KITE_API_KEY` / `KITE_API_SECRET` for real-time.

**To enable real-time (Kite Connect):**
1. Create a Zerodha demat account (free).
2. Register an app at `kite.trade/developers` — get `KITE_API_KEY` + `KITE_API_SECRET`.
3. Set `DATA_VENDOR=kite` and fill both Kite env vars. Restart the ingestion service.
4. Daily session cron (07:00 IST) handles token refresh automatically.

`.env` is git-ignored. Never commit real secrets. In production these come from a secret manager, not a file (B-SEC-1).

---

## docker-compose.yml

```yaml
name: optionpulse

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./db/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    ports: ["5433:5432"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 10s
      timeout: 5s
      retries: 5

  clickhouse:
    image: clickhouse/clickhouse-server:24-alpine
    environment:
      CLICKHOUSE_USER: ${CLICKHOUSE_USER}
      CLICKHOUSE_PASSWORD: ${CLICKHOUSE_PASSWORD}
      CLICKHOUSE_DB: ${CLICKHOUSE_DB}
    volumes:
      - chdata:/var/lib/clickhouse
      - ./db/clickhouse/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    ports: ["8123:8123", "9000:9000"]
    ulimits:
      nofile: { soft: 262144, hard: 262144 }

  valkey:
    image: valkey/valkey:8-alpine
    command: valkey-server --requirepass ${VALKEY_PASSWORD}
    volumes:
      - valkeydata:/data
    ports: ["6379:6379"]

  redpanda:
    image: redpandadata/redpanda:latest
    command:
      - redpanda start
      - --smp 1
      - --overprovisioned
      - --node-id 0
      - --kafka-addr PLAINTEXT://0.0.0.0:9092
      - --advertise-kafka-addr PLAINTEXT://redpanda:9092
    ports: ["9092:9092"]
    volumes:
      - rpdata:/var/lib/redpanda/data

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
    volumes:
      - miniodata:/data
    ports: ["9002:9000", "9001:9001"]
    # MinIO S3 API on 9002 to avoid clash with ClickHouse native port 9000.
    # Internal service-to-service traffic uses Docker network names — no clash inside the stack.

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./infra/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports: ["9090:9090"]

  grafana:
    image: grafana/grafana-oss:latest
    volumes:
      - grafanadata:/var/lib/grafana
      - ./infra/grafana:/etc/grafana/provisioning:ro
    ports: ["3001:3000"]
    depends_on: [prometheus]

  loki:
    image: grafana/loki:latest
    command: -config.file=/etc/loki/local-config.yaml
    volumes:
      - ./infra/loki-config.yml:/etc/loki/local-config.yaml:ro
    ports: ["3100:3100"]

  authentik:
    image: ghcr.io/goauthentik/server:latest
    command: server
    environment:
      AUTHENTIK_SECRET_KEY: ${AUTHENTIK_SECRET_KEY}
      AUTHENTIK_POSTGRESQL__HOST: postgres
      AUTHENTIK_POSTGRESQL__USER: ${POSTGRES_USER}
      AUTHENTIK_POSTGRESQL__PASSWORD: ${POSTGRES_PASSWORD}
      AUTHENTIK_POSTGRESQL__NAME: ${POSTGRES_DB}
      AUTHENTIK_REDIS__HOST: valkey
    ports: ["9100:9000"]
    depends_on: [postgres, valkey]

  gitea:
    image: gitea/gitea:latest
    environment:
      GITEA__database__DB_TYPE: postgres
      GITEA__database__HOST: postgres:5432
      GITEA__database__NAME: ${POSTGRES_DB}
      GITEA__database__USER: ${POSTGRES_USER}
      GITEA__database__PASSWD: ${POSTGRES_PASSWORD}
    volumes:
      - giteadata:/data
    ports: ["3002:3000", "2222:22"]
    depends_on: [postgres]

  listmonk:
    image: listmonk/listmonk:latest
    environment:
      LISTMONK_db__host: postgres
      LISTMONK_db__port: 5432
      LISTMONK_db__user: ${POSTGRES_USER}
      LISTMONK_db__password: ${LISTMONK_DB_PASSWORD}
      LISTMONK_db__database: listmonk
    ports: ["9200:9000"]
    depends_on: [postgres]

volumes:
  pgdata: {}
  chdata: {}
  valkeydata: {}
  rpdata: {}
  miniodata: {}
  grafanadata: {}
  giteadata: {}
```

---

## Bringing the Stack Up

```bash
git clone <your-gitea-or-local-repo> optionpulse
cd optionpulse
cp .env.example .env          # then edit secrets
docker compose pull
docker compose up -d
docker compose ps             # all services should be healthy
```

A `Makefile` for convenience:

```makefile
up:        ; docker compose up -d
down:      ; docker compose down
logs:      ; docker compose logs -f
ps:        ; docker compose ps
reset:     ; docker compose down -v && docker compose up -d
```

---

## Service Ports and Access

| Service | URL / Port | Default purpose |
|---|---|---|
| Postgres | `localhost:5433` | Relational state |
| ClickHouse HTTP | `localhost:8123` | Flow event queries |
| Valkey | `localhost:6379` | Cache / dedup / priority queue |
| Redpanda (Kafka) | `localhost:9092` | Event stream |
| MinIO S3 API | `localhost:9002` | Object storage (Bhavcopy archive) |
| MinIO console | `localhost:9001` | Object storage UI |
| Prometheus | `localhost:9090` | Metrics |
| Grafana | `localhost:3001` | Dashboards |
| Loki | `localhost:3100` | Logs |
| Authentik | `localhost:9100` | Auth / SSO |
| Gitea | `localhost:3002` | Git + CI runner host |
| Listmonk | `localhost:9200` | Email delivery (all tiers) |

---

## Smoke Test

```bash
# Postgres
docker compose exec postgres psql -U optionpulse -d optionpulse -c '\dt'

# ClickHouse
curl 'http://localhost:8123/?query=SHOW%20TABLES%20FROM%20flow'

# Valkey
docker compose exec valkey valkey-cli -a "$VALKEY_PASSWORD" PING   # -> PONG

# Redpanda topic create + list
docker compose exec redpanda rpk topic create flow.events
docker compose exec redpanda rpk topic list

# MinIO bucket (via mc, or the console at :9001)
docker compose exec minio mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
docker compose exec minio mc ls local/

# NSE Bhavcopy download (no API key needed)
# Should download today's Bhavcopy CSV from NSE archives
curl -s "https://nsearchives.nseindia.com/content/historical/EQUITIES/$(date +%Y)/$(date +%b | tr '[:lower:]' '[:upper:]')/cm$(date +%d%b%Y | tr '[:lower:]' '[:upper:]')bhav.csv.zip" -o /tmp/test_bhavcopy.zip && echo "Bhavcopy OK" || echo "Bhavcopy unavailable (non-market day or holiday)"
```

If all core services respond (Postgres, ClickHouse, Valkey, Redpanda, MinIO), your full backing stack is live locally with zero external dependencies.

---

## Common Operations

```bash
# Tail one service
docker compose logs -f ingestion

# Rebuild after code change
docker compose build ingestion && docker compose up -d ingestion

# Restart a single service without touching others
docker compose up -d --no-deps ingestion

# Nuke and recreate (DESTROYS local data)
docker compose down -v && docker compose up -d

# Self-hosted CI runner (Gitea Actions) — register once
#   In Gitea UI: Settings -> Actions -> Runners -> get registration token
docker run -d --name op-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -e GITEA_INSTANCE_URL=http://gitea:3000 \
  -e GITEA_RUNNER_REGISTRATION_TOKEN=<token> \
  gitea/act_runner:latest

# Check Kite session status (must be valid before market open 09:15 IST)
docker compose exec ingestion python -c "from market_data.adapters.kite import KiteAdapter; KiteAdapter().check_session()"

# Manual Bhavcopy replay for a missed date (idempotent)
docker compose exec ingestion python -m market_data.replay_bhavcopy --date 2026-06-04
```

The Gitea Actions runner gives you unlimited CI minutes on your own box — no GitHub Actions cap. Pipeline definitions live in `.gitea/workflows/` using the same YAML syntax.

---

*OptionPulse Dev Environment v2.0. India F&O stack. One box, no caps.*
