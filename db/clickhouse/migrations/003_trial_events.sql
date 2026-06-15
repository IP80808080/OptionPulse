-- Migration 003 — trial funnel analytics (ITER-002, TRIAL.3)
-- Apply after: 002_indian_fo_schema.sql
-- Rollback:    003_trial_events_down.sql
--
-- Note: ClickHouse and Postgres migrations are independent sequences with separate
-- runners. This is CH-003 (trial analytics); the unrelated PG-003 is the three-tier
-- subscriber system (db/postgres/migrations/003_india_three_tier.sql). Same number,
-- different engine — not a collision.
--
-- flow.trial_events instruments the trial → paid conversion funnel
-- (signup → email_sent/opened/clicked_upgrade → day7_reached → upgraded/churned).
-- Founder-facing operational analytics (Tier 0) — NOT a compliance table, so B-CMP-2
-- (append-only status_attestations/audit_log) is not implicated; MergeTree is
-- append-only by nature and rows expire after 365 days.
--
-- Schema note: user_id is String — the users PK is TEXT (`trial_<uuid>` per TRIAL.1),
-- NOT the spec's UInt64. PARTITION BY month gives cheap TTL drops (matches the other
-- TTL'd MergeTree tables in 002).

CREATE DATABASE IF NOT EXISTS flow;

CREATE TABLE IF NOT EXISTS flow.trial_events
(
    user_id     String,
    event_type  LowCardinality(String),
    trial_day   UInt8,
    metadata    String,
    ts          DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(ts)
ORDER BY (ts, user_id, event_type)
TTL ts + INTERVAL 365 DAY;
