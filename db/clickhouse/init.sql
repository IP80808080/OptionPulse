-- OptionPulse — ClickHouse initialisation placeholder
-- Full event schema (flow_events MergeTree, partitioned by toYYYYMM(ts))
-- is implemented in P1/S1.1 (feat(data): flow event schema + stream topic).
--
-- This file exists so the docker-compose volume mount does not fail on first start.
SELECT 1;
