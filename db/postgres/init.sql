-- OptionPulse — Postgres initialisation
-- Runs once on first container start (docker-entrypoint-initdb.d).
--
-- Application schema (status_attestations, audit_log, etc.) is added in P3.
-- This file only bootstraps the databases needed by co-located services.

-- Listmonk (self-hosted newsletter) needs its own database.
-- The main app database (POSTGRES_DB env var) is created by Docker automatically.
SELECT 'CREATE DATABASE listmonk'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'listmonk')\gexec
