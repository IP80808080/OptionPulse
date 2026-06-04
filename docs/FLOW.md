<div align="center">

# ▶️ FLOW — The Orchestrator (Talk to me)

> 🌸 **This is the ONE file you talk to.**
> You tell FLOW which **phase** you want; FLOW runs it, enforces [`BOUNDARIES`](./BOUNDARIES.md), does the code work, then **triggers the [`CONTROLLER`](./CONTROLLER.md)** to sync every child doc. You never touch the other docs by hand.

**Owns:** the lifecycle, current phase, trigger chain &nbsp;•&nbsp; **Version:** `1.0` &nbsp;•&nbsp; **Status:** 🟢 Active
**Current Phase:** `IL — Interim Launch (Layers 1+2)` &nbsp;•&nbsp; **Project Version:** `0.1.0` &nbsp;•&nbsp; **Iteration:** `ITER-001`

</div>

---

## 📚 Table of Contents

- [🗣️ How to Talk to FLOW](#️-how-to-talk-to-flow)
- [🧠 The Four Brains](#-the-four-brains)
- [⚡ The Trigger Chain](#-the-trigger-chain)
- [🧭 The Lifecycle (All Phases)](#-the-lifecycle-all-phases)
- [🗺️ Phase → Document Trigger Matrix](#️-phase--document-trigger-matrix)
- [📍 Current Position](#-current-position)
- [🚦 Gate Rules](#-gate-rules)

---

## 🗣️ How to Talk to FLOW

| Command | What it does |
|---------|--------------|
| `FLOW: status` | Report current phase, version, iteration, open blockers, next gate |
| `FLOW: next` | **Execute the next concrete step** (from [`PLAYBOOK`](./PLAYBOOK.md)) — does the work, branches, commits, pushes |
| `FLOW: enter <Pn>` | Begin a phase (checks entry criteria + boundaries first) |
| `FLOW: do <task>` | Ad-hoc work *within* the current phase (code + docs) |
| `FLOW: advance` | Attempt to exit current phase → run the gate → enter next |
| `FLOW: block <reason>` | Record a blocker (→ `PROBLEM_LOG`, halts advance) |
| `FLOW: rollback <Pn>` | Return to an earlier phase (records why in `DECISIONS` + `MEMORY`) |
| `FLOW: sync` | Force a doc-sync via `CONTROLLER` without changing phase |
| `FLOW: where` | Show the phase map and what's left to launch |

> 💡 **The command you'll use most is `FLOW: next`.** It reads [`PLAYBOOK`](./PLAYBOOK.md), executes the step, stages only the right files, commits, pushes, advances the pointer, and runs the invariant check.

---

## 🧠 The Four Brains

> ❌ **Critical mental model** — four brains, four axes. Don't conflate them.

| Brain | Axis | File |
|---|---|---|
| **FLOW** | *when / sequence* | this file |
| **CONTROLLER** | *consistency* | [`CONTROLLER.md`](./CONTROLLER.md) |
| **BOUNDARIES** | *limits* | [`BOUNDARIES.md`](./BOUNDARIES.md) |
| **PLAYBOOK** | *concrete steps* | [`PLAYBOOK.md`](./PLAYBOOK.md) |

---

## ⚡ The Trigger Chain

```text
You → FLOW (this file)
        │  1. check BOUNDARIES (refuse on 🔴 violation)
        │  2. do the work (schema/contracts first, then code)
        │  3. update docs the Phase→Document matrix names
        ▼
     CONTROLLER  → cascades child-doc updates, enforces one-fact-one-home
        ▼
     docs-sync.py → verifies INV-1..INV-12 (green required to push)
```

---

## 🧭 The Lifecycle (All Phases)

| Phase | Name | Exit Gate |
|---|---|---|
| **P0** | Licensing & Validation | OPRA agreement initiated **and** ≥1,000 newsletter subscribers |
| **P1** | Ingestion & Classifier | Sub-second classified flow internally, no drops, confidence labeled |
| **P2** | Enrichment & AI | Narratives 100% pass the advice-filter battery |
| **P3** | Delivery & Billing | Discord + Stripe + status-gating live in staging |
| **IL** | Interim Launch (Layers 1+2) | Layers 1+2 alerts live in staging with real data (no OPRA required) |
| **P4** | Launch | 🔴 OPRA license ACTIVE; first paying subs |
| **P5** | Scale | Break-even (~150–200 subs) crossed; stable under 0DTE spikes |

> See [`ROADMAP.md`](./ROADMAP.md) for the detailed phase plan and [`PLAYBOOK.md`](./PLAYBOOK.md) for the concrete steps.

---

## 🗺️ Phase → Document Trigger Matrix

| Phase action | Docs that MUST update |
|---|---|
| Enter/advance a phase | `FLOW`, `PROJECT`, `MEMORY`, `ROADMAP` |
| Make a decision | `DECISIONS` (ADR), `ARCHITECTURE` if structural |
| Ship a feature | `CHANGELOG` [Unreleased], `ARCHITECTURE` if structural |
| Open/close a problem | `PROBLEM_LOG`, `MEMORY` (on close) |
| Cut a release | `CHANGELOG`, `PROJECT`, `README`, `CONTROLLER`/`FLOW` headers |
| New domain term | `GLOSSARY` |

---

## 📍 Current Position

| Field | Value |
|---|---|
| Phase | **IL — Interim Launch (Layers 1+2)** |
| Version | `0.1.0` |
| Iteration | `ITER-001` |
| Next gate | Layers 1+2 alerts live in staging with real IBKR dark pool data |
| Critical path | OPRA Vendor Agreement (3–6 months) — PRB-001 open, blocks P4 Launch only |

---

## 🚦 Gate Rules

> ❌ **Hard gate (B-CMP-1)**
> FLOW will **never** advance into **P4 — Launch** unless the OPRA Vendor Agreement is **ACTIVE**. Showing real-time OPRA data to a paying user without it is illegal. No urgency overrides this.

- Never skip phases.
- An open **S1/S2** problem owned by the current phase blocks `advance`.
- Invariants (INV-1..INV-12) must be green to push or advance.

---

*FLOW v1.0. You only ever speak to FLOW.*
