"""Postgres migration tests — apply 003_india_three_tier.sql and verify schema."""
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).parents[2]
INIT_SQL = ROOT / "db" / "postgres" / "init.sql"
MIGRATION_SQL = ROOT / "db" / "postgres" / "migrations" / "003_india_three_tier.sql"

PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
PG_DB = os.environ.get("POSTGRES_DB", "optionpulse")
PG_USER = os.environ.get("POSTGRES_USER", "optionpulse")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "optionpulse")


def _get_conn():
    try:
        import psycopg2
        return psycopg2.connect(
            host=PG_HOST, port=PG_PORT, dbname=PG_DB,
            user=PG_USER, password=PG_PASSWORD, connect_timeout=5,
        )
    except Exception:
        return None


def _split_pg_statements(sql: str) -> list:
    import re
    # Remove SELECT ... \gexec constructs — \gexec is a psql meta-command that
    # terminates the preceding SELECT without a semicolon; psycopg2 chokes on it.
    sql = re.sub(r"SELECT[^;]*?\\gexec\n?", "", sql)
    result = []
    for stmt in sql.split(";"):
        lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--")]
        content = "\n".join(lines).strip()
        if not content:
            continue
        # Skip any statement block that contains a psql meta-command (starts with \)
        if any(ln.strip().startswith("\\") for ln in content.splitlines()):
            continue
        result.append(content)
    return result


@pytest.fixture(scope="module")
def pg_conn():
    conn = _get_conn()
    if conn is None:
        pytest.skip("Postgres not available")
    conn.autocommit = True
    return conn


@pytest.fixture(scope="module", autouse=True)
def apply_migrations(pg_conn):
    cur = pg_conn.cursor()
    for sql_file in (INIT_SQL, MIGRATION_SQL):
        for stmt in _split_pg_statements(sql_file.read_text()):
            cur.execute(stmt)
    cur.close()


def _table_exists(conn, table: str) -> bool:
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_name = %s",
        (table,),
    )
    result = cur.fetchone()
    cur.close()
    return result is not None


def _column_exists(conn, table: str, column: str) -> bool:
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM information_schema.columns WHERE table_name=%s AND column_name=%s",
        (table, column),
    )
    result = cur.fetchone()
    cur.close()
    return result is not None


class TestUsersExtension:
    def test_tier_column_added(self, pg_conn):
        assert _column_exists(pg_conn, "users", "tier")

    def test_trial_started_at_added(self, pg_conn):
        assert _column_exists(pg_conn, "users", "trial_started_at")

    def test_trial_expires_at_added(self, pg_conn):
        assert _column_exists(pg_conn, "users", "trial_expires_at")

    def test_tier_check_constraint_valid(self, pg_conn):
        cur = pg_conn.cursor()
        cur.execute(
            "INSERT INTO users (user_id, email, username, tier) VALUES (%s,%s,%s,%s)",
            ("test-founder-001", "f@test.com", "founder_test", "founder"),
        )
        cur.close()

    def test_tier_check_constraint_rejects_invalid(self, pg_conn):
        import psycopg2
        cur = pg_conn.cursor()
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(
                "INSERT INTO users (user_id, email, username, tier) VALUES (%s,%s,%s,%s)",
                ("test-bad-001", "x@test.com", "bad_tier", "whale"),
            )
        pg_conn.rollback()
        cur.close()


class TestNewTables:
    def test_founder_alerts_exists(self, pg_conn):
        assert _table_exists(pg_conn, "founder_alerts")

    def test_subscriptions_exists(self, pg_conn):
        assert _table_exists(pg_conn, "subscriptions")

    def test_api_keys_exists(self, pg_conn):
        assert _table_exists(pg_conn, "api_keys")

    def test_user_filters_exists(self, pg_conn):
        assert _table_exists(pg_conn, "user_filters")

    def test_user_filters_has_signal_types_column(self, pg_conn):
        assert _column_exists(pg_conn, "user_filters", "signal_types")

    def test_user_filters_has_instruments_column(self, pg_conn):
        assert _column_exists(pg_conn, "user_filters", "instruments")

    def test_user_filters_has_min_confidence_column(self, pg_conn):
        assert _column_exists(pg_conn, "user_filters", "min_confidence")


class TestAppendOnlyGuards:
    def test_audit_log_insert_succeeds(self, pg_conn):
        cur = pg_conn.cursor()
        cur.execute(
            "INSERT INTO audit_log (user_id, action, actor) VALUES (%s,%s,%s)",
            ("test-founder-001", "test_action", "system"),
        )
        cur.close()

    def test_audit_log_update_blocked(self, pg_conn):
        cur = pg_conn.cursor()
        cur.execute("UPDATE audit_log SET action = 'tampered' WHERE user_id = 'test-founder-001'")
        # Postgres RULE "DO INSTEAD NOTHING" silently discards; rowcount = 0
        assert cur.rowcount == 0
        cur.close()

    def test_status_attestations_insert_succeeds(self, pg_conn):
        cur = pg_conn.cursor()
        cur.execute(
            "INSERT INTO status_attestations (user_id, status, source) VALUES (%s,%s,%s)",
            ("test-founder-001", "free", "test"),
        )
        cur.close()

    def test_status_attestations_update_blocked(self, pg_conn):
        cur = pg_conn.cursor()
        cur.execute(
            "UPDATE status_attestations SET status = 'pro' WHERE user_id = 'test-founder-001'"
        )
        assert cur.rowcount == 0
        cur.close()
