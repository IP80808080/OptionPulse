-- Rollback for migration 004 — drops flow.paper_trade_book + flow.order_intent_log.
-- SCAFFOLD: /flow next finalizes alongside 004_execution_paper.sql (G1).
-- Reversible: both are re-created by 004_execution_paper.sql. Analytics-only,
-- append-only MergeTree tables; no data outside them, no FK, not referenced by
-- any other table. Safe DROP (same shape as 003_trial_events_down.sql).

-- TODO: implement
-- DROP TABLE IF EXISTS flow.order_intent_log;
-- DROP TABLE IF EXISTS flow.paper_trade_book;
