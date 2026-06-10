-- Rollback for migration 002 — drops all tables added by 002_indian_fo_schema.sql
-- Reverses ALTER TABLE flow.events and drops new tables in safe order.

ALTER TABLE flow.events
    DROP COLUMN IF EXISTS underlying_index,
    DROP COLUMN IF EXISTS lot_size,
    DROP COLUMN IF EXISTS expiry_series,
    DROP COLUMN IF EXISTS expiry_date,
    DROP COLUMN IF EXISTS strike,
    DROP COLUMN IF EXISTS option_type,
    DROP COLUMN IF EXISTS is_index,
    DROP COLUMN IF EXISTS oi_change,
    DROP COLUMN IF EXISTS oi_5d_avg,
    DROP COLUMN IF EXISTS pcr,
    DROP COLUMN IF EXISTS iv_rank,
    DROP COLUMN IF EXISTS signal_type,
    DROP COLUMN IF EXISTS confidence,
    DROP COLUMN IF EXISTS india_vix,
    DROP COLUMN IF EXISTS fii_net_today,
    DROP COLUMN IF EXISTS max_pain,
    DROP COLUMN IF EXISTS gex_total,
    DROP COLUMN IF EXISTS days_to_expiry;

DROP TABLE IF EXISTS flow.alternative_data;
DROP TABLE IF EXISTS flow.telegram_mentions;
DROP TABLE IF EXISTS flow.youtube_mentions;
DROP TABLE IF EXISTS flow.fii_dii_daily;
DROP TABLE IF EXISTS flow.max_pain_history;
DROP TABLE IF EXISTS flow.gex_snapshots;
DROP TABLE IF EXISTS flow.oi_snapshots;
DROP TABLE IF EXISTS flow.bhavcopy_daily;
