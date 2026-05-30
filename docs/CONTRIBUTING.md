# 🤝 CONTRIBUTING

> How to work in this repo without breaking the docs operating system.

1. **Talk to FLOW**, not the docs directly: `FLOW: next`.
2. **One commit per step**; stage only the step's files; never `git add .`, never `--no-verify`.
3. **Run `/doctor`** before pushing (push-preflight blocks on drift).
   **`context/` is the knowledge base** (charter, compliance playbook, runbook, data model, API spec). See [`context/README.md`](../context/README.md). When human-guidance or spec docs change, update them in `context/wiki/` or `context/technical/` — not in `docs/`.
4. **Decisions → `/adr`**; problems → `/problem`; shipped things → `/changelog`.
5. **Before risky work** → `boundary-guardian`; **before a migration** → `migration-reviewer`; **before launch/monthly** → `/compliance`.
6. **New domain term** → add to GLOSSARY (INV-8). **New doc** → register in CONTROLLER (INV-9).
7. **Never** mutate append-only tables, disable the advice filter, or show real-time OPRA data pre-license.
