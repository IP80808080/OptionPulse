# CONTRIBUTING

> How to work in this repo without breaking the docs operating system.

1. **Talk to FLOW**, not the docs directly: `FLOW: next`.
2. **One commit per step**; stage only the step's files; never `git add .`, never `--no-verify`.
3. **Run `/doctor`** before pushing (push-preflight blocks on drift).
   **`context/` is the knowledge base** (charter, compliance playbook, runbook, data model, API spec). See [`context/README.md`](../context/README.md). When human-guidance or spec docs change, update them in `context/wiki/` or `context/technical/` — not in `docs/`.
4. **Decisions → `/adr`**; problems → `/problem`; shipped things → `/changelog`.
5. **Before risky work** → `boundary-guardian`; **before a migration** → `migration-reviewer`; **before launch/monthly** → `/compliance`.
6. **New domain term** → add to GLOSSARY (INV-8). **New doc** → register in CONTROLLER (INV-9).
7. **New signal type** → add to GLOSSARY (INV-8) and register in DECISIONS.md (ADR).
8. **Multi-broker adapter** → update `registry.py` DATA_VENDOR routing; never remove an existing adapter. Seven brokers are registered: Kite (primary), Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue.
9. **Never** mutate append-only tables (`status_attestations`, `audit_log`), disable the advice filter, or serve real-time data to TRIAL tier (EOD only — B-CMP-3).
10. **Never serve options data without tier gating** (B-CMP-3). Free/TRIAL tiers receive EOD signals only; real-time is PAID and FOUNDER only.
11. **Never add frontend code before PAID phase is complete** (B-PLAN-1). FE1/FE2/FE3 start only after the PAID exit gate is passed.
12. **SEBI compliance** (not OPRA): all AI narratives are descriptive-only (B-AI-1); no prediction, no advice, no "bullish/bearish/target/should". The advice-filter enforces this deterministically.
