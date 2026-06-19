"""
base — the NarrativeBackend abstract base class (P2 / G3).

SCAFFOLD ONLY. # TODO: implement

Every concrete backend (stub, ollama, anthropic, and any future provider)
subclasses NarrativeBackend and implements `generate(context) -> str`.

COMPLIANCE CONTRACT (binding on every backend, no exceptions):
  - B-AI-1 (descriptive, never directive): every string a backend returns MUST
    pass `services.enrichment.advice_filter.FILTER.check(...)` before it reaches
    a caller. A backend that cannot guarantee this MUST fall back to the stub
    backend rather than return unfiltered text. The orchestration layer (the
    registry / narrative.py wiring) is responsible for running FILTER.check()
    on every backend output and substituting the stub on a failed check or any
    exception/timeout — so a non-compliant or slow LLM never blocks delivery
    (B-AI-2).
  - B-SEC-1 (no standing credentials): backends that talk to an external,
    authenticated API obtain their secret from the secret manager / environment
    at call time only. Never hardcode a key, never log it, never echo it into
    the returned narrative or into context that crosses a tier boundary.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class NarrativeBackend(ABC):
    """Abstract base for a pluggable, B-AI-1-compliant narrative generator.

    Concrete backends are registered in `registry.py` and selected at runtime
    by the NARRATIVE_BACKEND env var. See module docstring for the binding
    compliance contract.
    """

    #: Stable identifier used by the registry / NARRATIVE_BACKEND env var.
    name: str = "base"

    @abstractmethod
    async def generate(self, context: Any) -> str:
        """Produce a descriptive-only narrative string for the given context.

        Args:
            context: the enriched event (e.g. an ITER-002 EnrichedEvent) whose
                real fields the narrative describes. No fabricated numbers
                (B-AI-3).

        Returns:
            A narrative string. The output MUST pass FILTER.check() (B-AI-1);
            a backend that cannot ensure this MUST fall back to the stub
            backend instead of returning unfiltered text. On failure or
            timeout, fall back to the stub (B-AI-2).
        """
        # TODO: implement in each concrete subclass.
        raise NotImplementedError
