<div align="center">

# 🎛️ CONTROLLER — Documentation Control Plane

> 🌸 **The keystone file.** It governs every other markdown document: what each is for, who owns it, when it must change, and how they stay in sync across every iteration.

**Owns:** the documentation system itself &nbsp;•&nbsp; **Version:** `1.0` &nbsp;•&nbsp; **Status:** 🟢 Active
**Project Version:** `0.2.0` &nbsp;•&nbsp; **Last Release:** `0.1.0` &nbsp;•&nbsp; **Iteration:** `ITER-002` &nbsp;•&nbsp; **Last Sync:** `2026-06-05`

</div>

---

## 📚 Table of Contents

- [🎯 Purpose](#-purpose)
- [🗂️ Document Registry](#️-document-registry)
- [🔑 Single-Source-of-Truth Map](#-single-source-of-truth-map)
- [🔗 Sync Invariants](#-sync-invariants)
- [⚡ Update-Trigger Matrix](#-update-trigger-matrix)
- [🏷️ Versioning & Iteration Scheme](#️-versioning--iteration-scheme)
- [📒 Controller Sync Log](#-controller-sync-log)

---

## 🎯 Purpose

> ℹ️ **What this file does**
> The CONTROLLER is the **orchestrator** of a docs-as-code system. It assigns every fact a single owning document, defines the invariants that must hold between documents, and prescribes the ritual to run on every change.

**Design principles:**
1. 🎯 **One fact, one home.** Every truth lives in exactly one document. Others *link*, never *copy*.
2. 🔗 **Invariants over discipline.** Consistency is enforced by checkable rules.
3. 🔁 **Ritual every iteration.** Each iteration runs the same protocol.
4. 🤖 **Machine-checkable.** `docs-sync.py` and an AI agent validate the invariants.
5. ♻️ **Living, not archival.** Stale docs are bugs.

> 🌸 **Relationship to FLOW**
> Humans talk to [`FLOW.md`](./FLOW.md). When a phase action changes anything, FLOW **triggers this CONTROLLER**, which cascades updates and verifies invariants. FLOW = *when*; CONTROLLER = *consistency*; [`BOUNDARIES`](./BOUNDARIES.md) = *limits*.

---

## 🗂️ Document Registry

### `docs/` — Machine-checked, CONTROLLER-owned (INV-1..INV-12 enforced)

| 📄 Document | 🎯 Single Responsibility | ⚡ Update Trigger |
|------------|--------------------------|-------------------|
| [`FLOW.md`](./FLOW.md) ⭐ | User entry point — lifecycle/phases; triggers controller | Phase action |
| [`PLAYBOOK.md`](./PLAYBOOK.md) | Step catalog + current-step pointer + git conventions | Step completes |
| [`CONTROLLER.md`](./CONTROLLER.md) | Govern the doc system & sync | Doc-process change |
| [`BLUEPRINT.md`](./BLUEPRINT.md) | The constitution / vision (full) | Vision/scope amend |
| [`BOUNDARIES.md`](./BOUNDARIES.md) | Enforceable hard limits (distilled) | Limit change (needs ADR) |
| [`README.md`](./README.md) | Front door, quick start | Setup/positioning change |
| [`PROJECT.md`](./PROJECT.md) | Scope, goals, status, stakeholders | Scope/status change |
| [`ARCHITECTURE.md`](./ARCHITECTURE.md) | System design (what & why) | Structural change |
| [`CLAUDE.md`](../CLAUDE.md) | AI-agent operating manual | Convention/tooling change |
| [`MEMORY.md`](./MEMORY.md) | Current-state snapshot + durable learnings | Any phase action / new learning |
| [`PROBLEM_LOG.md`](./PROBLEM_LOG.md) | Live tracker of issues/incidents/blockers | Issue opened/closed |
| [`CHANGELOG.md`](./CHANGELOG.md) | What shipped, per version | Any release |
| [`DECISIONS.md`](./DECISIONS.md) | Architecture Decision Records | Any significant decision |
| [`ROADMAP.md`](./ROADMAP.md) | Phases, milestones, sequencing (stub; detail in context/wiki) | Re-planning |
| [`LAUNCH_CHECKLIST.md`](./LAUNCH_CHECKLIST.md) | Paid-tier go-live sign-off gate (automated path + manual operational items) | PAID launch validation |
| [`GLOSSARY.md`](./GLOSSARY.md) | Ubiquitous language | New domain term |
| [`JUGAAD.md`](./JUGAAD.md) | Clever/unconventional data source guide — legal, free, jugaad stack | New data source or legal-risk change |
| [`FOUNDER_TIER.md`](./FOUNDER_TIER.md) | Founder Tier (Tier 0) personal god-mode specification — all 28 signals, 7 brokers, CLI terminal, backtest, Greeks | FOUNDER phase step or Tier-0 capability change |
| [`RUNBOOK.md`](./RUNBOOK.md) | Ops procedures summary (stub; detail in context/wiki) | Ops procedure change |
| [`CONTRIBUTING.md`](./CONTRIBUTING.md) | How to work in the repo without breaking the docs OS | Process change |

### `context/` — Governed by SSoT map and Update-Trigger Matrix below

`context/wiki/*.md` and `context/technical/*.md` are the living human-guidance and build-spec layers.
`context/raw/*.md` are immutable baseline snapshots — never edited.
These files are registered in the SSoT map; changes to them cascade per the Update-Trigger Matrix.

| 📄 Document | 🎯 Single Responsibility | ⚡ Update Trigger |
|------------|--------------------------|-------------------|
| [`context/wiki/00-PROJECT-CHARTER.md`](../context/wiki/00-PROJECT-CHARTER.md) | What/why/who narrative; scope detail | Vision/scope amend |
| [`context/wiki/01-ROADMAP-PHASES.md`](../context/wiki/01-ROADMAP-PHASES.md) | Roadmap detail — workstreams, gates, philosophy | Re-planning |
| [`context/wiki/03-INITIALIZATION-CHECKLIST.md`](../context/wiki/03-INITIALIZATION-CHECKLIST.md) | Day 0→30 ordered task list | Phase 0 process change |
| [`context/wiki/04-COMPLIANCE-PLAYBOOK.md`](../context/wiki/04-COMPLIANCE-PLAYBOOK.md) | SEBI IA/RA compliance + tier gating + AI advice-line | Compliance rule change |
| [`context/wiki/07-RUNBOOK.md`](../context/wiki/07-RUNBOOK.md) | Full ops procedures (deploy, rollback, feed-gap, incidents) | Ops procedure change |
| [`context/technical/02-DEV-ENVIRONMENT-SETUP.md`](../context/technical/02-DEV-ENVIRONMENT-SETUP.md) | Self-hosted docker-compose stack, env vars, ports | Stack change |
| [`context/technical/05-API-SPEC.md`](../context/technical/05-API-SPEC.md) | Whale-tier REST + WebSocket API contract | API change |
| [`context/technical/06-DATA-MODEL.md`](../context/technical/06-DATA-MODEL.md) | Postgres + ClickHouse + Valkey schemas | Schema change |

---

## 🔑 Single-Source-of-Truth Map

| Fact | Owning Document |
|---|---|
| Jugaad data source strategy & legal risk table | `JUGAAD.md` |
| Project version (SemVer) | `CHANGELOG.md` |
| Iteration id (ITER-NNN) | `CONTROLLER.md` |
| Current phase | `FLOW.md` |
| Current step | `PLAYBOOK.md` |
| Hard limits | `BOUNDARIES.md` |
| Decisions (ADRs) | `DECISIONS.md` |
| Open problems | `PROBLEM_LOG.md` |
| Domain terms | `GLOSSARY.md` |
| Roadmap phase (stub + gate table) | `ROADMAP.md` |
| Roadmap detail (workstreams, philosophy) | `context/wiki/01-ROADMAP-PHASES.md` |
| Compliance Playbook (SEBI IA/RA + AI advice-line) | `context/wiki/04-COMPLIANCE-PLAYBOOK.md` |
| Project Charter (what/why/who narrative) | `context/wiki/00-PROJECT-CHARTER.md` |
| Operations Runbook (full procedures) | `context/wiki/07-RUNBOOK.md` |
| Data Model (Postgres + ClickHouse + Valkey schemas) | `context/technical/06-DATA-MODEL.md` |
| Dev Environment Setup | `context/technical/02-DEV-ENVIRONMENT-SETUP.md` |
| API Specification | `context/technical/05-API-SPEC.md` |

---

## 🔗 Sync Invariants

> Checked by `python3 .claude/hooks/docs-sync.py`. Green required to push (enforced by `push-preflight`).

| ID | Invariant |
|---|---|
| INV-1 | Version in CHANGELOG matches every doc that references it |
| INV-2 | Iteration id consistent across PROJECT, MEMORY, FLOW |
| INV-3 | Every ADR referenced in ARCHITECTURE has a section in DECISIONS |
| INV-4 | Every PROBLEM_LOG entry has a valid status emoji |
| INV-5 | Problems resolved >2 iterations ago are digested into MEMORY |
| INV-6 | Roadmap phase reflected in README + PROJECT |
| INV-7 | Internal doc links resolve |
| INV-8 | Every BOLD-CAPS domain term is in GLOSSARY |
| INV-9 | Every docs/*.md is registered here |
| INV-10 | CHANGELOG has an [Unreleased] section |
| INV-11 | B-AI-1 (descriptive-only AI) present in BOUNDARIES |
| INV-12 | B-CMP-1 (SEBI IA/RA advice line) present in BOUNDARIES |

---

## ⚡ Update-Trigger Matrix

| Change type | Cascade to |
|---|---|
| Decision | `DECISIONS` → `ARCHITECTURE` (if structural) → `MEMORY` |
| Feature | `CHANGELOG` → `ARCHITECTURE` (if structural) |
| Fix/incident | `PROBLEM_LOG` → `MEMORY` (on close) |
| Scope change | `PROJECT` → `BOUNDARIES` (if a limit) via ADR |
| Release | `CHANGELOG` → `PROJECT` → `README` → header versions |
| Phase action | `FLOW` → `PROJECT` → `MEMORY` → `ROADMAP` → `context/wiki/01-ROADMAP-PHASES.md` |
| Compliance rule change | `context/wiki/04-COMPLIANCE-PLAYBOOK.md` → `BOUNDARIES` (if a hard limit) → `DECISIONS` (ADR) |
| Schema change | `context/technical/06-DATA-MODEL.md` → `ARCHITECTURE` (if structural) |
| Ops procedure change | `context/wiki/07-RUNBOOK.md` → `RUNBOOK` (update stub summary) |

---

## 🏷️ Versioning & Iteration Scheme

- **SemVer** owned by `CHANGELOG.md`. Bump at `/release` only.
- **Iteration** `ITER-NNN` owned here; increments each planning cycle.
- Headers in FLOW/CONTROLLER carry the current version + iteration (kept in sync by INV-1/INV-2).

---

## 📒 Controller Sync Log

| Date | Iteration | What closed | Invariants |
|---|---|---|---|
| 2026-05-30 | ITER-001 | Initial docs OS scaffolded | ✅ green |
| 2026-06-13 | ITER-002 | P2 — Enrichment & AI closed; P3 — Delivery & Billing entered (phase-gatekeeper ADVANCE, PR #42 merged, main b6f3366); FLOW, PLAYBOOK, PROJECT, ROADMAP, MEMORY updated | ✅ green |
| 2026-06-16 | ITER-002 | FE1 — Web Dashboard phase entered (phase-gatekeeper ADVANCE, commit 57fd708); `/flow-forge` expanded FE1 into 6 sub-steps FE1.1–FE1.6 (ADR-0025 Accepted — Next.js App Router SSR + Authentik BFF + SSE); DECISIONS, PLAYBOOK, CHANGELOG, ARCHITECTURE, MEMORY, CONTROLLER updated | ✅ green |
| 2026-06-16 | ITER-002 | FE1.3 — `web/` Next.js 16 scaffold + SEO/AEO/GEO surface (SSR landing, JSON-LD, sitemap/robots/llms.txt) + B-AI-1 frontend copy gate (vitest) + the separate Node CI job `.gitea/workflows/frontend.yml` (path-filtered to `web/**`, independent of ci.yml — registered here). FE1.1/FE1.2 backend glue done; FE1.3 is the first FRONTEND step. CHANGELOG, ARCHITECTURE, CLAUDE.md, GLOSSARY (JSON-LD), CONTROLLER, MEMORY updated | ✅ green |
| 2026-06-16 | ITER-002 | FE2 — PDF Reports build-complete (FE2.1 #65 + FE2.2 #66 + FE2.3 #67, WeasyPrint ADR-0026) → FE2→FE3 phase ADVANCE (phase-gatekeeper, PR #68, main ce96b64); FLOW, PROJECT, ROADMAP, PLAYBOOK, MEMORY updated | ✅ green |
| 2026-06-17 | ITER-002 | FE3 — Alert Management UI forged: `/flow-forge` expanded the FE3.1 stub into 4 steps FE3.1–FE3.4 (ADR-0027 Accepted — BFF-proxied authenticated mutation pattern over subscriber-owned `user_filters`, builds on ADR-0025); DECISIONS, PLAYBOOK, CHANGELOG, ARCHITECTURE, CONTROLLER, MEMORY updated. No DB migration | ✅ green |

---

*CONTROLLER v1.0. One fact, one home.*
