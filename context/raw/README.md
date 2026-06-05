# 📦 context/raw/ — Verbatim Baseline Snapshots

> Immutable copies of the Wiki source files as originally authored. Never edit these.

---

## Purpose

`raw/` is the **before** state — the verbatim content of `Wiki/` as it existed on 2026-05-30, before the multi-brain sync work began. It serves as:

1. A baseline for diffing against `context/wiki/` and `context/technical/` to see what changed and why.
2. A reference if something gets accidentally overwritten in the working layers.
3. A paper trail of the original design intent.

---

## Files

| File | Original source | Content |
|---|---|---|
| `00-PROJECT-CHARTER.md` | `Wiki/00-PROJECT-CHARTER.md` | Full project charter — what/why/who/scope/success |
| `01-ROADMAP-PHASES.md` | `Wiki/01-ROADMAP-PHASES.md` | Phase 0→5 with exit gates and workstreams |
| `02-DEV-ENVIRONMENT-SETUP.md` | `Wiki/02-DEV-ENVIRONMENT-SETUP.md` | Full docker-compose stack, env vars, service ports |
| `03-INITIALIZATION-CHECKLIST.md` | `Wiki/03-INITIALIZATION-CHECKLIST.md` | Day 0→30 ordered task list |
| `04-COMPLIANCE-PLAYBOOK.md` | `Wiki/04-COMPLIANCE-PLAYBOOK.md` | SEBI IA/RA compliance + tier gating + AI advice-line guard rail |
| `05-API-SPEC.md` | `Wiki/05-API-SPEC.md` | Whale-tier REST + WebSocket spec |
| `06-DATA-MODEL.md` | `Wiki/06-DATA-MODEL.md` | Postgres + ClickHouse + Valkey schemas |
| `07-RUNBOOK.md` | `Wiki/07-RUNBOOK.md` | Deploy, rollback, feed-gap, incidents |

---

## Known issues in this raw snapshot

These issues were identified in the sync audit and exist in the raw files. They are preserved here as-is. Fixes are in `context/wiki/` and `context/technical/`.

| Issue | File | Detail |
|---|---|---|
| Missing cross-reference to docs/ governance | All files | Raw docs don't reference FLOW/CONTROLLER/BOUNDARIES |
| `Keycloak/Authentik` vs `Authentik` | `01-ROADMAP-PHASES.md` | Phase 3 lists both; `docs/ARCHITECTURE.md` says only Authentik |
| `BIGGENERATED` typo | `06-DATA-MODEL.md` | Should be `BIGINT GENERATED` — noted in the file itself |

---

> **Rule: never edit files in raw/.** If the originals change, copy the new version here with a dated suffix (e.g. `04-COMPLIANCE-PLAYBOOK.md.2026-06-15`) to preserve history.
