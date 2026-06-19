"""BUG-15 regression — the dashboard ClickHouse readers must BIND `symbol` as a query
parameter, never f-string-interpolate it (a ClickHouse injection vector).

Named ``test_auth_*`` so the ``-k auth`` CI job (which collects the whole tests/ tree)
actually runs it. Pure + dependency-free (a recording fake ch client), so it needs no
ClickHouse and no fastapi.
"""
from __future__ import annotations

from services.api import readers


class _RecordingCh:
    """Captures (sql, parameters) for every query; returns no rows."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict | None]] = []

    def query(self, sql, parameters=None):
        self.calls.append((sql, parameters))

        class _R:
            result_rows: list = []

        return _R()


_MALICIOUS = "NIFTY'; DROP TABLE flow.events; --"


def test_auth_readers_bind_symbol_as_parameter_no_injection():
    ch = _RecordingCh()
    # valkey=None forces read_pcr down to the ClickHouse fallback path.
    readers.read_pcr(None, ch, _MALICIOUS)
    readers.read_max_pain(ch, _MALICIOUS)
    readers.read_oi_heatmap(ch, _MALICIOUS)
    readers.read_option_chain(ch, _MALICIOUS)

    assert ch.calls, "expected the readers to query ClickHouse"
    for sql, params in ch.calls:
        assert _MALICIOUS not in sql, f"symbol interpolated raw into SQL: {sql!r}"
        assert "%(symbol)s" in sql, f"symbol not parameter-bound: {sql!r}"
        assert params == {"symbol": _MALICIOUS}


def test_auth_readers_eod_binds_underlying_index_parameter():
    ch = _RecordingCh()
    query_eod = readers.make_query_eod(ch)
    query_eod(symbols=[_MALICIOUS], top_n=3)

    assert ch.calls
    sql, params = ch.calls[0]
    assert _MALICIOUS not in sql
    assert "%(sym)s" in sql
    assert params == {"sym": _MALICIOUS}
