"""
services.observability — shared observability primitives for OptionPulse (G4, scaffold).

Three pillars, one shared helper each so EVERY service emits consistent telemetry:
  • logging  — structured JSON logs via `get_logger()` (structlog).
  • metrics  — a single Prometheus registry + ingest→classify→deliver counters/histograms
               and a `/metrics` ASGI route.
  • tracing  — OpenTelemetry tracer init that propagates ONE trace id across the
               ingestion → classifier → enrichment → delivery span.

OSS-first / self-hosted only (Grafana + Loki + Tempo + Prometheus); no paid vendor,
no secrets in code (B-SEC-1). See `deploy/observability/docker-compose.observability.yml`.

# TODO: implement — this package is a G4 scaffold (stubs only).
"""

# TODO: re-export the public surface once implemented, e.g.:
# from .logging import get_logger
# from .metrics import REGISTRY, metrics_app, observe_stage_latency
# from .tracing import init_tracing, current_trace_id

__all__ = [
    # "get_logger",
    # "REGISTRY",
    # "metrics_app",
    # "observe_stage_latency",
    # "init_tracing",
    # "current_trace_id",
]
