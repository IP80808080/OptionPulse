"""
registry — backend selection + open registration for narrative backends
(P2 / G3).

SCAFFOLD ONLY. # TODO: implement

`get_backend(name)` resolves a NarrativeBackend by name; the live selector is
the NARRATIVE_BACKEND env var (values: ``stub`` | ``ollama`` | ``anthropic``,
default ``stub``). Switching providers is therefore an env-var change with NO
code change (G3 #1).

NO SINGLE-VENDOR LOCK-IN (G3 #3): backends register through `register_backend`,
so a new provider is added by registering it — not by editing a hardcoded
branch. The three built-ins below are seeded the same way any third-party
provider would be; ``anthropic`` is one option among many, never the sole path.

WIRING NOTE: services/enrichment/narrative.py is NOT modified by this scaffold.
A future `/flow next` step replaces narrative.py's inline NARRATIVE_BACKEND
branching with a call to `get_backend(...)` from this registry, and adds the
FILTER.check()-then-fallback-to-stub orchestration (B-AI-1 / B-AI-2) around the
chosen backend's output.
"""

from __future__ import annotations

import os
from typing import Callable

from .base import NarrativeBackend

# Backend name → zero-arg factory. New providers append here (or via
# register_backend) — no single-vendor branch to edit (G3 #3).
_REGISTRY: dict[str, Callable[[], NarrativeBackend]] = {}

#: Env var that selects the active backend at runtime (G3 #1 — env-only swap).
ENV_VAR = "NARRATIVE_BACKEND"
DEFAULT_BACKEND = "stub"


def register_backend(name: str, factory: Callable[[], NarrativeBackend]) -> None:
    """Register a backend factory under *name*.

    Open extension point — third-party / future providers register here exactly
    like the built-ins, so there is no single-vendor lock-in (G3 #3).
    # TODO: implement (collision policy, validation).
    """
    # TODO: implement
    _REGISTRY[name.lower()] = factory


def get_backend(name: str | None = None) -> NarrativeBackend:
    """Return the NarrativeBackend for *name* (defaults to the NARRATIVE_BACKEND
    env var, then DEFAULT_BACKEND).

    Resolving by the env var is what makes stub/ollama/anthropic swappable with
    no code change (G3 #1). An unknown name falls back to the stub so the
    enrichment path always has a working, B-AI-1-safe backend (B-AI-2).
    # TODO: implement.
    """
    # TODO: implement — resolve name → env var → DEFAULT_BACKEND, look up the
    # factory, instantiate, and fall back to the stub on miss.
    raise NotImplementedError


def _register_builtins() -> None:
    """Seed the three built-in backends through the same open registration path.

    ``anthropic`` is registered as one option among equals (G3 #3). Imports are
    deferred so a missing optional dep (aiohttp / anthropic SDK) never breaks
    importing the registry. # TODO: implement.
    """
    # TODO: implement, e.g.:
    #   from .ollama_backend import OllamaBackend
    #   from .anthropic_backend import AnthropicBackend
    #   register_backend("stub", lambda: StubBackend())
    #   register_backend("ollama", lambda: OllamaBackend())
    #   register_backend("anthropic", lambda: AnthropicBackend())
    raise NotImplementedError


# Resolve the active backend name now so call sites can read it without an env
# lookup. (G3 #1: NARRATIVE_BACKEND is the single switch.)
ACTIVE_BACKEND = os.environ.get(ENV_VAR, DEFAULT_BACKEND).lower()
