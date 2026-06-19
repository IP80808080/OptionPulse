"""
services.observability.logging — shared structured-JSON logging helper (G4 scaffold).

G4 criterion: "Every service emits structured JSON logs via a shared logging helper."

`get_logger(name)` returns a structlog logger configured to render JSON to stdout so the
self-hosted Loki/Promtail pipeline can ingest it without per-service config. The trace id
from `services.observability.tracing` should be bound into every record so logs, metrics,
and traces correlate.

# TODO: implement — stub only.
"""

from __future__ import annotations

from typing import Any

# TODO: import structlog (add `structlog` to requirements). Lazy/guarded import so this
#       module is importable in environments where structlog is not yet installed.
# import structlog


_CONFIGURED = False


def _configure() -> None:
    """Idempotently configure structlog for JSON-to-stdout output.

    # TODO: implement — wire structlog.configure(...) with:
    #   - processors: merge_contextvars, add_log_level, TimeStamper(fmt="iso", utc=True),
    #                 a processor that injects current_trace_id() from tracing.py,
    #                 structlog.processors.JSONRenderer()
    #   - wrapper_class bound to the env log level (LOG_LEVEL, default INFO)
    #   - logger_factory = structlog.PrintLoggerFactory() (stdout; container collects it)
    #   - cache_logger_on_first_use = True
    # No secrets, no PII beyond what callers pass (B-SEC-1).
    """
    global _CONFIGURED
    if _CONFIGURED:
        return
    # TODO: structlog.configure(...)
    _CONFIGURED = True


def get_logger(name: str, **initial_values: Any):
    """Return a JSON-emitting structlog logger bound to `name`.

    Args:
        name: usually `__name__` of the calling module / service.
        initial_values: static context to bind (e.g. service="ingestion").

    Returns:
        A structlog BoundLogger emitting one JSON object per line to stdout.

    # TODO: implement —
    #   _configure()
    #   return structlog.get_logger(name).bind(logger=name, **initial_values)
    """
    raise NotImplementedError("# TODO: implement get_logger() (G4 scaffold)")
