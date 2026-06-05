# OptionPulse — Data Model (India F&O, v0.2.0)

> Two stores, clear split: ClickHouse for high-volume time-series signals and market data, PostgreSQL for relational state (users, subscriptions, compliance). Valkey for ephemeral hot state. MinIO for cold archives.

---

## Table of Contents

- [Store Responsibilities](#store-responsibilities)
- [PostgreSQL Schema](#postgresql-schema)
- [ClickHouse Schema](#clickhouse-schema)
- [Valkey Keyspaces](#valkey-keyspaces)
- [Object Storage Layout](#object-storage-layout)
- [Data Flow](#data-flow)

---

## Store Responsibilities

| Store | Holds | Why |
|---|---|---|
| **PostgreSQL** | Users, subscriptions, status attestations, API keys, billing, audit log, user filters, founder alerts | Relational integrity for compliance-critical state |
| **ClickHouse** | Signal events, bhavcopy daily, OI snapshots, GEX snapshots, FII/DII daily, alternative data, sentiment | High-ingest time-series at scale |
| **Valkey** | Dedup windows, rate-limit counters, hot OI/VIX/GEX cache, session state | Low-latency ephemeral state |
| **MinIO (S3)** | Raw NSE/BSE feed archives, bhavcopy CSVs, option chain snapshots | Cheap durable cold storage |

Keep compliance state (status attestations, audit log) in Postgres where transactional guarantees apply. Never put it in ClickHouse — integrity is required, not analytics speed, for that data. (B-CMP-2)

---

## PostgreSQL Schema

```sql
-- Users
CREATE TABLE users (
    user_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           CITEXT UNIQUE NOT NULL,
    tier            TEXT NOT NULL DEFAULT 'trial'
                    CHECK (tier IN ('founder','paid','trial','free')),
    trial_started_at TIMESTAMPTZ,
    -- trial expires 7 days after trial_started_at; enforced at access layer
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','suspended','cancelled'))
);
CREATE INDEX ON users (email);
CREATE INDEX ON users (tier);

-- Subscriptions (Razorpay for India billing)
CREATE TABLE subscriptions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    plan            TEXT NOT NULL
                    CHECK (plan IN ('trial','paid_499','paid_999','founder')),
    status          TEXT NOT NULL
                    CHECK (status IN ('trialing','active','past_due','canceled','expired')),
    start_date      TIMESTAMPTZ NOT NULL,
    next_billing    TIMESTAMPTZ,
    razorpay_sub_id TEXT UNIQUE,                -- Razorpay subscription ID
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON subscriptions (user_id, status);

-- Subscriber status attestation (COMPLIANCE-CRITICAL, APPEND-ONLY)
-- B-CMP-2: Never UPDATE or DELETE rows. Correct by inserting a new row.
CREATE TABLE status_attestations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    tier            TEXT NOT NULL CHECK (tier IN ('founder','paid','trial','free')),
    attested_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    questions_shown JSONB NOT NULL,             -- exact questions as displayed
    answers_given   JSONB NOT NULL,             -- exact answers submitted
    ip_address      INET,
    user_agent      TEXT
);
CREATE INDEX ON status_attestations (user_id, attested_at DESC);
-- Enforce append-only at DB role level: REVOKE UPDATE, DELETE ON status_attestations FROM app_role;

-- Immutable audit log (COMPLIANCE-CRITICAL, APPEND-ONLY)
-- B-CMP-2: Never UPDATE or DELETE rows.
CREATE TABLE audit_log (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         UUID REFERENCES users(user_id),
    action          TEXT NOT NULL,
    -- e.g. tier_change, data_access, signal_delivery, api_key_created, subscription_event
    tier            TEXT,
    ts              TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata        JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX ON audit_log (user_id, ts DESC);
CREATE INDEX ON audit_log (action, ts DESC);
-- Enforce append-only at DB role level: REVOKE UPDATE, DELETE ON audit_log FROM app_role;

-- User signal filters (custom per user, PAID tier)
CREATE TABLE user_filters (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id),
    filter_name     TEXT NOT NULL,
    instruments     TEXT[],                     -- e.g. NIFTY, BANKNIFTY, RELIANCE
    signal_types    TEXT[],                     -- subset of 25 signal types
    option_types    TEXT[],                     -- CE, PE, or both
    min_confidence  INT NOT NULL DEFAULT 60
                    CHECK (min_confidence BETWEEN 0 AND 100),
    min_notional_inr NUMERIC NOT NULL DEFAULT 0,
    expiry_series   DATE[],                     -- null = all expiries
    enabled         BOOLEAN NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON user_filters (user_id) WHERE enabled = true;

-- API keys (SHA-256 of raw key stored; raw key never stored)
CREATE TABLE api_keys (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key_hash        TEXT NOT NULL UNIQUE,       -- SHA-256 hex of the raw key
    key_prefix      TEXT NOT NULL,              -- e.g. op_in_xxxx8 for display
    user_id         UUID NOT NULL REFERENCES users(user_id),
    tier            TEXT NOT NULL CHECK (tier IN ('founder','paid','trial')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used       TIMESTAMPTZ,
    request_count   BIGINT NOT NULL DEFAULT 0,
    revoked_at      TIMESTAMPTZ
);
CREATE INDEX ON api_keys (key_hash) WHERE revoked_at IS NULL;
CREATE INDEX ON api_keys (user_id);

-- Founder alert delivery tracking
CREATE TABLE founder_alerts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    signal_id       TEXT NOT NULL,              -- references flow.events.id in ClickHouse
    tier            TEXT NOT NULL,
    channel         TEXT NOT NULL
                    CHECK (channel IN ('whatsapp','telegram','email','desktop')),
    delivered_at    TIMESTAMPTZ,
    read_at         TIMESTAMPTZ,
    error           TEXT
);
CREATE INDEX ON founder_alerts (signal_id);
CREATE INDEX ON founder_alerts (delivered_at DESC);
```

**COMPLIANCE:** `status_attestations` and `audit_log` are append-only. Enforce with DB roles: revoke UPDATE and DELETE for the application role. Correct errors forward by inserting new rows.

---

## ClickHouse Schema

```sql
-- Primary signal/flow events table
CREATE TABLE flow.events (
    id                  String,                          -- ULID
    ts                  DateTime64(3, 'UTC'),
    ts_ist              DateTime64(3, 'Asia/Kolkata'),   -- materialized for IST queries

    -- Instrument dimensions
    underlying_index    LowCardinality(String),          -- NIFTY, BANKNIFTY, NIFTYFIN, NIFTYMIDCAP, MCX_CRUDE, MCX_GOLD, MCX_SILVER, MCX_NATURALGAS, or stock ticker
    is_index            UInt8,                           -- 1 = index, 0 = stock F&O
    lot_size            UInt16,                          -- NSE F&O lot size
    expiry_series       Date,
    expiry_date         Date,                            -- same as expiry_series; alias for clarity
    strike              UInt32,                          -- in INR
    option_type         Enum8('CE' = 1, 'PE' = 2, 'NA' = 3),

    -- Signal classification
    signal_type         Enum8(
                            'OI_SPIKE' = 1,
                            'OI_VELOCITY' = 2,
                            'OI_DRAIN' = 3,
                            'PCR_EXTREME' = 4,
                            'PCR_TREND' = 5,
                            'SWEEP' = 6,
                            'BLOCK_DEAL' = 7,
                            'BULK_DEAL' = 8,
                            'GEX_FLIP' = 9,
                            'GEX_EXTREME' = 10,
                            'MAX_PAIN_DIVERGENCE' = 11,
                            'INDIA_VIX_SPIKE' = 12,
                            'INDIA_VIX_THRESHOLD' = 13,
                            'IV_PERCENTILE_EXTREME' = 14,
                            'PUT_WRITING' = 15,
                            'CALL_WRITING' = 16,
                            'SHORT_COVER' = 17,
                            'LONG_UNWIND' = 18,
                            'FII_CAPITULATION' = 19,
                            'FII_ACCUMULATION' = 20,
                            'INSIDER_BUY' = 21,
                            'DELIVERY_SPIKE' = 22,
                            'SECTOR_ROTATION' = 23,
                            'EXPIRY_SETUP' = 24,
                            'YOUTUBE_SENTIMENT' = 25
                        ),

    -- Market data at signal time
    contracts           UInt32,
    notional_inr        Float64,
    oi_change           Int64,                           -- OI delta in contracts
    oi_5d_avg           Float64,                         -- 5-day avg OI change for z-score
    pcr                 Float32,                         -- PCR at signal time
    iv_rank             Float32,                         -- 0–1, 52-week IV rank
    gex_net             Float64,                         -- GEX contribution in INR
    max_pain_strike     UInt32,
    delivery_pct        Float32,                         -- for DELIVERY_SPIKE; else 0
    fii_net_today       Float64,                         -- FII net equity INR at signal time

    -- Scoring and delivery
    confidence          UInt8,                           -- 0–100
    tier_mask           UInt8,                           -- bitmask: 1=TRIAL,2=PAID,4=FOUNDER

    -- Descriptive narrative (advice-filter-checked)
    narrative           String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (underlying_index, signal_type, ts)
TTL toDateTime(ts) + INTERVAL 2 YEAR;

-- Materialized view: daily signal summary per instrument
CREATE MATERIALIZED VIEW flow.daily_signal_summary
ENGINE = SummingMergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (underlying_index, signal_type, day)
AS SELECT
    underlying_index,
    signal_type,
    toDate(ts) AS day,
    count()           AS signal_count,
    avg(confidence)   AS avg_confidence,
    sum(notional_inr) AS total_notional_inr
FROM flow.events
GROUP BY underlying_index, signal_type, day;

-- NSE/BSE EOD bhavcopy (daily, imported after market close)
CREATE TABLE flow.bhavcopy_daily (
    instrument      LowCardinality(String),     -- e.g. NIFTY-FUT, NIFTY-24000CE
    symbol          LowCardinality(String),
    instrument_type Enum8('EQ' = 1, 'FUT' = 2, 'CE' = 3, 'PE' = 4),
    expiry          Date,
    strike          UInt32,
    option_type     Enum8('CE' = 1, 'PE' = 2, 'NA' = 3),
    date            Date,
    open            Float64,
    high            Float64,
    low             Float64,
    close           Float64,
    settle_price    Float64,
    volume          UInt64,
    oi              UInt64,
    oi_change       Int64,
    notional_inr    Float64,
    delivery_vol    UInt64,
    delivery_pct    Float32
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(date)
ORDER BY (symbol, instrument_type, date, expiry, strike, option_type)
TTL date + INTERVAL 5 YEAR;

-- Intraday OI snapshots (per 15-min interval during market hours)
CREATE TABLE flow.oi_snapshots (
    symbol          LowCardinality(String),
    expiry          Date,
    strike          UInt32,
    option_type     Enum8('CE' = 1, 'PE' = 2),
    oi              UInt64,
    oi_change       Int64,
    volume          UInt64,
    ltp             Float64,
    iv              Float32,
    timestamp       DateTime64(0, 'UTC')
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (symbol, expiry, strike, option_type, timestamp)
TTL toDateTime(timestamp) + INTERVAL 90 DAY;

-- GEX snapshots (per 15-min interval)
CREATE TABLE flow.gex_snapshots (
    symbol              LowCardinality(String),
    timestamp           DateTime64(0, 'UTC'),
    gex_total           Float64,                -- total GEX in INR
    gex_per_strike      Map(UInt32, Float64),   -- strike -> GEX contribution INR
    zero_gamma_level    UInt32,                 -- zero-gamma strike
    dominant_regime     Enum8('positive_gamma' = 1, 'negative_gamma' = 2, 'neutral' = 3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (symbol, timestamp)
TTL toDateTime(timestamp) + INTERVAL 90 DAY;

-- FII/DII daily flows (sourced from NSE/BSE provisional and final data)
CREATE TABLE flow.fii_dii_daily (
    date            Date,
    fii_buy         Float64,                    -- INR
    fii_sell        Float64,
    fii_net         Float64,
    dii_buy         Float64,
    dii_sell        Float64,
    dii_net         Float64,
    equity_fii_net  Float64,                    -- equity segment only
    fno_fii_net     Float64                     -- F&O segment net
)
ENGINE = MergeTree
ORDER BY date
TTL date + INTERVAL 5 YEAR;

-- YouTube F&O channel mentions and sentiment
CREATE TABLE flow.youtube_mentions (
    channel         LowCardinality(String),     -- channel handle
    video_id        String,
    ticker          LowCardinality(String),
    text            String,                     -- transcript snippet
    confidence      Float32,                    -- classifier confidence 0–1
    sentiment_label LowCardinality(String),     -- descriptive category only (no advice)
    timestamp       DateTime64(0, 'UTC')
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (ticker, timestamp)
TTL toDateTime(timestamp) + INTERVAL 90 DAY;

-- Telegram public channel mentions
CREATE TABLE flow.telegram_mentions (
    channel_id      LowCardinality(String),
    message_id      UInt64,
    ticker          LowCardinality(String),
    text            String,
    pattern_type    LowCardinality(String),     -- e.g. OI_REFERENCE, EXPIRY_MENTION
    confidence      Float32,
    timestamp       DateTime64(0, 'UTC')
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (ticker, timestamp)
TTL toDateTime(timestamp) + INTERVAL 90 DAY;

-- Alternative data (POSOCO power demand, IMD weather, NPCI UPI volumes, etc.)
CREATE TABLE flow.alternative_data (
    source          LowCardinality(String),     -- POSOCO, IMD, NPCI, MARINE_TRAFFIC, etc.
    date            Date,
    metric_name     LowCardinality(String),
    value           Float64,
    signal_derived  LowCardinality(String)      -- derived signal label, if any
)
ENGINE = MergeTree
ORDER BY (source, metric_name, date)
TTL date + INTERVAL 2 YEAR;

-- MCX commodity F&O snapshots (sourced via Shoonya adapter; Tier 0 / Founder only)
-- MCX trading hours: 09:00–23:30 IST. Separate session from NSE equity market.
CREATE TABLE flow.mcx_snapshots (
    timestamp       DateTime64(0, 'UTC'),
    commodity       LowCardinality(String),     -- CRUDEOIL, GOLD, SILVER, NATURALGAS
    expiry          Date,
    strike          Float64,                    -- commodity options have fractional strikes
    option_type     Enum8('CE' = 1, 'PE' = 2, 'FUT' = 3),
    ltp             Float64,
    oi              UInt64,
    oi_change       Int64,
    volume          UInt32,
    iv              Float32,
    bid             Float64,
    ask             Float64,
    lot_size        UInt16,                     -- e.g. Crude Oil = 100 bbl, Gold = 1 kg
    notional_inr    Float64,                    -- ltp * lot_size (commodity units)
    source          LowCardinality(String)      -- 'shoonya' or 'mcx_scrape'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (commodity, expiry, strike, option_type, timestamp)
TTL toDateTime(timestamp) + INTERVAL 90 DAY;
```

**Query pattern notes:**
- `ORDER BY (underlying_index, signal_type, ts)` in `flow.events` matches the dominant query shape (per-symbol, per-signal-type, time-bounded).
- `LowCardinality(String)` on `underlying_index`, `symbol` is efficient — a few hundred distinct F&O instruments compress well.
- OI and GEX snapshots use 90-day TTL to limit storage; bhavcopy and FII data retained 5 years for backtesting.

---

## Valkey Keyspaces

| Key pattern | Type | TTL | Purpose |
|---|---|---|---|
| `dedup:signal:{hash}` | string | 60s | Signal dedup window for near-simultaneous OI/flow bursts |
| `rate:{api_key}:{minute}` | counter | 60s | Per-key rate limiting (PAID: 60/min, TRIAL: 10/min) |
| `oi:hot:{symbol}:{expiry}` | hash | 5m | Hot OI cache for ATM strikes (reduced NSE scrape load) |
| `vix:current` | string | 5m | Cached India VIX value |
| `gex:current:{symbol}` | string | 5m | Cached GEX snapshot per index |
| `pcr:current:{symbol}:{expiry}` | string | 5m | Cached PCR |
| `fii:today` | string | 15m | Cached FII/DII provisional data |
| `iv_rank:{symbol}` | string | 1h | Cached 52-week IV rank |
| `session:{token}` | hash | 24h | User session (Authentik token metadata) |
| `tier:{user_id}` | string | 5m | Cached user tier (avoid Postgres hit on every request) |
| `trial_expiry:{user_id}` | string | 1h | Cached trial expiry timestamp |
| `mcx:hot:{commodity}:{expiry}` | hash | 5m | Hot MCX OI cache for ATM commodity strikes (Shoonya feed) |

---

## Object Storage Layout

```text
minio://optionpulse/
├── raw-feed/
│   ├── nse-bhavcopy/{date}/FO_BHAVCOPY_{date}.csv     # NSE F&O bhavcopy
│   ├── nse-bhavcopy/{date}/EQ_BHAVCOPY_{date}.csv     # NSE equity bhavcopy
│   ├── nse-option-chain/{date}/{symbol}_{hhmm}.json   # NSE option chain snapshots
│   ├── nse-bulk-block/{date}/bulk_deals_{date}.csv    # NSE bulk deals
│   ├── nse-bulk-block/{date}/block_deals_{date}.csv   # NSE block deals
│   ├── bse-bulk-block/{date}/bse_bulk_deals_{date}.csv  # BSE bulk deals (BSE hidden API)
│   ├── mcx-option-chain/{date}/{commodity}_{hhmm}.json # MCX commodity option chain snapshots
│   └── broker-websocket/{date}/{broker}_{hhmm}.parquet  # Kite/Dhan/Upstox/Shoonya/AliceBlue tick archive
├── processed/
│   ├── signals/{date}/{symbol}_{signal_type}.parquet  # processed signal archive
│   └── fii-dii/{date}/fii_dii_{date}.json             # FII/DII daily archive
├── backtest/
│   ├── {symbol}/{year}/{month}.parquet                # replay datasets
│   └── index/manifest.json                            # backtest dataset index
└── exports/
    └── {user_id}/{export_id}.csv                      # user-requested data exports
```

---

## Data Flow

```text
NSE Kite WebSocket (Zerodha) + Fallback Brokers (Upstox/Dhan/Fyers/Angel One/Shoonya/Alice Blue)
   │
   │ (tick ingestion: validate, normalise to INR lot-adjusted, dedup via Valkey)
   ▼
Redpanda  flow.raw.ticks
   │
   │ (classifier: Python, 25-signal rule engine + confidence scoring)
   ▼
Redpanda  flow.classified.signals ──────────────────────┐
   │                                                     │
   │ (enrichment: IV rank / GEX / PCR / India VIX /     │ (archive)
   │  FII context / advice-filter → narrative)           ▼
   ▼                                                 MinIO raw-feed
ClickHouse flow.events
   │
   │ (delivery: tier-gated filter match → channel router)
   ▼
WhatsApp (founder) / Telegram / Email (Listmonk) / REST API / WebSocket stream

Shoonya WebSocket (MCX commodity F&O — Tier 0 / Founder only)
   │ (MCX session: 09:00–23:30 IST; separate from NSE hours)
   ▼
ClickHouse flow.mcx_snapshots
Valkey hot cache (mcx:hot:*)

NSE Bhavcopy (daily CSV, post-close)
   │ (import job, ~16:30 IST daily)
   ▼
ClickHouse flow.bhavcopy_daily

NSE Option Chain Scrape (every 3 min during market hours)
BSE Hidden API (bulk deals, indices, corporate announcements)
   │ (store snapshots, compute OI delta / GEX / PCR)
   ▼
ClickHouse flow.oi_snapshots + flow.gex_snapshots
Valkey hot cache (oi:hot:*, gex:current:*, pcr:current:*)

FII/DII (NSE provisional ~18:00 IST, final ~20:00 IST)
   │
   ▼
ClickHouse flow.fii_dii_daily
Valkey fii:today cache
```

Postgres never touches the hot path. It holds who the user is, what tier they are, and what they are allowed to see. The classifier and delivery path read signals from ClickHouse and check entitlements against Postgres-backed state cached in Valkey.

MCX commodity data (`flow.mcx_snapshots`) is sourced exclusively from the Shoonya adapter and is gated to Tier 0 (Founder) only. BSE hidden API data feeds into the same `flow.bhavcopy_daily` and `flow.alternative_data` tables used by NSE sources, distinguished by the `source` field.

---

*OptionPulse Data Model v0.2.0 — India F&O + MCX Commodities. 7-broker jugaad stack. Integrity in Postgres, volume in ClickHouse, speed in Valkey.*
