---
description: Run the OptionPulse compliance audit (advice-filter, OPRA, gating, append-only)
allowed-tools: Read, Grep, Glob, Bash
---
Run a compliance audit by invoking the **compliance-auditor** agent.
1. Read `context/wiki/04-COMPLIANCE-PLAYBOOK.md` and `docs/BOUNDARIES.md`.
2. Verify: advice-filter active + adversarial battery in CI (B-AI-1); subscriber-status gating (B-CMP-3);
   append-only `status_attestations`/`audit_log` (B-CMP-2); monthly OPRA fee reconciliation; license status (B-CMP-1).
3. Output a scorecard: each item PASS / FAIL / UNVERIFIED with evidence and fix.
Never report "compliant" on an UNVERIFIED item.
