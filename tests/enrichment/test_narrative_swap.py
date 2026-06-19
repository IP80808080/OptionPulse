"""
G3 — narrative backend swap acceptance battery (SCAFFOLD ONLY).

One skipped test per G3 acceptance criterion, named after the criterion. These
assert the contract that `services/enrichment/narrative_backends/` must satisfy
once `/flow next` implements the registry + base/ollama/anthropic backends and
wires them into narrative.py.

All tests are `skip`-marked until the scaffolds are implemented; each carries a
`# TODO: implement` for the real assertion body.
"""

from __future__ import annotations

import pytest


@pytest.mark.skip(reason="G3 scaffold — backends not yet implemented")
def test_switching_narrative_backend_between_stub_ollama_anthropic_requires_only_one_env_var_no_code_change() -> None:
    """G3: Switching NARRATIVE_BACKEND between stub/ollama/anthropic requires
    only one env var, no code change."""
    # TODO: implement — set NARRATIVE_BACKEND to each of stub/ollama/anthropic
    # and assert registry.get_backend() returns the matching NarrativeBackend
    # subclass, with no source edit between cases.
    raise NotImplementedError


@pytest.mark.skip(reason="G3 scaffold — backends not yet implemented")
def test_b_ai_1_filter_check_runs_on_every_backend_output_failing_output_falls_back_to_stub() -> None:
    """G3: B-AI-1 FILTER.check() runs on every backend output; failing output
    falls back to stub."""
    # TODO: implement — feed a backend a directive-laden string, assert
    # FILTER.check() runs on the output and the orchestration substitutes the
    # deterministic stub narrative when the check fails.
    raise NotImplementedError


@pytest.mark.skip(reason="G3 scaffold — backends not yet implemented")
def test_no_provider_is_hardcoded_as_sole_option_registry_accepts_new_providers_no_single_vendor_lock_in() -> None:
    """G3: No provider is hardcoded as sole option; registry accepts new
    providers (no single-vendor lock-in)."""
    # TODO: implement — register a fresh third-party backend via
    # registry.register_backend(...) and assert get_backend() resolves it,
    # proving providers are pluggable rather than hardcoded.
    raise NotImplementedError


@pytest.mark.skip(reason="G3 scaffold — backends not yet implemented")
def test_no_api_key_appears_client_side_or_in_logs_b_sec_1() -> None:
    """G3: No API key appears client-side or in logs (B-SEC-1)."""
    # TODO: implement — exercise the anthropic backend with a sentinel key in
    # the environment and assert the key never appears in captured logs, in the
    # returned narrative, or in any serialized context that crosses a tier
    # boundary.
    raise NotImplementedError
