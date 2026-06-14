"""
CLI entry point — `python -m services.backtest`.

Examples:
  python -m services.backtest --date 2024-01-08
  python -m services.backtest --date 2024-01-08 --signal OI_SPIKE
  python -m services.backtest --date-range 2024-01-01 2024-03-31

ClickHouse is connected lazily (clickhouse_connect is absent from CI; this is a
founder-local tool). Credentials come from the environment (B-SEC-1) — never inlined.
"""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timedelta

from .engine import BacktestEngine


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _build_ch_client():  # pragma: no cover - needs a live ClickHouse
    import clickhouse_connect  # lazy: absent from CI

    return clickhouse_connect.get_client(
        host=os.environ.get("CLICKHOUSE_HOST", "localhost"),
        port=int(os.environ.get("CLICKHOUSE_PORT", "8123")),
        username=os.environ.get("CLICKHOUSE_USER", "default"),
        password=os.environ.get("CLICKHOUSE_PASSWORD", ""),
    )


def _daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="services.backtest", description="Founder backtest")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--date", type=_parse_date, help="single date YYYY-MM-DD")
    g.add_argument(
        "--date-range",
        nargs=2,
        type=_parse_date,
        metavar=("START", "END"),
        help="inclusive date range YYYY-MM-DD YYYY-MM-DD",
    )
    p.add_argument(
        "--signal",
        action="append",
        dest="signals",
        help="restrict to a signal type (repeatable); default = all replayable",
    )
    return p


def main(argv=None, engine=None) -> int:  # engine injectable for tests
    args = build_parser().parse_args(argv)
    if engine is None:  # pragma: no cover - needs a live ClickHouse
        engine = BacktestEngine(_build_ch_client())

    dates = [args.date] if args.date else list(_daterange(*args.date_range))
    for d in dates:
        report = engine.run(d, signal_types=args.signals)
        report.print_rich()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
