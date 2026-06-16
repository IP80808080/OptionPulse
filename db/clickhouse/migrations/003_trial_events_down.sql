-- Rollback for migration 003 — drops flow.trial_events.
-- Reversible: the table is re-created by 003_trial_events.sql. No data outside this
-- table is touched (analytics-only; not referenced by any other table).

DROP TABLE IF EXISTS flow.trial_events;
