---
name: compliance-safety
description: Use when touching anything in the AI narrative/enrichment path, subscriber-status handling, OPRA data redistribution, or the append-only compliance tables. Encodes the two existential rules and the verification steps.
---
# compliance-safety

OptionPulse has two existential compliance rules. Treat both as structural, not advisory.

## Rule 1 — Descriptive, never directive (B-AI-1)
AI narratives state WHAT happened (counts, premium, strikes, timing, IV percentile).
They NEVER say what it means for the reader or predict direction.
Banned in narrative output: bullish, bearish, smart money, price target, should buy/sell,
recommend, expect X to rise/fall, consider.
Enforcement: system prompt + deterministic post-filter + adversarial test battery in CI.
If you are about to write any banned word into a narrative surface, STOP.

## Rule 2 — Licensed redistribution + status gating (B-CMP-1, B-CMP-3)
- Showing real-time OPRA data to a paying user requires an ACTIVE OPRA Vendor Agreement.
  Flat $1,500/mo + per-user fees ($1.25 nonpro / $31.50 pro). Delayed data still needs the flat fee.
- Classify every user at signup (nonprofessional vs professional). Gate data at the data-access layer.

## Append-only (B-CMP-2)
`status_attestations` and `audit_log` are append-only. Never UPDATE/DELETE/TRUNCATE.
Correct mistakes forward with a new row + an audit entry.

When in doubt, invoke the compliance-auditor agent or run `/compliance`.
