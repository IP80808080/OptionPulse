<div align="center">

# FLOW — The Orchestrator (Talk to me)

> **This is the ONE file you talk to.**
> You tell FLOW which **phase** you want; FLOW runs it, enforces [`BOUNDARIES`](./BOUNDARIES.md), does the code work, then **triggers the [`CONTROLLER`](./CONTROLLER.md)** to sync every child doc. You never touch the other docs by hand.

**Owns:** the lifecycle, current phase, trigger chain &nbsp;•&nbsp; **Version:** `3.1` &nbsp;•&nbsp; **Status:** Active
**Current Phase:** `Scale (P5)` &nbsp;•&nbsp; **Project Version:** `0.2.0` &nbsp;•&nbsp; **Last Release:** `0.1.0` &nbsp;•&nbsp; **Iteration:** `ITER-002` &nbsp;•&nbsp; **Plan:** `ADR-0020`

</div>

---

## Table of Contents

- [How to Talk to FLOW](#how-to-talk-to-flow)
- [The Four Brains](#the-four-brains)
- [The Three-Tier System](#the-three-tier-system)
- [The Jugaad Stack](#the-jugaad-stack)
- [The Trigger Chain](#the-trigger-chain)
- [The Lifecycle (All Phases)](#the-lifecycle-all-phases)
- [Phase to Document Trigger Matrix](#phase-to-document-trigger-matrix)
- [Current Position](#current-position)
- [Gate Rules](#gate-rules)

---

## How to Talk to FLOW

| Command | What it does |
|---------|--------------|
| `FLOW: status` | Report current phase, version, iteration, open blockers, next gate |
| `FLOW: next` | **Execute the next concrete step** (from [`PLAYBOOK`](./PLAYBOOK.md)) — does the work, branches, commits, pushes |
| `FLOW: enter <Pn>` | Begin a phase (checks entry criteria + boundaries first) |
| `FLOW: do <task>` | Ad-hoc work *within* the current phase (code + docs) |
| `FLOW: advance` | Attempt to exit current phase — run the gate — enter next |
| `FLOW: block <reason>` | Record a blocker (to `PROBLEM_LOG`, halts advance) |
| `FLOW: rollback <Pn>` | Return to an earlier phase (records why in `DECISIONS` + `MEMORY`) |
| `FLOW: sync` | Force a doc-sync via `CONTROLLER` without changing phase |
| `FLOW: where` | Show the phase map and what's left to launch |

> **The command you'll use most is `FLOW: next`.** It reads [`PLAYBOOK`](./PLAYBOOK.md), executes the step, stages only the right files, commits, pushes, advances the pointer, and runs the invariant check.

---

## The Four Brains

> **Critical mental model** — four brains, four axes. Do not conflate them.

| Brain | Axis | File |
|---|---|---|
| **FLOW** | *when / sequence* | this file |
| **CONTROLLER** | *consistency* | [`CONTROLLER.md`](./CONTROLLER.md) |
| **BOUNDARIES** | *limits* | [`BOUNDARIES.md`](./BOUNDARIES.md) |
| **PLAYBOOK** | *concrete steps* | [`PLAYBOOK.md`](./PLAYBOOK.md) |

---

## The Three-Tier System

> **Old concept "Free Tier" is retired.** Replaced by the three-tier model below.

| Tier | Name | Who | Power | Revenue |
|---|---|---|---|---|
| **TIER 0** | FOUNDER | You (solo developer) | God mode — real-time everything, all 7 broker APIs, all 25 signal types, personal WhatsApp + Telegram + desktop notifications, live CLI dashboard | Free — you own the code |
| **TIER 1** | PUBLIC PAID | Paying subscribers | Near-real-time (15-min delay on options data), single broker feed, core signals, email + Telegram channel, limited custom filters | ₹499–999/month |
| **TIER 2** | PUBLIC FREE TRIAL | Trial funnel | EOD signals only (Bhavcopy-based, 6pm IST digest), Nifty 50 + Bank Nifty only, top 3 signals per day, email only, no custom filters | 7 days ONLY — then hard paywall |

**TIER 0 signal access:** All 25 signal types — OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT.

**TIER 1 core signals:** OI_SPIKE, PCR_EXTREME, BLOCK_DEAL, BULK_DEAL, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, FII_CAPITULATION, FII_ACCUMULATION — 8 signals only.

**TIER 2 EOD signals:** OI_SPIKE (EOD Bhavcopy-based), BULK_DEAL — Nifty 50 + Bank Nifty only, top 3 per day.

---

## The Jugaad Stack

> Legal, unconventional, free. See [`JUGAAD.md`](./JUGAAD.md) for the full guide.

| Source | Tier | Method |
|---|---|---|
| Zerodha Kite Connect (WebSocket + REST) | T0 + T1 | Primary live F&O feed; 3000 instruments |
| Upstox API v2 | T0 | Failover #1; 200 instruments per connection |
| Dhan API | T0 | Failover #2; persistent token (no daily re-login) |
| Fyers API | T0 | Failover #3 |
| Angel One SmartAPI | T0 | Failover #4 |
| Shoonya (Finvasia) | T0 | Failover #5; zero brokerage F&O; 500+ WebSocket instruments; MCX support |
| Alice Blue ANT API | T0 | Failover #6; unlimited WebSocket instruments; broadest instrument coverage |
| MCX Commodity F&O (via Kite/Shoonya) | T0 | Crude oil, gold, silver, natural gas futures — commodity F&O correlation signals |
| BSE Hidden JSON APIs | T0 | BSE equivalent of NSE APIs — bulk deals, insider data, corporate actions |
| NSE Hidden JSON APIs | T0 | Option chain, FII/DII, PCR, VIX, market status — no auth, session cookie required, 1 req/3 min per endpoint |
| NSE Bhavcopy (daily CSV) | T0 + T1 + T2 | EOD price, OI, volume, delivery % — public domain |
| NSE/BSE Bulk & Block Deals | T0 + T1 + T2 | Public download, free |
| YouTube Transcript API | T0 | ET Now, Zee Business, CNBC-TV18, Bloomberg Quint — MIT library |
| Telegram Public Channels | T0 | Telethon — reading PUBLIC channels only (legal) |
| Reddit (PRAW) | T0 | r/IndianStreetBets, r/DalalStreetTalks |
| Multi-key free API stacking | T0 | Alpha Vantage, Twelve Data, Finnhub — 3 keys each = 3× rate limit |
| POSOCO, IMD, MarineTraffic, NPCI UPI | T0 | Alternative macro/sentiment data |

---

## The Trigger Chain

```text
You → FLOW (this file)
        │  1. check BOUNDARIES (refuse on hard violation)
        │  2. do the work (schema/contracts first, then code)
        │  3. update docs the Phase→Document matrix names
        ▼
     CONTROLLER  → cascades child-doc updates, enforces one-fact-one-home
        ▼
     docs-sync.py → verifies INV-1..INV-12 (green required to push)
```

---

## The Lifecycle (All Phases)

### Part 1 — Backend (complete this before any frontend work)

| Phase | Name | Exit Gate |
|---|---|---|
| **P0** | Foundation & Jugaad Stack | All 7 broker APIs running and health-checked; NSE hidden JSON API layer live (option chain + FII/DII + VIX); Bhavcopy daily ingest pipeline running; personal alerts reaching founder's WhatsApp and Telegram bot |
| **P1** | Ingestion & Full Classifier | All 25 signal types firing on real data; GEX + Max Pain live; YouTube transcript intelligence integrated; Telegram public channel monitoring live; alternative data (POSOCO, NPCI UPI) integrated |
| **P2** | Enrichment & AI | Full context enrichment per signal (India VIX, FII/DII, PCR, IV percentile, sector context); SEBI-safe AI narratives 100% pass advice-filter battery; confidence scoring live |
| **P3** | Delivery & Billing | 3-tier delivery routing working (TIER 0 real-time, TIER 1 near-real-time, TIER 2 EOD); Razorpay billing live in staging; Listmonk email sending; subscriber gating enforced per tier |
| **FOUNDER** | Personal Terminal | Founder CLI dashboard live (real-time F&O flow, all 25 signals, multi-broker status); backtest engine working; pre-market daily brief running at 08:00 IST; personal WhatsApp + Telegram bot delivering real-time alerts |
| **PAID** | Public Paid Tier (built) | **Build-complete (ADR-0024):** PAID.1 15-min delay pipeline + confidence gate + daily cap, PAID.2 custom filter builder, PAID.3 launch-validation e2e + load harness + checklist — all Done, CI green, no open S1/S2. *Commercial go-live* (3 real paying subscribers, 15-min delivery, Razorpay in production) is a separate, non-blocking milestone tracked in [`LAUNCH_CHECKLIST.md`](./LAUNCH_CHECKLIST.md) — it does NOT block advancing or building the next phase. |
| **TRIAL** | Public Free Trial (built) | **Build-complete (ADR-0024):** trial onboarding flow, conversion engine, and conversion analytics built + tested; the 7-day hard gate is DB-enforced (account disabled day 7, conversion email day 6). *Commercial go-live* (live trial signups, measurable trial→paid funnel) is tracked in [`LAUNCH_CHECKLIST.md`](./LAUNCH_CHECKLIST.md), non-blocking. |

### Part 2 — Frontend (starts ONLY after PAID exit gate confirmed)

| Phase | Name | Exit Gate |
|---|---|---|
| **FE1** | Web Dashboard | Live F&O flow visualization dashboard; connects to backend API; displays real-time and historical signals per tier access level |
| **FE2** | PDF Reports | Automated PDF signal report generation; daily/weekly reports available via web UI |
| **FE3** | Alert Management UI | Web UI for filter and preference management; TIER 1 subscribers can configure and manage their own filters |

### Scale

| Phase | Name | Exit Gate |
|---|---|---|
| **P5** | Scale | Break-even (~100 paid subs) crossed; system stable under weekly expiry volume spikes (Bank Nifty Thursday, Nifty Thursday); TRIAL→PAID conversion rate > 15% |

> See [`ROADMAP.md`](./ROADMAP.md) for the detailed phase plan and [`PLAYBOOK.md`](./PLAYBOOK.md) for the concrete steps.

---

## Phase to Document Trigger Matrix

| Phase action | Docs that MUST update |
|---|---|
| Enter/advance a phase | `FLOW`, `PROJECT`, `MEMORY`, `ROADMAP` |
| Make a decision | `DECISIONS` (ADR), `ARCHITECTURE` if structural |
| Ship a feature | `CHANGELOG` [Unreleased], `ARCHITECTURE` if structural |
| Open/close a problem | `PROBLEM_LOG`, `MEMORY` (on close) |
| Cut a release | `CHANGELOG`, `PROJECT`, `README`, `CONTROLLER`/`FLOW` headers |
| New domain term | `GLOSSARY` |
| New data source | `JUGAAD.md`, `ARCHITECTURE` if structural |
| Tier access rule change | `BOUNDARIES`, `PLAYBOOK`, ADR in `DECISIONS` |

---

## Current Position

| Field | Value |
|---|---|
| Phase | **Scale (P5)** (Part 2 — Frontend, final phase; entered 2026-06-17 — FE3 exit gate PASSED, phase-gatekeeper ADVANCE [FE3.1–FE3.4 all Done PRs #70–#73, frontend CI green 15/15, docs synced, no open S1/S2]. Part 1 Backend P0→TRIAL + FE1 + FE2 + FE3 all build-complete) |
| Version | `0.2.0` |
| Iteration | `ITER-002` |
| Current Step | **P5.H1** — Compliance-critical hardening (first step of the money-core-first production execution order, ADR-0038). The P5 step catalog was forged 2026-06-18 and upgraded to production grade (ADR-0038): Harden P5.H1 → P5.H5 → P5.H2-rest → P5.H4 → Edge P5.G1 → P5.G2 → P5.G6 → P5.G5 → Platform P5.G3 → P5.G4 → P5.G7 → Frontend P5.F1–F8 → Validate P5.G8 → Run-path P5.1–3 → P5.4 → Cockpit P5.5–10 → Capstone P5.11. See [`PLAYBOOK.md`](./PLAYBOOK.md) §"P5 — Money-Core Production Execution Order" for the full step table. **Landed (commit 38d04b8, feat/p5-h2-engine):** versioned `[confidence]` in `thresholds.toml` (single source of truth for Rust classifier + Python ConfidenceEngine + backtest); BUG-24 fixed (FII alignment now computed from signal direction + live flow); BUG-25 fixed (PCR very-extreme band read from config). |
| Next Gate | **Scale (P5) exit (final):** break-even (~100 paid subscribers) crossed; system stable under weekly-expiry volume spikes; TRIAL→PAID conversion > target; SLA maintained at scale. This is the terminal phase of the current plan (ADR-0020). |
| Market | India — NSE (primary), BSE (secondary) |
| Instruments | NSE F&O: Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, stock F&O |
| Data Sources | Zerodha Kite Connect API (live, primary); Upstox + Dhan + Fyers + Angel One + Shoonya + Alice Blue (failovers); NSE hidden JSON APIs (option chain, FII/DII, PCR, VIX); NSE Bhavcopy (EOD, public domain); NSE/BSE bulk/block deals |
| Compliance | SEBI — descriptive-only AI (B-AI-1, 30-case CI battery added P0.8); subscriber gating per tier (B-CMP-3); no standing credentials (B-SEC-1); broker ToS audit complete (ADR-0021); **all redistribution-ToS blockers cleared 2026-06-15 (ADR-0023 — paid source allowlist: Kite + Bhavcopy only); PRB-002/003/004/005/006 all closed** |
| Prior Pivot | ITER-001 was US market (OPRA). Superseded by ADR-0008, ADR-0009, ADR-0010. |

---

## Gate Rules

> **Hard gate (B-PLAN-1)**
> FLOW will **never** advance into **FE1, FE2, or FE3** (Part 2 — Frontend) until **Part 1 backend is functionally complete** — every backend phase P0 through TRIAL built and tested (per BOUNDARIES B-PLAN-1). No frontend work while the backend is incomplete. No urgency overrides this. (Per ADR-0024, "complete" means built + tested, not commercially launched.)

> **Hard gate (B-AI-1)**
> AI narratives must be **descriptive only, never directive**. No predictions, no advice, no "bullish/bearish/smart money/target/should." A deterministic advice-filter enforces this at the output layer. Applies across all three tiers.

> **Hard gate (B-CMP-3)**
> Append-only compliance tables (`status_attestations`, `audit_log`) — never UPDATE, DELETE, or TRUNCATE. Correct forward only.

> **Hard gate (TRIAL phase)**
> TRIAL tier is a 7-day hard gate. At day 7 the account is disabled automatically. At day 6 a conversion email fires. There is no extension path without payment. The 7-day limit is enforced at the database layer, not just the application layer.

> **Hard gate (FOUNDER tier)**
> TIER 0 is a single-seat tier. It is the developer's personal account. It cannot be sold, assigned, or replicated for external users. External users are always TIER 1 or TIER 2.

- Never skip phases.
- **Exit gates verify BUILD-completeness, not commercial launch (ADR-0024):** a phase advances when its steps are Done, CI is green, docs are synced, and no S1/S2 problem is open — *not* when it has paying customers. Commercial go-live (real subscribers, revenue, live monitoring) is a separate, non-blocking milestone in [`LAUNCH_CHECKLIST.md`](./LAUNCH_CHECKLIST.md).
- An open S1/S2 problem owned by the current phase blocks `advance`.
- Invariants (INV-1..INV-12) must be green to push or advance.
- FOUNDER phase is built before any public tier is built.
- PAID is built before TRIAL (build the revenue path before the funnel).
- All Part 2 (frontend) work is blocked until Part 1 backend (P0→TRIAL) is functionally complete.

---

*FLOW v3.0. ITER-002. India pivot. God-tier 3-tier system. You only ever speak to FLOW.*
