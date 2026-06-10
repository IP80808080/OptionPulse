-- Migration 003 — India three-tier subscriber system (ITER-002, P0.3)
-- Apply after: db/postgres/init.sql (which creates users, audit_log, status_attestations)
-- Note: existing user_filters table (ITER-001, TEXT config blob) is replaced by a
-- structured version with per-signal-type filtering. Old table dropped below.

-- Extend users with tier classification (founder / paid / trial)
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS tier             VARCHAR(10) NOT NULL DEFAULT 'trial'
        CHECK (tier IN ('founder', 'paid', 'trial')),
    ADD COLUMN IF NOT EXISTS trial_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS trial_expires_at TIMESTAMPTZ;

-- Founder alerts tracking (personal command center — Tier 0 only)
CREATE TABLE IF NOT EXISTS founder_alerts (
    id           BIGSERIAL    PRIMARY KEY,
    signal_id    UUID         NOT NULL,
    signal_type  VARCHAR(40)  NOT NULL,
    tier         VARCHAR(10)  NOT NULL,
    channel      VARCHAR(20)  NOT NULL,
    delivered_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    read_at      TIMESTAMPTZ,
    dismissed_at TIMESTAMPTZ,
    metadata     JSONB
);

-- Razorpay subscriptions (Tier 1 public paid)
CREATE TABLE IF NOT EXISTS subscriptions (
    id                BIGSERIAL    PRIMARY KEY,
    user_id           TEXT         NOT NULL REFERENCES users(user_id),
    plan              VARCHAR(20)  NOT NULL,
    status            VARCHAR(20)  NOT NULL,
    razorpay_sub_id   VARCHAR(100) UNIQUE,
    amount_inr        INT          NOT NULL,
    start_date        DATE         NOT NULL,
    next_billing_date DATE,
    cancelled_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_subscriptions_user
    ON subscriptions (user_id, status);

-- API keys (hashed) for programmatic access
CREATE TABLE IF NOT EXISTS api_keys (
    id            BIGSERIAL    PRIMARY KEY,
    key_hash      VARCHAR(64)  UNIQUE NOT NULL,
    user_id       TEXT         NOT NULL REFERENCES users(user_id),
    tier          VARCHAR(10)  NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    last_used_at  TIMESTAMPTZ,
    request_count BIGINT       NOT NULL DEFAULT 0,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE
);

-- Drop ITER-001 user_filters (TEXT config blob) and replace with structured three-tier version
-- Safe to drop in dev: no production data exists at P0.3.
DROP TABLE IF EXISTS user_filters CASCADE;

CREATE TABLE user_filters (
    id             BIGSERIAL    PRIMARY KEY,
    user_id        TEXT         NOT NULL REFERENCES users(user_id),
    filter_name    VARCHAR(100) NOT NULL,
    instruments    TEXT[]       NOT NULL DEFAULT '{}',
    signal_types   TEXT[]       NOT NULL DEFAULT '{}',
    min_confidence SMALLINT     NOT NULL DEFAULT 60,
    min_notional   BIGINT,
    is_index_only  BOOLEAN      NOT NULL DEFAULT FALSE,
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_filters_user
    ON user_filters (user_id) WHERE is_active;
