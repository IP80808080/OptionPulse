---
description: Run the OptionPulse compliance audit (advice-filter, SEBI, gating, append-only)
allowed-tools: Read, Grep, Glob, Bash
---
Run a compliance audit by invoking the **compliance-auditor** agent.
1. Read `context/wiki/04-COMPLIANCE-PLAYBOOK.md` and `docs/BOUNDARIES.md`.
2. Verify:
   - advice-filter active + adversarial battery in CI (B-AI-1);
   - subscriber-tier gating FOUNDER/PAID/TRIAL at data-access layer (B-CMP-3);
   - append-only `status_attestations`/`audit_log` (B-CMP-2);
   - PRB-002 (NSE ToS) + PRB-003 (Kite ToS) status — note OPEN/RESOLVED;
   - `legal/TOS.md` frames product as data not advice (B-CMP-1).
3. Output a scorecard: each item PASS / FAIL / UNVERIFIED with evidence and fix.
Never report compliant on an UNVERIFIED item.
