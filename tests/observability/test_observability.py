"""
G4 acceptance-criterion tests for services.observability (scaffold).

One skipped test per G4 criterion. Each is named after its criterion and will be
un-skipped + filled in when the corresponding stub in services/observability/ is
implemented. They are SKIPPED (not xfail) so CI stays green on a pure scaffold.
"""

import pytest

# TODO: implement — these are G4 scaffolds; un-skip as each pillar lands.


@pytest.mark.skip(reason="G4 scaffold — # TODO: implement")
def test_every_service_emits_structured_json_logs_via_a_shared_logging_helper():
    """Criterion: Every service emits structured JSON logs via a shared logging helper.

    # TODO: get_logger("ingestion").info("hi", k="v"); capture stdout; assert it parses as
    #       JSON and carries the bound logger name + the active trace id.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G4 scaffold — # TODO: implement")
def test_metrics_exposes_prometheus_counters_histograms_for_ingest_classify_deliver_latency():
    """Criterion: /metrics exposes Prometheus counters/histograms for ingest->classify->deliver latency.

    # TODO: drive observe_stage_latency()/inc_stage_event() for each STAGE, scrape metrics_app
    #       via an ASGI test client, assert optionpulse_stage_latency_seconds + _stage_events_total
    #       appear with the expected stage labels.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G4 scaffold — # TODO: implement")
def test_a_single_trace_id_propagates_across_the_ingestion_to_delivery_span():
    """Criterion: A single trace id propagates across the ingestion->delivery span.

    # TODO: init_tracing("ingestion"); start a span; carrier = inject_context(); simulate a
    #       boundary hop with extract_context(carrier) as parent for the delivery span; assert
    #       current_trace_id() is identical at both ends.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G4 scaffold — # TODO: implement")
def test_observability_stack_is_self_hosted_oss_no_paid_vendor_no_secrets_leaked():
    """Criterion: Observability stack is self-hosted/OSS (no paid vendor, no secrets leaked).

    # TODO: parse deploy/observability/docker-compose.observability.yml; assert images are the
    #       OSS Grafana/Loki/Tempo/Prometheus set, no known paid-vendor hosts appear, and no
    #       inline secret (password/token/api key) is committed (B-SEC-1).
    """
    raise NotImplementedError
