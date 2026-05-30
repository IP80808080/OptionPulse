# 📚 context/wiki/ — Project Knowledge Base

> Strategy, compliance, operations, and process docs. The human-facing layer of OptionPulse.

---

## Document Map

| # | Document | What it's for | Read when |
|---|---|---|---|
| 00 | [Project Charter](./00-PROJECT-CHARTER.md) | The "WH questions" — what/why/who/scope/success | **Start here** |
| 01 | [Roadmap & Phases](./01-ROADMAP-PHASES.md) | Gated phases 0→5 with exit criteria and workstreams | Planning the build |
| 03 | [Initialization Checklist](./03-INITIALIZATION-CHECKLIST.md) | Day 0→30 ordered tasks | First month |
| 04 | [Compliance Playbook](./04-COMPLIANCE-PLAYBOOK.md) | OPRA + subscriber-status + AI advice-line | **Existential — read early** |
| 07 | [Operations Runbook](./07-RUNBOOK.md) | Deploy, rollback, recovery, incidents | Running it |

> **Technical specifications** (dev setup, data model, API spec) are in [`../technical/`](../technical/README.md).

---

## Suggested Reading Order

### Starting the project
`00 Charter` → `01 Roadmap` → `03 Init Checklist` → `04 Compliance`

### Operating it
`07 Runbook` → `04 Compliance`

---

## Relationship to the governed docs OS

These wiki documents are the **human-readable, narrative layer**. They provide the full context, rationale, and operational detail. The `docs/` directory contains the **governed, machine-checked layer** (FLOW, CONTROLLER, BOUNDARIES, PLAYBOOK).

| This wiki doc | Governed counterpart in docs/ |
|---|---|
| `00-PROJECT-CHARTER.md` | `docs/PROJECT.md` (scope/status), `docs/BLUEPRINT.md` (vision) |
| `01-ROADMAP-PHASES.md` | `docs/ROADMAP.md` (phase facts) |
| `04-COMPLIANCE-PLAYBOOK.md` | `docs/BOUNDARIES.md` (enforceable limits), `docs/DECISIONS.md` (ADRs) |
| `07-RUNBOOK.md` | `docs/RUNBOOK.md` (governed stub) |

When a fact is in both, **`docs/` is the single source of truth for that fact**. This wiki provides the full narrative; `docs/` owns the checkable assertion.

---

## The two existential risks (read `04-COMPLIANCE-PLAYBOOK.md` for full detail)

| Risk | Hard boundary |
|---|---|
| Showing real-time OPRA data to paying users before the Vendor Agreement is ACTIVE | B-CMP-1 — legal hard stop |
| AI narrative reading as investment advice | B-AI-1 — regulatory hard stop |

---

*context/wiki/ — living knowledge base. Keep in sync with `docs/` on every phase action.*
