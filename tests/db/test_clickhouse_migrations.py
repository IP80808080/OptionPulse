"""ClickHouse migration tests — apply 002_indian_fo_schema.sql and verify schema."""
import os
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).parents[2]
INIT_SQL = ROOT / "db" / "clickhouse" / "init.sql"
MIGRATION_SQL = ROOT / "db" / "clickhouse" / "migrations" / "002_indian_fo_schema.sql"
DOWN_SQL = ROOT / "db" / "clickhouse" / "migrations" / "002_indian_fo_schema_down.sql"

CH_HOST = os.environ.get("CLICKHOUSE_HOST", "localhost")
CH_PORT = int(os.environ.get("CLICKHOUSE_PORT", "8123"))


def _get_client():
    try:
        import clickhouse_connect
        return clickhouse_connect.get_client(host=CH_HOST, port=CH_PORT, connect_timeout=5)
    except Exception:
        return None


def _split_statements(sql: str) -> list:
    # Strip comment lines first so blocks that START with -- are not incorrectly filtered.
    clean = "\n".join(ln for ln in sql.splitlines() if not ln.strip().startswith("--"))
    return [s.strip() for s in clean.split(";") if s.strip()]


def _ttl_has_days(ddl: str, days: int) -> bool:
    """
    True if the table DDL declares a TTL of ``days`` days.

    The migration writes ``TTL ... INTERVAL <n> DAY``, but ClickHouse rewrites
    that when echoing ``SHOW CREATE TABLE``: older servers render ``<n> DAY``,
    23.x+ renders ``toIntervalDay(<n>)``. Accept either surface form so the test
    is independent of the server's DDL-normalisation quirks (don't pin behaviour
    to a floating image tag).
    """
    return (
        re.search(rf"\b{days}\s+DAY\b", ddl) is not None
        or f"toIntervalDay({days})" in ddl
    )


@pytest.fixture(scope="module")
def ch_client():
    client = _get_client()
    if client is None:
        pytest.skip("ClickHouse not available")
    return client


@pytest.fixture(scope="module", autouse=True)
def apply_migrations(ch_client):
    for sql_file in (INIT_SQL, MIGRATION_SQL):
        statements = _split_statements(sql_file.read_text())
        for stmt in statements:
            ch_client.command(stmt)


class TestClickHouseTables:
    def test_bhavcopy_daily_exists(self, ch_client):
        result = ch_client.command("EXISTS TABLE flow.bhavcopy_daily")
        assert result == 1

    def test_bhavcopy_daily_column_count(self, ch_client):
        rows = ch_client.query("DESCRIBE TABLE flow.bhavcopy_daily").result_rows
        assert len(rows) == 23

    def test_oi_snapshots_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.oi_snapshots") == 1

    def test_oi_snapshots_ttl(self, ch_client):
        ddl = ch_client.command("SHOW CREATE TABLE flow.oi_snapshots")
        assert _ttl_has_days(ddl, 90), ddl

    def test_gex_snapshots_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.gex_snapshots") == 1

    def test_gex_snapshots_ttl(self, ch_client):
        ddl = ch_client.command("SHOW CREATE TABLE flow.gex_snapshots")
        assert _ttl_has_days(ddl, 30), ddl

    def test_max_pain_history_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.max_pain_history") == 1

    def test_fii_dii_daily_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.fii_dii_daily") == 1

    def test_youtube_mentions_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.youtube_mentions") == 1

    def test_telegram_mentions_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.telegram_mentions") == 1

    def test_alternative_data_exists(self, ch_client):
        assert ch_client.command("EXISTS TABLE flow.alternative_data") == 1


class TestFlowEventsExtension:
    def test_signal_type_column_added(self, ch_client):
        cols = {r[0] for r in ch_client.query("DESCRIBE TABLE flow.events").result_rows}
        assert "signal_type" in cols

    def test_india_vix_column_added(self, ch_client):
        cols = {r[0] for r in ch_client.query("DESCRIBE TABLE flow.events").result_rows}
        assert "india_vix" in cols

    def test_underlying_index_column_added(self, ch_client):
        cols = {r[0] for r in ch_client.query("DESCRIBE TABLE flow.events").result_rows}
        assert "underlying_index" in cols

    def test_all_new_columns_present(self, ch_client):
        expected = {
            "underlying_index", "lot_size", "expiry_series", "expiry_date",
            "strike", "option_type", "is_index", "oi_change", "oi_5d_avg",
            "pcr", "iv_rank", "signal_type", "confidence", "india_vix",
            "fii_net_today", "max_pain", "gex_total", "days_to_expiry",
        }
        cols = {r[0] for r in ch_client.query("DESCRIBE TABLE flow.events").result_rows}
        missing = expected - cols
        assert not missing, f"Missing columns: {missing}"


class TestRollback:
    def test_down_migration_applies(self, ch_client):
        statements = _split_statements(DOWN_SQL.read_text())
        for stmt in statements:
            ch_client.command(stmt)
        assert ch_client.command("EXISTS TABLE flow.bhavcopy_daily") == 0

    def test_flow_events_columns_removed_after_rollback(self, ch_client):
        cols = {r[0] for r in ch_client.query("DESCRIBE TABLE flow.events").result_rows}
        assert "signal_type" not in cols
        assert "india_vix" not in cols
