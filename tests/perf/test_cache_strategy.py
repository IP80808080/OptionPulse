"""G7 acceptance tests for services.perf (profiling + cache_strategy).

One skipped test per G7 acceptance criterion. Each test name mirrors the criterion.
These are scaffolds — implement and unskip alongside the services.perf stubs.
"""
import pytest


@pytest.mark.skip(reason="G7 scaffold — implement with services.perf.profiling")
def test_hot_path_profiler_reports_per_stage_latency_for_the_signal_pipeline():
    """Hot-path profiler reports per-stage latency for the signal pipeline.

    Assert StageProfiler.report() returns a {stage: latency_ms} mapping covering the
    signal-pipeline stages (PIPELINE_STAGES) that were timed.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G7 scaffold — implement with services.perf.cache_strategy")
def test_cache_strategy_hardening_adds_stampede_protection_and_bounded_ttls_without_changing_signal_semantics():
    """Cache-strategy hardening adds stampede protection + bounded TTLs without changing signal semantics.

    Assert get_or_recompute calls recompute exactly ONCE under concurrent misses
    (stampede guard), that bounded_ttl clamps to (0, MAX_TTL_SECONDS], and that the
    returned cached value is byte-identical to the un-hardened result.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G7 scaffold — implement with services.perf.cache_strategy")
def test_no_new_caching_infra_introduced_reuses_valkey_and_change_is_descriptive_in_docs():
    """No new caching infra introduced (reuses Valkey); change is descriptive in docs.

    Assert get_or_recompute operates against the passed-in existing Valkey client and
    constructs no new cache backend/connection of its own.
    """
    raise NotImplementedError


@pytest.mark.skip(reason="G7 scaffold — implement with services.perf.cache_strategy")
def test_no_regression_to_b_cmp_3_tier_gating_from_caching():
    """No regression to B-CMP-3 tier gating from caching.

    Assert the cache layer sits below the access layer and never broadens tier
    access — a cached value does not let a lower tier read higher-tier data.
    """
    raise NotImplementedError
