# ⚙️ OptionPulse — Development Environment Setup

> 🌸 **One box, one `docker compose up`. Every service self-hosted in Docker, zero metered caps. The only thing you cannot self-host is the OPRA data license.**

---

## 📚 Table of Contents

- [🧰 Prerequisites](#-prerequisites)
- [🗂 Repository Layout](#-repository-layout)
- [🔧 Environment Variables](#-environment-variables)
- [🐳 docker-compose.yml](#-docker-composeyml)
- [🚀 Bringing the Stack Up](#-bringing-the-stack-up)
- [🔌 Service Ports & Access](#-service-ports--access)
- [🧪 Smoke Test](#-smoke-test)
- [🛠 Common Operations](#-common-operations)

---

## 🧰 Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Docker Engine | 24+ | The only hard dependency |
| Docker Compose | v2 | Bundled with modern Docker |
| Make | any | Convenience targets (optional) |
| A dev box | 8+ vCPU, 16GB+ RAM | The whole stack runs on one machine |

> 💡 **Pro Tip**
> Everything below runs locally with **no external accounts** except the data vendor (Databento) — and that's only needed once you're wiring real ingestion. You can build and test the full pipeline against recorded/sample data first.

---

## 🗂 Repository Layout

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
│   │       ├── models.py          # OptionChain, DarkPoolPrint, Form4Filing, EarningsEvent
│   │       ├── config.py          # reads DATA_VENDOR env var
│   │       ├── registry.py        # factory — single swap point
│   │       ├── free_stack.py      # FreeStackProvider (default for dev)
│   │       └── adapters/
│   │           ├── polygon.py          # Polygon.io free + paid
│   │           ├── tradier.py          # Tradier developer sandbox
│   │           ├── alpaca.py           # Alpaca Markets free tier
│   │           ├── sec_edgar.py        # SEC EDGAR (Form 4, earnings)
│   │           ├── alpha_vantage.py    # Alpha Vantage free (earnings calendar)
│   │           ├── replay.py           # Synthetic dark pool print simulation
│   │           ├── databento_adapter.py    # Databento stub (impl: P1/S1.2)
│   │           └── intrinio_adapter.py     # Intrinio stub (impl: P1/S1.2)
│   ├── classifier/       # Rust — hot-path flow classification
│   ├── enrichment/       # Python — IV/earnings/Form4 + AI narrative
│   ├── delivery/         # Python — filter match + multi-channel fan-out
│   └── api/              # Node/Next.js — public API + dashboard
├── db/
│   ├── postgres/init.sql
│   └── clickhouse/init.sql
├── infra/
│   ├── prometheus.yml
│   ├── loki-config.yml
│   └── grafana/
└── docs/                 # these documents
```

---

## 🔧 Environment Variables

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

# --- Market Data (vendor-agnostic abstraction — ADR-0006) ---
# Controls which provider the ingestion service uses. Default: free_stack.
# Values: free_stack | polygon_paid | databento | intrinio
# Production swap: change this + the API key below. Zero code changes.
DATA_VENDOR=free_stack

# Polygon.io (free signup: polygon.io — no credit card)
# Free tier: 5 req/min, 15-min delayed options + greeks. Upgrade path: same key, paid plan.
POLYGON_API_KEY=

# Tradier developer sandbox (free signup: developer.tradier.com)
TRADIER_ACCESS_TOKEN=

# Alpaca Markets (free signup: alpaca.markets — no credit card)
ALPACA_API_KEY=
ALPACA_SECRET_KEY=
ALPACA_BASE_URL=https://data.alpaca.markets

# Alpha Vantage (free signup: alphavantage.co — no credit card; 25 calls/day)
ALPHA_VANTAGE_API_KEY=

# SEC EDGAR — no key needed; set User-Agent per EDGAR fair-use policy
EDGAR_USER_AGENT=OptionPulse dev@optionpulse.io

# Replay (dark pool simulation for free_stack — no real per-print source exists)
REPLAY_INTERVAL_SECONDS=2.0
REPLAY_TICKERS=SPY,QQQ,AAPL,MSFT,NVDA,AMZN,META,GOOGL,TSLA,AMD
# REPLAY_PARQUET_DIR=./data/replay    # point at Databento eval download for higher fidelity

# Paid vendors — fill when DATA_VENDOR switches from free_stack
DATABENTO_API_KEY=          # production Layer 1+2; eval historical data free
INTRINIO_API_KEY=           # alternative paid vendor

# --- AI (dev: can point at local Ollama; prod: Claude API) ---
ANTHROPIC_API_KEY=          # blank in dev if stubbing
AI_MODE=stub                # stub | ollama | claude

# --- Auth (Authentik) ---
AUTHENTIK_SECRET_KEY=change_me_in_prod

# --- General watchlist (used by replay adapter + alert filters) ---
WATCHLIST=SPY,QQQ,AAPL,MSFT,NVDA,AMZN,META,GOOGL,TSLA,AMD
```

> 💡 **Getting started with free data (5 minutes)**
> 1. `polygon.io` → free account → copy API key → `POLYGON_API_KEY=...`
> 2. `developer.tradier.com` → free developer account → copy access token → `TRADIER_ACCESS_TOKEN=...`
> 3. `alphavantage.co/support/#api-key` → free key → `ALPHA_VANTAGE_API_KEY=...`
> 4. Alpaca and EDGAR require no credit card; EDGAR requires no key at all.
> 5. Leave `DATA_VENDOR=free_stack`. Dark pool prints are simulated until a commercial vendor is contracted.
>
> **To switch to production data:** Set `DATA_VENDOR=polygon_paid`, fill `POLYGON_API_KEY` with your paid-plan key, restart the ingestion service. Nothing else changes.

> ⚠️ **Important**
> `.env` is git-ignored. Never commit real secrets. In production these come from a secret manager, not a file.

---

## 🐳 docker-compose.yml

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
    ports: ["5432:5432"]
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
    ports: ["9000:9000", "9001:9001"]   # note: clickhouse also uses 9000 internally; expose minio API on 9002 if conflict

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
    ports: ["3000:3000", "2222:22"]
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

> 🌸 **Friendly Note**
> ClickHouse and MinIO both default to port 9000. The compose above keeps ClickHouse's native port and the MinIO console; if you expose MinIO's S3 API externally, map it to `9002:9000` to avoid the clash. Internal service-to-service traffic uses the Docker network names, so there's no conflict inside the stack.

---

## 🚀 Bringing the Stack Up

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

## 🔌 Service Ports & Access

| Service | URL / Port | Default purpose |
|---|---|---|
| Postgres | `localhost:5432` | Relational state |
| ClickHouse HTTP | `localhost:8123` | Flow event queries |
| Valkey | `localhost:6379` | Cache / dedup |
| Redpanda (Kafka) | `localhost:9092` | Event stream |
| MinIO console | `localhost:9001` | Object storage UI |
| Prometheus | `localhost:9090` | Metrics |
| Grafana | `localhost:3001` | Dashboards |
| Loki | `localhost:3100` | Logs |
| Authentik | `localhost:9100` | Auth / SSO |
| Gitea | `localhost:3000` | Git + CI runner host |

---

## 🧪 Smoke Test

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
```

> ✅ **Completed**
> If all five respond, your full backing stack is live locally with zero external dependencies.

---

## 🛠 Common Operations

```bash
# Tail one service
docker compose logs -f classifier

# Rebuild after code change
docker compose build classifier && docker compose up -d classifier

# Nuke and recreate (DESTROYS local data)
docker compose down -v && docker compose up -d

# Self-hosted CI runner (Gitea Actions) — register once
#   In Gitea UI: Settings -> Actions -> Runners -> get registration token
docker run -d --name op-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -e GITEA_INSTANCE_URL=http://gitea:3000 \
  -e GITEA_RUNNER_REGISTRATION_TOKEN=<token> \
  gitea/act_runner:latest
```

> 💡 **Pro Tip**
> The Gitea Actions runner gives you **unlimited CI minutes** on your own box — no GitHub Actions cap. Pipeline definitions live in `.gitea/workflows/` using the same YAML syntax you already know.

---

*OptionPulse Dev Environment v1.0. One box, no caps.*
