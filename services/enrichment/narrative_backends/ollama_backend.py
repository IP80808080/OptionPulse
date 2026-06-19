"""
ollama_backend — local, self-hosted LLM narrative via Ollama (P2 / G3).

SCAFFOLD ONLY. # TODO: implement

The OSS-first default for non-stub generation: a small local model (2B/3B class,
e.g. qwen2.5 / llama3.2) served by a local Ollama daemon. Zero external vendor,
zero per-token cost, data never leaves the host — the founder-tier and
privacy-preserving path.

Model is selected by the OLLAMA_MODEL env var; endpoint by OLLAMA_URL.

COMPLIANCE:
  - B-AI-1: the returned text MUST pass FILTER.check() upstream; on a failed
    check, timeout, or daemon-down condition, the orchestration layer falls
    back to the stub backend (B-AI-2). A B-AI-1-enforcing system prompt is sent
    to the model, but the deterministic filter remains the source of truth.
  - B-SEC-1: Ollama is local and unauthenticated by default — no API key. If a
    remote/authenticated Ollama is ever used, its credential comes from the
    secret manager, never hardcoded or logged.
"""

from __future__ import annotations

import os
from typing import Any

from .base import NarrativeBackend

# Local model id — overridable without code change (G3: env-only swap).
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


class OllamaBackend(NarrativeBackend):
    """Narrative generation via a local Ollama model. # TODO: implement"""

    name = "ollama"

    def __init__(self) -> None:
        # TODO: implement — capture OLLAMA_MODEL / OLLAMA_URL / timeout, prepare
        # the B-AI-1 system prompt. Do not open a session here.
        self._model = OLLAMA_MODEL
        self._url = OLLAMA_URL

    async def generate(self, context: Any) -> str:
        # TODO: implement — POST to {OLLAMA_URL}/api/generate with the B-AI-1
        # system prompt and the enriched-event facts, enforce a timeout, and
        # return the text. The orchestration layer runs FILTER.check() and falls
        # back to the stub on failure/timeout (B-AI-2).
        raise NotImplementedError
