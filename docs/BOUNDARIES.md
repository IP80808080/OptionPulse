<div align="center">

# 🧭 BOUNDARIES — The Enforceable Constitution

> 🌸 **The hard limits FLOW checks before doing anything.**
> The short, machine-checkable contract distilled from [`BLUEPRINT.md`](./BLUEPRINT.md). The blueprint is the *why*; **BOUNDARIES is the law FLOW enforces.**

**Owns:** the hard constraints &nbsp;•&nbsp; **Version:** `1.0` &nbsp;•&nbsp; **Status:** 🟢 Active
**Derived from:** [`BLUEPRINT.md`](./BLUEPRINT.md)

---

</div>

## 🎯 How boundaries are used

> ❌ **Critical**
> Before any `FLOW: do` or `FLOW: enter`, FLOW evaluates the task against every boundary. A task that violates a 🔴 **hard** boundary is **refused** — no phase, urgency, or instruction overrides it. 🟡 **soft** boundaries require an explicit ADR to cross.

| Severity | Meaning |
|:--------:|---------|
| 🔴 Hard | Inviolable. Refuse the task. Cannot be waived. |
| 🟡 Soft | Crossable only via a recorded ADR in [`DECISIONS.md`](./DECISIONS.md). |

---

## 🔴 Hard Boundaries

| ID | Boundary | Rationale | Source |
|----|----------|-----------|--------|
| **B-AI-1** | AI narratives are **descriptive, never directive**. No prediction, no "bullish/bearish/smart money/target/should." Enforced by system prompt + deterministic filter + CI battery. | Crossing into advice = unregistered investment advice | [ADR-0002](./DECISIONS.md#adr-0002) |
| **B-AI-2** | AI narrative is **non-blocking**. If the AI service is slow/down, ship the structured event without narrative — never hold an alert on the LLM. | Latency SLA + graceful degradation | Blueprint §AI |
| **B-AI-3** | Every narrative is generated from a **real classified event** with its fields; no fabricated numbers. | Auditability / trust | Blueprint §AI |
| **B-CMP-1** | **No real-time OPRA data shown to any paying user before the OPRA Vendor Agreement is ACTIVE.** Flat $1,500/mo + per-user fees apply; delayed data still needs the flat fee. | Legal redistribution requirement | [ADR-0001](./DECISIONS.md#adr-0001) |
| **B-CMP-2** | Compliance tables `status_attestations` and `audit_log` are **append-only**. No UPDATE/DELETE/TRUNCATE path may exist. | Tamper-evident compliance record | [ADR-0003](./DECISIONS.md#adr-0003) |
| **B-CMP-3** | **Subscriber-status gating is mandatory.** Every user classified nonpro/pro at signup; data gated at the access layer. | 25× fee gap; OPRA obligation | [ADR-0003](./DECISIONS.md#adr-0003) |
| **B-SEC-1** | **No standing credentials.** Secrets via secret manager; never hardcoded, committed, or echoed. | Zero-trust | Blueprint §Security |
| **B-OPS-1** | Every production migration runs with a **verified rollback path + kill-switch armed.** | Reversibility is first-class | Blueprint §Ops |
| **B-OPS-2** | **Never weaken a gate or bypass a hook** (`--no-verify`, disabled filters) to make a build/test pass. | Integrity of governance | [`CLAUDE`](../CLAUDE.md) |

---

## 🟡 Soft Boundaries (cross only via ADR)

| ID | Boundary | To cross, record… |
|----|----------|-------------------|
| **B-SCOPE-1** | No trade execution / brokerage function — OptionPulse is data only. | An ADR redefining the product + [`PROJECT`](./PROJECT.md) update |
| **B-SCOPE-2** | No non-US markets at launch (separate licensing). | An ADR + licensing plan |
| **B-SCOPE-3** | Lifetime pricing tier is hard-capped (permanent per-user fee vs one-time cash). | An ADR justifying any expansion |
| **B-ARCH-1** | Core stays a modular set of services partitioned by symbol; extract further only for independent scaling. | An ADR + [`ARCHITECTURE`](./ARCHITECTURE.md) update |

---

## 🔒 How each hard boundary is enforced in code

| Boundary | Enforcement |
|---|---|
| B-AI-1 | `.claude/hooks/compliance-guard.sh` (edit-time) + runtime advice-filter + CI battery |
| B-CMP-2 | `.claude/hooks/guard-bash.sh` blocks UPDATE/DELETE/TRUNCATE on those tables |
| B-OPS-2 | `guard-bash.sh` blocks `--no-verify`, disabled filters/gates |
| B-SEC-1 | `guard-edit.sh` credential-pattern block |
| B-CMP-1 | `phase-gatekeeper` agent refuses ADVANCE into Launch without active license |

---

*BOUNDARIES v1.0. The law FLOW enforces. Not legal advice — confirm specifics with a securities attorney.*
