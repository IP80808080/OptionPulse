-- Migration 002 — Indian F&O schema (ITER-002, P0.3)
-- Apply after: db/clickhouse/init.sql (which creates flow.events)
-- Rollback:    002_indian_fo_schema_down.sql

CREATE DATABASE IF NOT EXISTS flow;

-- EOD data for F&O and equity (NSE Bhavcopy loader target)
CREATE TABLE IF NOT EXISTS flow.bhavcopy_daily
(
    date              Date,
    symbol            LowCardinality(String),
    instrument_type   LowCardinality(String),
    expiry_date       Nullable(Date),
    strike            Nullable(Float64),
    option_type       LowCardinality(Nullable(String)),
    open_price        Float64,
    high_price        Float64,
    low_price         Float64,
    close_price       Float64,
    settle_price      Nullable(Float64),
    contracts         Nullable(Int64),
    notional_lakh     Nullable(Float64),
    open_interest     Nullable(Int64),
    oi_change         Nullable(Int64),
    lot_size          Nullable(Int32),
    oi_5d_avg         Nullable(Float64),
    oi_5d_std         Nullable(Float64),
    volume            Nullable(Int64),
    traded_value_lakh Nullable(Float64),
    delivery_pct      Nullable(Float64),
    delivery_30d_avg  Nullable(Float64),
    ingested_at       DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMM(date)
ORDER BY (date, symbol, instrument_type, expiry_date, strike, option_type)
SETTINGS allow_nullable_key = 1;

-- Live OI per strike — 3-minute snapshots during market hours
CREATE TABLE IF NOT EXISTS flow.oi_snapshots
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    strike            Float64,
    option_type       LowCardinality(String),
    oi                Int64,
    oi_prev           Int64,
    oi_delta          Int64,
    oi_delta_rate     Float64,
    volume            Int64,
    last_price        Float64,
    iv                Nullable(Float64),
    pcr               Nullable(Float64),
    underlying_price  Float64,
    max_pain          Nullable(Float64),
    gex_total         Nullable(Float64)
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(snapshot_time)
ORDER BY (snapshot_time, symbol, expiry_date, strike, option_type)
TTL snapshot_time + INTERVAL 90 DAY;

-- GEX per strike per snapshot
CREATE TABLE IF NOT EXISTS flow.gex_snapshots
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    strike            Float64,
    option_type       LowCardinality(String),
    gamma             Float64,
    oi                Int64,
    lot_size          Int32,
    spot_price        Float64,
    gex_contribution  Float64,
    gex_cumulative    Float64
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(snapshot_time)
ORDER BY (snapshot_time, symbol, expiry_date, strike, option_type)
TTL snapshot_time + INTERVAL 30 DAY;

-- Max pain per expiry per snapshot
CREATE TABLE IF NOT EXISTS flow.max_pain_history
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    max_pain_strike   Float64,
    spot_price        Float64,
    divergence_points Float64,
    total_ce_oi       Int64,
    total_pe_oi       Int64,
    pcr               Float64
)
ENGINE = MergeTree()
ORDER BY (snapshot_time, symbol, expiry_date)
TTL snapshot_time + INTERVAL 30 DAY;

-- FII/DII net buy/sell per day
CREATE TABLE IF NOT EXISTS flow.fii_dii_daily
(
    date              Date,
    fii_buy_value     Float64,
    fii_sell_value    Float64,
    fii_net_value     Float64,
    dii_buy_value     Float64,
    dii_sell_value    Float64,
    dii_net_value     Float64,
    source            LowCardinality(String),
    ingested_at       DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
ORDER BY date;

-- YouTube ticker mentions (ET Now, Zee Business, CNBC-TV18)
CREATE TABLE IF NOT EXISTS flow.youtube_mentions
(
    ts                DateTime,
    channel           LowCardinality(String),
    video_id          String,
    ticker            LowCardinality(String),
    text_snippet      String,
    confidence        Float32,
    has_price_target  Bool,
    ingested_at       DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (ts, ticker)
TTL ts + INTERVAL 90 DAY;

-- Telegram public channel mentions
CREATE TABLE IF NOT EXISTS flow.telegram_mentions
(
    ts                  DateTime,
    channel             LowCardinality(String),
    message_id          Int64,
    tickers             Array(String),
    text_snippet        String,
    is_operator_pattern Bool,
    ingested_at         DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (ts, channel)
TTL ts + INTERVAL 30 DAY;

-- Alternative macro data (POSOCO, IMD, MarineTraffic, NPCI, GEM)
CREATE TABLE IF NOT EXISTS flow.alternative_data
(
    date         Date,
    source       LowCardinality(String),
    metric_name  LowCardinality(String),
    metric_value Float64,
    metadata     String,
    ingested_at  DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (date, source, metric_name);

-- Extend flow.events with Indian F&O fields (ADR-0007 amendment)
ALTER TABLE flow.events
    ADD COLUMN IF NOT EXISTS underlying_index LowCardinality(String) DEFAULT '',
    ADD COLUMN IF NOT EXISTS lot_size         Nullable(Int32),
    ADD COLUMN IF NOT EXISTS expiry_series    LowCardinality(Nullable(String)),
    ADD COLUMN IF NOT EXISTS expiry_date      Nullable(Date),
    ADD COLUMN IF NOT EXISTS strike           Nullable(Float64),
    ADD COLUMN IF NOT EXISTS option_type      LowCardinality(Nullable(String)),
    ADD COLUMN IF NOT EXISTS is_index         Nullable(Bool),
    ADD COLUMN IF NOT EXISTS oi_change        Nullable(Int64),
    ADD COLUMN IF NOT EXISTS oi_5d_avg        Nullable(Float64),
    ADD COLUMN IF NOT EXISTS pcr              Nullable(Float64),
    ADD COLUMN IF NOT EXISTS iv_rank          Nullable(Float64),
    ADD COLUMN IF NOT EXISTS signal_type      LowCardinality(String) DEFAULT '',
    ADD COLUMN IF NOT EXISTS confidence       Nullable(Float32),
    ADD COLUMN IF NOT EXISTS india_vix        Nullable(Float64),
    ADD COLUMN IF NOT EXISTS fii_net_today    Nullable(Float64),
    ADD COLUMN IF NOT EXISTS max_pain         Nullable(Float64),
    ADD COLUMN IF NOT EXISTS gex_total        Nullable(Float64),
    ADD COLUMN IF NOT EXISTS days_to_expiry   Nullable(Int16);
