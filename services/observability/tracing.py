"""
services.observability.tracing — OpenTelemetry tracer init + trace-id propagation (G4 scaffold).

G4 criterion: "A single trace id propagates across the ingestion->delivery span."

`init_tracing()` configures an OTel tracer provider that exports spans (OTLP) to the
self-hosted Tempo backend (see the compose file). The pipeline is asynchronous and
hops process boundaries (ingestion -> Redpanda -> classifier -> enrichment -> delivery),
so the trace context must be SERIALIZED into the message headers on produce and RESTORED
on consume — otherwise each stage starts a fresh trace and the single-trace-id criterion
fails. `inject_context()` / `extract_context()` are the carriers; `current_trace_id()`
exposes the active id so logging.py can bind it into every JSON record.

Tempo is self-hosted; OTLP endpoint comes from env (OTEL_EXPORTER_OTLP_ENDPOINT), never
hardcoded, no secrets (B-SEC-1).

# TODO: implement — stub only.
"""

from __future__ import annotations

from typing import Dict, Optional

# TODO: guarded imports (add opentelemetry-sdk + opentelemetry-exporter-otlp to requirements):
# from opentelemetry import trace, propagate
# from opentelemetry.sdk.trace import TracerProvider
# from opentelemetry.sdk.trace.export import BatchSpanProcessor
# from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
# from opentelemetry.sdk.resources import Resource

_INITIALIZED = False


def init_tracing(service_name: str) -> None:
    """Initialize the global OTel tracer provider with an OTLP->Tempo exporter.

    Call once per service process at startup with its own `service_name`
    (e.g. "ingestion", "classifier", "enrichment", "delivery").

    # TODO: implement —
    #   global _INITIALIZED; if _INITIALIZED: return
    #   resource = Resource.create({"service.name": service_name})
    #   provider = TracerProvider(resource=resource)
    #   endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")  # no default to a paid host
    #   provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    #   trace.set_tracer_provider(provider)
    #   _INITIALIZED = True
    """
    raise NotImplementedError("# TODO: implement init_tracing() (G4 scaffold)")


def get_tracer(name: str):
    """Return an OTel tracer for `name` (usually __name__).

    # TODO: implement — return trace.get_tracer(name)
    """
    raise NotImplementedError("# TODO: implement get_tracer() (G4 scaffold)")


def current_trace_id() -> Optional[str]:
    """Return the active span's trace id as a hex string, or None if no span is active.

    Bound into every log record by logging.py so logs<->traces correlate.

    # TODO: implement —
    #   span = trace.get_current_span()
    #   ctx = span.get_span_context()
    #   return format(ctx.trace_id, "032x") if ctx and ctx.is_valid else None
    """
    raise NotImplementedError("# TODO: implement current_trace_id() (G4 scaffold)")


def inject_context(carrier: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Serialize the active trace context into a header dict for cross-stage propagation.

    Use on the PRODUCE side (e.g. before publishing to Redpanda `flow.enriched`) so the
    next stage can continue the SAME trace.

    # TODO: implement —
    #   carrier = {} if carrier is None else carrier
    #   propagate.inject(carrier)
    #   return carrier
    """
    raise NotImplementedError("# TODO: implement inject_context() (G4 scaffold)")


def extract_context(carrier: Dict[str, str]):
    """Restore a trace context from incoming message headers (CONSUME side).

    Returns an OTel Context to use as the parent when starting the next stage's span,
    keeping the single trace id alive across the ingestion->delivery span.

    # TODO: implement — return propagate.extract(carrier)
    """
    raise NotImplementedError("# TODO: implement extract_context() (G4 scaffold)")
