"""services.perf — performance hardening (G7).

Hot-path latency profiling + cache-strategy hardening. This package adds
OBSERVABILITY and RESILIENCE on top of the EXISTING signal pipeline and the
EXISTING Valkey cache. It introduces NO new caching infrastructure and changes
NO signal semantics or tier gating (B-CMP-3).
"""
