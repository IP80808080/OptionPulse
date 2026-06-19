-- Rollback for migration 005 — drops flow.confidence_calibration_history.
-- Reversible: the table is re-created by 005_confidence_calibration.sql. No data
-- outside this table is touched (analytics/audit-only; no FK; not referenced by
-- any other table). B-OPS-1 reversible-down convention (matches 003_..._down.sql).

DROP TABLE IF EXISTS flow.confidence_calibration_history;
