"""Hot-path per-stage latency profiler (G7) — stub.

Reports per-stage latency for the signal pipeline (ingestion → classify → enrich →
confidence → deliver) so we can see WHERE time goes on the hot path. This is a
measurement-only stub: it observes timing, it does NOT alter signal computation,
ordering, or output. No new infra — emits through the existing logging facility.

G7 boundaries:
  • Profiling MUST NOT change signal semantics — it only times stages.
  • Profiling MUST NOT touch tier gating (B-CMP-3 unaffected).

# TODO: implement
"""
from __future__ import annotations

import logging
from contextlib import contextmanager

log = logging.getLogger(__name__)

# Canonical hot-path stage names for the signal pipeline (per-stage latency keys).
PIPELINE_STAGES = ("ingestion", "classify", "enrich", "confidence", "deliver")


class StageProfiler:
    """Accumulates per-stage latency for a single pipeline pass.

    Usage (intended):
        prof = StageProfiler()
        with prof.stage("classify"):
            ...
        prof.report()  # -> {stage: latency_ms}
    """

    def __init__(self) -> None:
        # TODO: implement — per-stage latency accumulator (no global mutable state).
        raise NotImplementedError

    @contextmanager
    def stage(self, name: str):
        """Time a single named hot-path stage. Must not swallow exceptions."""
        # TODO: implement — record monotonic start/stop; re-raise on error.
        raise NotImplementedError
        yield  # pragma: no cover

    def report(self) -> dict[str, float]:
        """Return {stage_name: latency_ms} for the signal pipeline (G7 criterion 1)."""
        # TODO: implement — return per-stage latencies in milliseconds.
        raise NotImplementedError
