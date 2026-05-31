-- OptionPulse — ClickHouse flow event store
-- S1.1: Event Schema + Stream Topic  (see ADR-0007)

CREATE DATABASE IF NOT EXISTS flow;

-- Primary event table.
-- Partition by month keeps part counts manageable over multi-year history.
-- ORDER BY (underlying, ts) matches the dominant query pattern: per-ticker, time-bounded scans.
CREATE TABLE IF NOT EXISTS flow.events
(
    id              String,
    ts              DateTime64(3, 'UTC'),
    underlying      LowCardinality(String),
    expiry          Date,
    zero_dte        UInt8,
    strike          Float64,
    `right`         Enum8('call' = 1, 'put' = 2),
    contracts       UInt32,
    premium_usd     Float64,
    classification  Enum8('sweep' = 1, 'block' = 2, 'single' = 3),
    side            Enum8('bid' = 1, 'ask' = 2, 'mid' = 3),
    side_confidence Float32,
    open_close      Enum8('open' = 1, 'close' = 2, 'unknown' = 3),
    iv_percentile   Float32,
    narrative       String                          -- empty until enrichment stage
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (underlying, ts)
TTL toDateTime(ts) + INTERVAL 3 YEAR;

-- Pre-aggregated daily summary per ticker.
-- SummingMergeTree merges partial inserts in the background — reads always use sum().
CREATE TABLE IF NOT EXISTS flow.daily_summary_data
(
    underlying   LowCardinality(String),
    day          Date,
    total_premium Float64,
    call_premium  Float64,
    put_premium   Float64,
    sweep_count   UInt64,
    block_count   UInt64
)
ENGINE = SummingMergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (underlying, day);

CREATE MATERIALIZED VIEW IF NOT EXISTS flow.daily_summary
TO flow.daily_summary_data
AS SELECT
    underlying,
    toDate(ts)                                         AS day,
    sum(premium_usd)                                   AS total_premium,
    sumIf(premium_usd, `right` = 'call')               AS call_premium,
    sumIf(premium_usd, `right` = 'put')                AS put_premium,
    countIf(classification = 'sweep')                  AS sweep_count,
    countIf(classification = 'block')                  AS block_count
FROM flow.events
GROUP BY underlying, day;
