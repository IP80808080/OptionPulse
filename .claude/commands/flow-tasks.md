---
description: Full task board — every phase, step, and subtask with live status (Done / Next / Pending / Blocked) in table format
allowed-tools: Read, Grep, Bash
---
Generate the full OptionPulse task board from live PLAYBOOK and PROBLEM_LOG data.

## Algorithm

1. READ `docs/PLAYBOOK.md` — parse every phase section and every step entry (title + branch).
2. READ `docs/PROBLEM_LOG.md` — collect all open problems (🔴 Open / 🟡 In-Progress) and their IDs.
3. Determine each step's status using these rules (in priority order):
   - **✅ Done** — heading contains `✅ Done` OR step appears in the Historical Completed table.
   - **⏳ Next** — matches the `Current Step` field in PLAYBOOK's Current Position table.
   - **🚫 Blocked** — step or phase has an unresolved S1/S2 problem that directly gates it (PAID blocked by PRB-002/003/004/005; FE blocked by B-PLAN-1).
   - **🔲 Pending** — everything else.
4. Output ONLY the tables below — no prose before or after.

## Output format

---

## OptionPulse — Full Task & Subtask Status

### Historical Completed Steps (ITER-001 Foundation)
| Step | Title | Status |
|---|---|:---:|
(one row per historical step)

---

### Phase P0 — Foundation & Jugaad Stack
| Step | Title | Branch | Status |
|---|---|---|:---:|
(one row per P0.x step with branch from PLAYBOOK)

**P0 Exit Gate:** (copy from FLOW.md lifecycle table)

---

### Phase P1 — Ingestion & Full Classifier
| Step | Title | Branch | Status |
|---|---|---|:---:|

**P1 Exit Gate:** ...

---

### Phase P2 — Enrichment & AI
| Step | Title | Branch | Status |
|---|---|---|:---:|

**P2 Exit Gate:** ...

---

### Phase P3 — Delivery & Billing
| Step | Title | Branch | Status |
|---|---|---|:---:|

**P3 Exit Gate:** ...

---

### Phase FOUNDER — Personal Terminal + Backtest
| Step | Title | Branch | Status |
|---|---|---|:---:|

**FOUNDER Exit Gate:** ...

---

### Phase PAID — Public Paid Tier Launch
| Step | Title | Branch | Status | Blockers |
|---|---|---|:---:|---|
(include Blockers column — list open PRB IDs)

**PAID Exit Gate:** ...

---

### Phase TRIAL — Public Free Trial Launch
| Step | Title | Branch | Status |
|---|---|---|:---:|

**TRIAL Exit Gate:** ...

---

### Part 2 — Frontend (Hard Blocked: B-PLAN-1)
| Step | Title | Status |
|---|---|:---:|
(FE1.1, FE2.1, FE3.1 — always 🚫 Blocked until TRIAL is fully Done)

> Frontend unlocks only after TRIAL phase is fully complete and the conversion funnel is instrumented (ADR-0011).

---

### Summary
| Phase | Total Steps | Done | Next | Pending | Blocked |
|---|:---:|:---:|:---:|:---:|:---:|
(one row per phase + a **Total** row)

## Status emoji key
- ✅ Done
- ⏳ Next (exactly one step at a time)
- 🔲 Pending
- 🚫 Blocked
