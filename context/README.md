# context/ — OptionPulse Knowledge Base

> The three-layer reference store for OptionPulse. Everything a developer, AI agent, or new team member needs to understand the product, build it, run it, and stay compliant.

---

## Why this folder exists

The project has two documentation systems:
- `docs/` — the **governed docs OS** (FLOW, CONTROLLER, BOUNDARIES, PLAYBOOK — the four brains)
- `Wiki/` — the **original human-facing documents** (charter through runbook)

`context/` is the organized, canonical home for the human-facing layer. It feeds AI agents, onboards engineers, and serves as the reference that `docs/` governance can link back to without duplication.

---

## Layers

| Layer | Path | What lives here | Rule |
|---|---|---|---|
| **raw** | `context/raw/` | Verbatim copies of wiki — sync when wiki changes | Read-only baseline; compare against to detect drift |
| **wiki** | `context/wiki/` | Living knowledge base: strategy, compliance, ops | Update here when the guidance changes |
| **technical** | `context/technical/` | Implementation specs: data model, API, dev setup | Update here when the build changes |

---

## Reading order

### Starting the project
`CLAUDE.md` (operating manual) → `docs/FLOW.md` (lifecycle) → `wiki/00-PROJECT-CHARTER` → `wiki/01-ROADMAP-PHASES` → `wiki/03-INITIALIZATION-CHECKLIST` → `wiki/04-COMPLIANCE-PLAYBOOK`

### Building the product
`technical/02-DEV-ENVIRONMENT-SETUP` → `technical/06-DATA-MODEL` → `technical/05-API-SPEC` → `wiki/04-COMPLIANCE-PLAYBOOK`

### Operating it
`wiki/07-RUNBOOK` → `wiki/04-COMPLIANCE-PLAYBOOK`

---

## Relationship to the four-brain docs OS

| Question | Where to look |
|---|---|
| What phase are we in? What's next? | `docs/FLOW.md` |
| What are the hard limits? | `docs/BOUNDARIES.md` |
| What are the architecture decisions? | `docs/DECISIONS.md` |
| What is the product? Why does it exist? | `context/wiki/00-PROJECT-CHARTER.md` |
| What's the compliance obligation? | `context/wiki/04-COMPLIANCE-PLAYBOOK.md` |
| How do I run the stack? | `context/technical/02-DEV-ENVIRONMENT-SETUP.md` |

---

## The five things that matter most

| # | Truth |
|---|---|
| 1 | **Data is free** — NSE Bhavcopy (public domain) + Zerodha Kite API (free with account). No license wait, no $1,500/mo flat fee. |
| 2 | **Jugaad stack** — 5 broker APIs simultaneously + NSE hidden JSON APIs + YouTube/Telegram intel = ₹0 data cost |
| 3 | **Founder tier is god-mode** — you (the developer) get all 25 signals real-time forever free. Public gets paid (₹499-999/mo) or 7-day trial only. |
| 4 | **AI is descriptive, never directive** — SEBI (Investment Advisers) Regulations 2013 means crossing that line = unregistered adviser |
| 5 | **Backend before frontend** — Part 1 (P0→TRIAL) must be complete before any Part 2 (FE1/FE2/FE3) work begins (B-PLAN-1) |

---

*context/ v2.0 — India pivot (ITER-002, 2026-06-05). Supersedes v1.0 (US/OPRA, 2026-05-30).*
