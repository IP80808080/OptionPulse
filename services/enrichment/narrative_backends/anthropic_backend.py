"""
anthropic_backend — online narrative via the Anthropic Claude API (P2 / G3).

SCAFFOLD ONLY. # TODO: implement

The optional online path for the highest-quality descriptive narratives, for
when a local Ollama model is insufficient and an online call is acceptable.
Off by default; selected only when NARRATIVE_BACKEND=anthropic.

COMPLIANCE (binding):
  - B-SEC-1 — NO STANDING CREDENTIALS. The Anthropic API key is read from the
    secret manager / environment (ANTHROPIC_API_KEY) at call time ONLY. It is
    NEVER hardcoded, NEVER logged, NEVER echoed into the narrative, and NEVER
    sent client-side — this backend runs server-side in the enrichment service.
    The official `anthropic` SDK resolves the key from the environment; do not
    pass it through application logs or error messages.
  - B-AI-1 — the returned text MUST pass FILTER.check() upstream; a
    B-AI-1-enforcing system prompt is sent, but the deterministic filter is the
    source of truth. On a failed check, timeout, refusal, or any API error, the
    orchestration layer falls back to the stub backend (B-AI-2) — an online
    dependency never blocks delivery.
"""

from __future__ import annotations

from typing import Any

from .base import NarrativeBackend

# Latest Claude model id (verified against the claude-api skill reference,
# 2026-06-18). Opus 4.8 is the most capable current model; 1M context, adaptive
# thinking only (no budget_tokens), descriptive narrative fits in a small
# max_tokens. Swap here if a cheaper tier (e.g. claude-haiku-4-5) suffices.
MODEL = "claude-opus-4-8"


class AnthropicBackend(NarrativeBackend):
    """Narrative generation via the Anthropic Claude API. # TODO: implement"""

    name = "anthropic"

    def __init__(self) -> None:
        # TODO: implement — construct the official Anthropic client. The SDK
        # resolves ANTHROPIC_API_KEY from the environment (secret manager).
        # Do NOT read, hold, or log the key here (B-SEC-1).
        #   import anthropic
        #   self._client = anthropic.AsyncAnthropic()  # key from env, never logged
        self._model = MODEL

    async def generate(self, context: Any) -> str:
        # TODO: implement — call the Anthropic Messages API with the B-AI-1
        # system prompt and the enriched-event facts, then return the text.
        #   resp = await self._client.messages.create(
        #       model=self._model,
        #       max_tokens=256,
        #       system=<B-AI-1 descriptive-only system prompt>,
        #       messages=[{"role": "user", "content": <enriched-event facts>}],
        #   )
        # The orchestration layer runs FILTER.check() on the result and falls
        # back to the stub on a failed check, refusal, timeout, or any error
        # (B-AI-2). Never log the API key or the raw request headers.
        raise NotImplementedError
