"""
narrative_backends — pluggable backend abstraction for SEBI-safe narrative
generation (P2 / G3).

SCAFFOLD ONLY. Nothing here is wired into the live enrichment path yet; the
existing `services/enrichment/narrative.py` (NarrativeService / NarrativeEngine)
remains the runtime narrative source. A future `/flow next` step replaces
narrative.py's inline backend branching with `registry.get_backend(...)`.

Design goals (G3 acceptance criteria):
  - Swap backend via the NARRATIVE_BACKEND env var only — no code change.
  - Every backend's output MUST pass FILTER.check() (B-AI-1); on any
    failure / timeout the call falls back to the deterministic stub.
  - No single-vendor lock-in — new providers register through the registry.
  - No API key ever appears client-side or in logs (B-SEC-1).

# TODO: implement
"""

from __future__ import annotations

# TODO: implement — re-export the public surface once backends are real, e.g.
#   from .base import NarrativeBackend
#   from .registry import get_backend, register_backend

__all__: list[str] = [
    # "NarrativeBackend",
    # "get_backend",
    # "register_backend",
]
