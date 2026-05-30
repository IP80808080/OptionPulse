# 🗄 OptionPulse — Data Model

> 🌸 **Two stores, clear split: ClickHouse for high-volume time-series flow events, PostgreSQL for relational state (users, subscriptions, compliance). Valkey for ephemeral hot state.**

---

## 📚 Table of Contents

- [🧭 Store Responsibilities](#-store-responsibilities)
- [🐘 PostgreSQL Schema](#-postgresql-schema)
- [📊 ClickHouse Schema](#-clickhouse-schema)
- [⚡ Valkey Keyspaces](#-valkey-keyspaces)
- [🪣 Object Storage Layout](#-object-storage-layout)
- [🔗 Data Flow](#-data-flow)

---

## 🧭 Store Responsibilities

| Store | Holds | Why |
|---|---|---|
| **PostgreSQL** | Users, subscriptions, status attestations, API keys, billing, audit log | Relational integrity for compliance-critical state |
| **ClickHouse** | Classified flow events, aggregates, replay data | High-ingest time-series at scale |
| **Valkey** | Dedup windows, rate-limit counters, hot cache | Low-latency ephemeral state |
| **MinIO (S3)** | Raw feed archives, backtest datasets | Cheap durable cold storage |

> 💡 **Pro Tip**
> Keep compliance state (status attestations, audit log) in Postgres where you get transactional guarantees. Never put it in ClickHouse — you need integrity, not analytics, for that data.

---

## 🐘 PostgreSQL Schema

```sql
-- Users
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           CITEXT UNIQUE NOT NULL,
    discord_id      TEXT UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','active','suspended','cancelled'))
);

-- Subscriber status attestation (COMPLIANCE-CRITICAL, immutable)
CREATE TABLE status_attestations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    subscriber_type TEXT NOT NULL
                    CHECK (subscriber_type IN ('nonprofessional','professional')),
    questionnaire   JSONB NOT NULL,          -- exact questions + answers as shown
    attested_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_until     TIMESTAMPTZ NOT NULL
);
CREATE INDEX ON status_attestations (user_id, attested_at DESC);
-- Attestations are append-only; never UPDATE or DELETE. Latest valid row wins.

-- Subscriptions
CREATE TABLE subscriptions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    tier            TEXT NOT NULL
                    CHECK (tier IN ('trial','starter','pro','whale')),
    stripe_sub_id   TEXT UNIQUE,
    status          TEXT NOT NULL
                    CHECK (status IN ('trialing','active','past_due','canceled')),
    current_period_end TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON subscriptions (user_id, status);

-- API keys (Whale tier)
CREATE TABLE api_keys (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    key_hash        TEXT NOT NULL,           -- store hash, never the raw key
    prefix          TEXT NOT NULL,           -- e.g. op_live_xxxx for display
    scopes          TEXT[] NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at      TIMESTAMPTZ
);
CREATE INDEX ON api_keys (key_hash) WHERE revoked_at IS NULL;

-- User alert filters
CREATE TABLE alert_filters (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    name            TEXT NOT NULL,
    tickers         TEXT[],
    min_premium     NUMERIC,
    flow_type       TEXT CHECK (flow_type IN ('sweep','block','all')),
    zero_dte_only   BOOLEAN NOT NULL DEFAULT false,
    channels        TEXT[] NOT NULL,         -- discord, telegram, sms, web
    enabled         BOOLEAN NOT NULL DEFAULT true
);

-- Immutable audit log (COMPLIANCE-CRITICAL)
CREATE TABLE audit_log (
    id              BIGGENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ts              TIMESTAMPTZ NOT NULL DEFAULT now(),
    user_id         UUID,
    action          TEXT NOT NULL,           -- status_change, data_access, admin_action
    detail          JSONB NOT NULL
);
CREATE INDEX ON audit_log (user_id, ts DESC);
```

> ❌ **Critical**
> `status_attestations` and `audit_log` are **append-only**. No `UPDATE`, no `DELETE`. Enforce with DB roles/permissions. This is what makes monthly OPRA reconciliation defensible.

> ⚠️ **Note**
> `BIGGENERATED` above should read `BIGINT GENERATED` — fix on implementation. Listed here so the intent (auto-incrementing audit id) is explicit.

---

## 📊 ClickHouse Schema

```sql
-- Classified flow events (high-volume, time-series)
CREATE TABLE flow.events (
    id              String,
    ts              DateTime64(3, 'UTC'),
    underlying      LowCardinality(String),
    expiry          Date,
    zero_dte        UInt8,
    strike          Float64,
    right           Enum8('call' = 1, 'put' = 2),
    contracts       UInt32,
    premium_usd     Float64,
    classification  Enum8('sweep' = 1, 'block' = 2, 'single' = 3),
    side            Enum8('bid' = 1, 'ask' = 2, 'mid' = 3),
    side_confidence Float32,
    open_close      Enum8('open' = 1, 'close' = 2, 'unknown' = 3),
    iv_percentile   Float32,
    narrative       String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (underlying, ts)
TTL toDateTime(ts) + INTERVAL 3 YEAR;   -- adjust to your retention/cost target

-- Pre-aggregated per-ticker daily summary (materialized view)
CREATE MATERIALIZED VIEW flow.daily_summary
ENGINE = SummingMergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (underlying, day)
AS SELECT
    underlying,
    toDate(ts) AS day,
    sum(premium_usd) AS total_premium,
    sumIf(premium_usd, right = 'call') AS call_premium,
    sumIf(premium_usd, right = 'put')  AS put_premium,
    countIf(classification = 'sweep')  AS sweep_count,
    countIf(classification = 'block')  AS block_count
FROM flow.events
GROUP BY underlying, day;
```

> 💡 **Pro Tip**
> `ORDER BY (underlying, ts)` matches your dominant query pattern (per-ticker, time-bounded). `LowCardinality(String)` on `underlying` is a big win — a few thousand distinct tickers compress beautifully.

---

## ⚡ Valkey Keyspaces

| Key pattern | Type | TTL | Purpose |
|---|---|---|---|
| `dedup:{hash}` | string | 60s | Sweep-window dedup of near-simultaneous fills |
| `rate:{api_key}:{minute}` | counter | 60s | Per-key rate limiting |
| `iv:{ticker}` | string | 1h | Cached IV percentile |
| `earnings:{ticker}` | string | 12h | Cached earnings proximity |

---

## 🪣 Object Storage Layout

```text
minio://optionpulse/
├── raw-feed/{date}/opra-{hour}.parquet      # archived raw feed
├── raw-feed/{date}/trf-{hour}.parquet       # archived dark-pool prints
├── backtest/{ticker}/{date}.parquet         # replay datasets
└── exports/{user_id}/{export_id}.csv        # user data exports
```

---

## 🔗 Data Flow

```text
OPRA/TRF feed
   │ (ingestion: validate, dedup via Valkey)
   ▼
Redpanda  flow.raw
   │ (classifier: Rust, scored + normalized)
   ▼
Redpanda  flow.events ──────────────┐
   │                                │
   ▼ (enrichment: IV/earnings/AI)   │ (archive)
ClickHouse flow.events              ▼
   │                            MinIO raw-feed
   ▼ (delivery: filter match)
Discord / Telegram / Web / API / SMS
```

> 🌸 **Friendly Note**
> Postgres never touches the hot path. It holds *who the user is and what they're allowed to see* — the classifier and delivery path read flow from ClickHouse/the stream and check entitlements against Postgres-backed state cached in Valkey.

---

*OptionPulse Data Model v1.0. Integrity in Postgres, volume in ClickHouse.*
