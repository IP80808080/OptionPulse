-- OptionPulse — Postgres initialisation
-- Runs once on first container start (docker-entrypoint-initdb.d).

-- Listmonk (self-hosted newsletter) needs its own database.
-- The main app database (POSTGRES_DB env var) is created by Docker automatically.
SELECT 'CREATE DATABASE listmonk'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'listmonk')\gexec

-- ── S3.2 — Stripe billing + subscriber-status gating (ADR-0003) ─────────────
-- B-CMP-2: status_attestations and audit_log are APPEND-ONLY.
-- No UPDATE/DELETE path may exist; corrections are forward-only new rows.

CREATE TABLE IF NOT EXISTS status_attestations (
    id                 BIGSERIAL    PRIMARY KEY,
    user_id            TEXT         NOT NULL,
    status             TEXT         NOT NULL CHECK (status IN ('free', 'nonpro', 'pro')),
    attested_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    source             TEXT         NOT NULL DEFAULT 'signup',
    stripe_customer_id TEXT,
    metadata           JSONB        NOT NULL DEFAULT '{}'
);
-- Prevent accidental mutations at the DB level (belt-and-suspenders for B-CMP-2).
CREATE RULE no_update_status_attestations AS
    ON UPDATE TO status_attestations DO INSTEAD NOTHING;
CREATE RULE no_delete_status_attestations AS
    ON DELETE TO status_attestations DO INSTEAD NOTHING;

CREATE INDEX IF NOT EXISTS idx_sa_user_attested
    ON status_attestations (user_id, attested_at DESC);

CREATE TABLE IF NOT EXISTS audit_log (
    id          BIGSERIAL    PRIMARY KEY,
    occurred_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    user_id     TEXT,
    action      TEXT         NOT NULL,
    actor       TEXT         NOT NULL DEFAULT 'system',
    details     JSONB        NOT NULL DEFAULT '{}'
);
CREATE RULE no_update_audit_log AS
    ON UPDATE TO audit_log DO INSTEAD NOTHING;
CREATE RULE no_delete_audit_log AS
    ON DELETE TO audit_log DO INSTEAD NOTHING;

CREATE INDEX IF NOT EXISTS idx_al_user_occurred
    ON audit_log (user_id, occurred_at DESC);

-- Per-user alert filter persistence (S3.1 used env-var config; S3.2 persists per-user).
CREATE TABLE IF NOT EXISTS user_filters (
    id         BIGSERIAL    PRIMARY KEY,
    user_id    TEXT         NOT NULL,
    filter_id  TEXT         NOT NULL,
    config     JSONB        NOT NULL,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, filter_id)
);

CREATE INDEX IF NOT EXISTS idx_uf_user
    ON user_filters (user_id);

-- ── S3.3 — Auth (Authentik) + Discord OAuth linking ──────────────────────────

CREATE TABLE IF NOT EXISTS users (
    user_id    TEXT         PRIMARY KEY,   -- Authentik subject (sub claim)
    email      TEXT         NOT NULL,
    username   TEXT         NOT NULL,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS linked_identities (
    id          BIGSERIAL    PRIMARY KEY,
    user_id     TEXT         NOT NULL REFERENCES users (user_id),
    provider    TEXT         NOT NULL,     -- 'discord'
    external_id TEXT         NOT NULL,
    username    TEXT         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, provider)
);

CREATE INDEX IF NOT EXISTS idx_li_external
    ON linked_identities (provider, external_id);
