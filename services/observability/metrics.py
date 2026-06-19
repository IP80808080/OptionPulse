"""
services.observability.metrics — shared Prometheus registry + helpers + /metrics route (G4 scaffold).

G4 criterion: "/metrics exposes Prometheus counters/histograms for ingest→classify→deliver latency."

One process-wide registry, the pipeline-stage instruments, small helper context managers,
and an ASGI app that Prometheus scrapes. Prometheus is self-hosted (see the compose file);
no remote-write to a paid vendor, no secrets (B-SEC-1).

# TODO: implement — stub only.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

# TODO: import prometheus_client (add to requirements) — guarded so module is importable
#       before the dependency lands.
# from prometheus_client import CollectorRegistry, Counter, Histogram
# from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

# Pipeline stages, ordered. The /metrics latency histograms and the trace span in
# tracing.py MUST use the same stage names so dashboards line up.
STAGES = ("ingest", "classify", "enrich", "deliver")

# TODO: a single shared registry (do NOT use the global default registry so tests can
#       construct an isolated one).
# REGISTRY = CollectorRegistry()

# TODO: instruments registered against REGISTRY, e.g.:
# STAGE_LATENCY = Histogram(
#     "optionpulse_stage_latency_seconds",
#     "Per-stage processing latency for the ingest->classify->enrich->deliver pipeline.",
#     labelnames=("stage",),
#     registry=REGISTRY,
# )
# STAGE_EVENTS = Counter(
#     "optionpulse_stage_events_total",
#     "Count of items processed per pipeline stage.",
#     labelnames=("stage", "outcome"),
#     registry=REGISTRY,
# )


@contextmanager
def observe_stage_latency(stage: str) -> Iterator[None]:
    """Time a pipeline stage and record into STAGE_LATENCY{stage=...}.

    Usage:
        with observe_stage_latency("classify"):
            ...

    # TODO: implement —
    #   assert stage in STAGES
    #   with STAGE_LATENCY.labels(stage=stage).time():
    #       yield
    """
    raise NotImplementedError("# TODO: implement observe_stage_latency() (G4 scaffold)")
    yield  # pragma: no cover  (keeps this a generator for the @contextmanager contract)


def inc_stage_event(stage: str, outcome: str = "ok") -> None:
    """Increment the per-stage event counter.

    # TODO: implement — STAGE_EVENTS.labels(stage=stage, outcome=outcome).inc()
    """
    raise NotImplementedError("# TODO: implement inc_stage_event() (G4 scaffold)")


async def metrics_app(scope, receive, send) -> None:
    """Minimal ASGI app serving the Prometheus exposition for REGISTRY at `/metrics`.

    Mount in the API, e.g. `app.mount("/metrics", metrics_app)` (Starlette/FastAPI).

    # TODO: implement —
    #   - assert scope["type"] == "http"
    #   - body = generate_latest(REGISTRY)
    #   - respond 200 with Content-Type: CONTENT_TYPE_LATEST
    #   - no auth/secrets; scrape is cluster-internal only (B-SEC-1)
    """
    raise NotImplementedError("# TODO: implement metrics_app() (G4 scaffold)")
