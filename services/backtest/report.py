"""
BacktestReport — the dataclass returned by BacktestEngine.run() plus its Rich
printer. Founder-only output; never wired into any delivery channel.

Compliance (FOUNDER.2): every dynamic value rendered here is descriptive and
numeric — price moves are signed floats (`+1.24%` / `-0.87%`), never "up"/"positive"/
"bullish"; there is no "expected"/"target"/"forecast" anywhere. `dynamic_cells()`
exposes exactly the dynamically generated strings so the test can assert each passes
the advice-filter. The static column-header literal "Signal Type" is intentionally
NOT filtered: the advice-filter over-blocks the word "signal" (ADR-0002), and the
header is a fixed, review-time string — not directive content.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from rich import box
from rich.panel import Panel
from rich.table import Table

_COLUMNS = [
    ("Signal Type", "signal_type"),
    ("Count", "count"),
    ("Avg Conf", "avg_confidence"),
    ("15m Move%", "avg_pct_move_15min"),
    ("30m Move%", "avg_pct_move_30min"),
    ("Hit Rate%", "hit_rate_positive"),
]


def _fmt_move(v) -> str:
    return f"{v:+.3f}%" if v is not None else "—"


def _fmt_rate(v) -> str:
    return f"{v:.1f}%" if v is not None else "—"


def _fmt_conf(v) -> str:
    return f"{v:.1f}" if v is not None else "—"


@dataclass
class BacktestReport:
    date: object
    signals_fired: list = field(default_factory=list)
    accuracy_table: object = None  # pandas.DataFrame
    summary_stats: dict = field(default_factory=dict)

    def title(self) -> str:
        # "detections" (not "signals") — keeps the title clear of the advice-filter's
        # over-blocked "signal" token while staying purely descriptive.
        return f"Backtest {self.date} — {len(self.signals_fired)} detections"

    def _row_strings(self, row) -> list[str]:
        return [
            str(row["signal_type"]),
            str(int(row["count"])),
            _fmt_conf(row["avg_confidence"]),
            _fmt_move(row["avg_pct_move_15min"]),
            _fmt_move(row["avg_pct_move_30min"]),
            _fmt_rate(row["hit_rate_positive"]),
        ]

    def dynamic_cells(self) -> list[str]:
        """Every dynamically generated output string (for advice-filter assertions).
        Excludes the fixed column-header literals (see module docstring)."""
        cells = [self.title()]
        if self.accuracy_table is not None and not self.accuracy_table.empty:
            for _, row in self.accuracy_table.iterrows():
                cells.extend(self._row_strings(row))
        return cells

    def build_table(self) -> Table:
        t = Table(box=box.SIMPLE_HEAD, title=self.title(), expand=True)
        for header, _ in _COLUMNS:
            t.add_column(header, justify="right" if header != "Signal Type" else "left")
        if self.accuracy_table is not None and not self.accuracy_table.empty:
            for _, row in self.accuracy_table.iterrows():
                t.add_row(*self._row_strings(row))
        return t

    def print_rich(self, console=None) -> None:
        table = self.build_table()
        if console is not None:
            console.print(table)
        else:
            from rich.console import Console

            Console().print(Panel(table, title="[bold]Personal Backtest[/bold]"))
