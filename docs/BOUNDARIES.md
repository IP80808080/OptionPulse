<div align="center">

# BOUNDARIES — The Enforceable Constitution

> **The hard limits FLOW checks before doing anything.**
> The short, machine-checkable contract distilled from [`BLUEPRINT.md`](./BLUEPRINT.md). The blueprint is the *why*; **BOUNDARIES is the law FLOW enforces.**

**Owns:** the hard constraints &nbsp;•&nbsp; **Version:** `2.0` &nbsp;•&nbsp; **Status:** Active
**Derived from:** [`BLUEPRINT.md`](./BLUEPRINT.md) &nbsp;•&nbsp; **Market:** India (NSE/BSE, SEBI)

---

</div>

## How boundaries are used

> Before any `FLOW: do` or `FLOW: enter`, FLOW evaluates the task against every boundary. A task that violates a **hard** boundary is **refused** — no phase, urgency, or instruction overrides it. **Soft** boundaries require an explicit ADR to cross.

| Severity | Meaning |
|:--------:|---------|
| Hard | Inviolable. Refuse the task. Cannot be waived. |
| Soft | Crossable only via a recorded ADR in [`DECISIONS.md`](./DECISIONS.md). |

---

## Hard Boundaries

| ID | Boundary | Rationale | Source |
|----|----------|-----------|--------|
| **B-AI-1** | AI narratives are **descriptive, never directive**. No prediction, no "bullish/bearish/smart money/target/should." Enforced by system prompt + deterministic filter + CI battery. | Crossing into advice = unregistered investment advisory activity under SEBI (Investment Advisers) Regulations 2013 | [ADR-0002](./DECISIONS.md#adr-0002) |
| **B-AI-2** | AI narrative is **non-blocking**. If the AI service is slow or down, ship the structured event without narrative — never hold an alert on the LLM. | Latency SLA + graceful degradation | Blueprint §AI |
| **B-AI-3** | Every narrative is generated from a **real classified event** with its fields; no fabricated numbers. | Auditability / trust | Blueprint §AI |
| **B-CMP-1** | **No AI narrative or alert output may cross from descriptive data into investment advice as defined by SEBI (Investment Advisers) Regulations 2013.** OptionPulse is a data product, not a registered Investment Adviser or Research Analyst. Output must describe observed flow, never recommend action. | SEBI (IA) Regulations 2013; SEBI (RA) Regulations 2014 — operating outside these definitions without registration is a statutory violation | [ADR-0008](./DECISIONS.md#adr-0008) |
| **B-CMP-2** | Compliance tables `status_attestations` and `audit_log` are **append-only**. No UPDATE/DELETE/TRUNCATE path may exist. | Tamper-evident compliance record | [ADR-0003](./DECISIONS.md#adr-0003) |
| **B-CMP-3** | **Subscriber-status gating is mandatory.** Every user classified at signup; data access gated at the access layer. Free tier: EOD signals only. Paid tier: real-time signals. No user may receive paid-tier data without an active paid subscription. | Tier integrity; prevents unauthorized real-time data access | [ADR-0003](./DECISIONS.md#adr-0003) |
| **B-DATA-1** | **Zerodha Kite Connect API usage must comply with Zerodha's API Terms of Service.** No scraping of NSE's website in a manner that violates NSE's robots.txt for commercial redistribution without NSE's explicit approval. NSE Bhavcopy (daily CSV) is public domain and freely usable. Direct scraping of NSE option chain pages for commercial redistribution requires NSE approval. **Clarified 2026-06-12 (P0.8):** Delivering DERIVED SIGNALS computed from broker WebSocket data is NOT redistribution of raw market data. Raw ticks never leave the ingestion layer. See `legal/BROKER_TOS_REVIEW.md` for per-broker analysis. | Zerodha ToS; NSE website terms; legal data sourcing | [ADR-0010](./DECISIONS.md#adr-0010), [ADR-0021](./DECISIONS.md#adr-0021) |
| **B-PLAN-1** | **Part 1 (Backend: P0 through PAID phase) must be functionally complete before any Part 2 (Frontend: FE1/FE2/FE3) work begins.** No frontend code, UI component, or web dashboard work may be committed until the backend is declared complete in FLOW. | Frontend-last strategy prevents scope creep and ensures the data product is solid before building UI on top of it | [ADR-0011](./DECISIONS.md#adr-0011) |
| **B-SEC-1** | **No standing credentials.** Secrets via secret manager; never hardcoded, committed, or echoed. Kite API keys, broker tokens, and any third-party credentials are treated as secrets. | Zero-trust | Blueprint §Security |
| **B-OPS-1** | Every production migration runs with a **verified rollback path + kill-switch armed.** | Reversibility is first-class | Blueprint §Ops |
| **B-OPS-2** | **Never weaken a gate or bypass a hook** (`--no-verify`, disabled filters) to make a build/test pass. | Integrity of governance | [`CLAUDE`](../CLAUDE.md) |

---

## Soft Boundaries (cross only via ADR)

| ID | Boundary | To cross, record… |
|----|----------|-------------------|
| **B-SCOPE-1** | No trade execution or brokerage function — OptionPulse is a data product only. Kite Connect is used for data ingestion, not order placement. | An ADR redefining the product scope + [`PROJECT`](./PROJECT.md) update |
| **B-SCOPE-2** | Primary market is India (NSE/BSE). No non-Indian markets at launch. | An ADR + data sourcing and compliance plan for the new market |
| **B-SCOPE-3** | Lifetime pricing tier is hard-capped. | An ADR justifying any expansion of lifetime pricing |
| **B-ARCH-1** | Core stays a modular set of services partitioned by symbol/underlying; extract further only for independent scaling need. | An ADR + [`ARCHITECTURE`](./ARCHITECTURE.md) update |
| **B-DATA-2** | Paid alternative broker APIs (Upstox, Dhan, Fyers, Angel One SmartAPI, Shoonya, Alice Blue) may only be introduced as primary ingestion source if Kite Connect is unavailable or insufficient, and only after an ADR documents the change. | An ADR documenting the data source change + updated abstraction layer |

---

## How each hard boundary is enforced in code

| Boundary | Enforcement |
|---|---|
| B-AI-1 | `.claude/hooks/compliance-guard.sh` (edit-time) + runtime advice-filter + CI battery + `ci/advice_filter_ci.py` narrative gate (`.gitea/workflows/advice-filter.yml`, blocks merge on any directive narrative — P2.5) |
| B-CMP-1 | Runtime advice-filter blocks directive language; CI battery tests the filter; no SEBI-IA-triggering language may appear in narrative output |
| B-CMP-2 | `.claude/hooks/guard-bash.sh` blocks UPDATE/DELETE/TRUNCATE on those tables; the only app-layer write path is `ComplianceStore.audit()`/`record_attestation()` (INSERT-only), reused by `TierChangeAuditor` (P3.5) |
| B-CMP-3 | Access-layer gates classify every user and gate by tier — `services/api/auth/tier_guard.py::TierGuard` (`get_user_tier`/`can_access_signal`/`require_tier`, fail-closed: unknown user/error/lapsed-sub → no paid access) for API routes (P3.5), `services/api/billing/gating.py::SubscriberGate` for status checks, and the in-emailer tier-gated SQL join in `paid_alert_emailer.py` (P3.2). No paid-tier data is served without an active paid subscription |
| B-DATA-1 | Code review gate: any NSE scraping code must include rate-limit compliance; Bhavcopy-only path for commercial EOD redistribution |
| B-PLAN-1 | `phase-gatekeeper` agent refuses any frontend phase ADVANCE until Part 1 backend phases are marked complete in FLOW |
| B-OPS-2 | `guard-bash.sh` blocks `--no-verify`, disabled filters/gates |
| B-SEC-1 | `guard-edit.sh` credential-pattern block |

---

*BOUNDARIES v2.0 — India pivot (ITER-002). The law FLOW enforces. Not legal advice — confirm SEBI regulatory specifics with a qualified Indian securities law practitioner.*
